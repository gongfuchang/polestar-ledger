import asyncio
import json
from abc import abstractmethod, ABC

import pandas as pd
import requests
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timedelta, date
import asyncio

from tqdm import tqdm

from analyzer.tools.clock import retry_request
from utils.price import get_trade_date_list, cal_5m_interval, get_next_trade_date

REQUEST_COUNT_FLAG = 'request_count_flag'


class KaipanlaSync(ABC):

    def __init__(self):
        self.client = MongoClient('localhost', 27017)
        self.db = self.client['kaipanla']
        self.collection = self.db[self._get_collection_name()]
        self.date_key = 'cal_date'

    @abstractmethod
    def _get_collection_name(self):
        pass

    def sync(self, start_date: str, verbose: bool = False, concurrency: int = 1, forced_date: bool = False):
        # 获取开始日期
        # 如果是当天的日期，说明要重新刷数据
        if forced_date:
            start_date = datetime.strptime(start_date, '%Y%m%d')
        else:
            if start_date == datetime.now().strftime('%Y%m%d'):
                # start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
                pass  # 就用当前日期
            else:
                start_date = self._cal_start_date(start_date)

        # start_date = datetime.strptime(start_date, '%Y%m%d')
        # 获取交易日历
        trade_dates = self._cal_trade_dates(start_date)
        # 去掉 20251009 和 20251010 两天
        # trade_dates = [d for d in trade_dates if d not in [date(2025, 10, 9), date(2025, 10, 10)]]

        # 从 0925 到 1500，中间有休市 1130-1300，每五分钟请求一次
        page_size = 60
        failed_requests = []
        for day in tqdm(trade_dates, desc=f"同步{self._get_collection_name()}数据"):
            failed_requests.extend(self.sync_daily(day, page_size, verbose, concurrency))

        # 如果有失败的任务，则记录到csv文件，文件名包含 name 和日期
        if failed_requests:
            df_failed = pd.DataFrame(failed_requests)
            df_failed.to_csv(f'failed_{self._get_collection_name()}_{datetime.now().strftime("%Y%m%d%H%M%S")}.csv',
                             index=False)

    def sync_daily(self, day: datetime, page_size: int = 60, verbose: bool = True, concurrency: int = 1):
        date_str = day.strftime('%Y%m%d')
        if verbose:
            print(f"{'-' * 5}开始请求数据: {date_str}")
        # 获取当前交易日的时间区间
        failed_requests = []
        time_intervals = self._cal_5m_interval(rstart=day.strftime('%H%M'))
        for start_time, end_time in time_intervals:
            if verbose:
                print(f"{'-' * 10}请求时间区间: {start_time} - {end_time}")
            # 请求数据，按 index 从0开始、每次请求 page_size 条数据，直到请求到数据条数小于 page_size，则认为取完了
            if concurrency == 1:
                chunk_failed_requests = self._sync_chunks(date_str, start_time, end_time, page_size, verbose)
            else:
                chunk_failed_requests = asyncio.run(
                    self._sync_chunks_concurrent(date_str, start_time, end_time, page_size, verbose,
                                                 concurrency))
            if chunk_failed_requests:
                failed_requests.extend(chunk_failed_requests)

        return failed_requests

    async def sync_interval(self, date_str, start_time, end_time, concurrency=5):
        """
        同步龙虎榜数据
        :param date_str: 当前日期
        :param start_time: 开始时间
        :param end_time: 结束时间
        :param concurrency: 并发数
        """
        # 按照并发数，批次多线程请求
        args = {
            'concurrency': concurrency
        }
        chunk_failed_requests = await self._sync_chunks_concurrent(date_str, start_time, end_time, 60, True,
                                                                   concurrency, **args)
        if chunk_failed_requests:
            print(f"Failed requests: {chunk_failed_requests}")
            return False
        else:
            print("All requests were successful.")
            return True

    def _sync_chunks(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs) -> list:
        chunk_failed_requests = []
        index = 0
        while True:
            if verbose:
                print(f"{'-' * 15}请求数据: {date_str} {start_time} - {end_time} index: {index}")
            items = []
            try:
                data = self._request(
                    date_str,
                    start_time,
                    end_time,
                    index=index * page_size,
                    history=True,
                    type=self._get_default_type(),
                    page_size=page_size,
                    **kwargs
                )
                if not data or len(data) == 0:
                    if self._must_return_data():
                        raise RuntimeError("没有获取到数据，也没抛出异常，需要重试！")

                # 把 date、start_time, end_time 合并成一个日期时间字段，存入数据中
                for arr in data:
                    # item 是一个数组，按照 mapping 映射成字典
                    item = dict()
                    item[self.date_key] = datetime.strptime(date_str + end_time, '%Y%m%d%H%M')
                    item['start_time'] = start_time
                    item['end_time'] = end_time
                    # COLUMN_MAPPING 中没有的列，赋值成 Unknown-#{index}
                    mapping = self._get_column_mapping()
                    for i in range(len(arr)):
                        if i in mapping:
                            item[mapping[i]] = arr[i]
                        else:
                            if self._should_include_unknown():
                                item[f"Unknown-{i}"] = arr[i]

                    items.append(item)
            except Exception as e:
                print(f"请求失败: {e}")
                chunk_failed_requests.append({
                    'date': date_str,
                    'start_time': start_time,
                    'end_time': end_time,
                    'index': index * page_size,
                    'page_size': page_size,
                    'error': str(e)
                })
                break

            if (not items or len(items) == 0) and not self._must_return_data():
                raise ChunkEmptyException("没有数据，也不强制返回数据，跳过...")

            # 数据存入数据库
            # 构建批量更新操作
            self._write(items)

            index += 1

            if len(data) < page_size:
                break
            # time.sleep(0.1 + random.randint(0, 3) / 10)

        return chunk_failed_requests

    async def _sync_chunks_concurrent(self, date_str, start_time, end_time, page_size, verbose=True, concurrency=5,
                                      **kwargs) -> list:
        chunk_failed_requests = []
        semaphore = asyncio.Semaphore(concurrency)  # 设置最大并发数
        tasks = []
        all_data = []  # 用于存储所有请求返回的数据
        total_pages = None  # 总页数

        async def fetch_data(index, request_count: bool = False):
            async with semaphore:
                try:
                    if verbose:
                        print(f"{'-' * 15}请求数据: {date_str} {start_time} - {end_time} index: {index}")
                    kwargs[REQUEST_COUNT_FLAG] = request_count
                    data = await asyncio.to_thread(
                        self._request,
                        date_str,
                        start_time,
                        end_time,
                        index=index * page_size,
                        history=True,
                        type=self._get_default_type(),
                        page_size=page_size,
                        **kwargs
                    )
                    if not data or len(data) == 0:
                        if self._must_return_data():
                            raise RuntimeError("没有获取到数据，也没抛出异常，需要重试！")
                    return index, data, None
                except Exception as e:
                    print(f"请求失败: {e}")
                    return index, None, {
                        'date': date_str,
                        'start_time': start_time,
                        'end_time': end_time,
                        'index': index * page_size,
                        'page_size': page_size,
                        'error': str(e)
                    }

        # 第一次请求，获取总页数
        curr_time = datetime.now()

        async def fetch_total_pages():
            return await fetch_data(0, True)

        try:
            index, first_data, error = await retry_request(fetch_total_pages, max_retries=3)
            print(f"获取页码所需时间 {datetime.now().timestamp() - curr_time.timestamp()}秒")
            if error:
                raise RuntimeError(f"试图请求页码时失败，跳过下面的请求: {error}")
            elif first_data:
                # 从返回的 JSON 数据中提取 Count，计算总页数
                total_count = first_data[0]  # 假设 Count 在返回数据的第一个元素中
                if total_count == 0:
                    raise RuntimeError("没有页码数据，无法分批处理！")
                total_pages = (total_count + page_size - 1) // page_size
        except Exception as e:
            print(f"获取总页数失败: {e}")
            total_pages = None

        # 动态生成请求任务
        curr_time = datetime.now()
        if total_pages:
            for idx in range(0, total_pages):
                tasks.append(fetch_data(idx))

        # 执行所有任务
        for coro in asyncio.as_completed(tasks):
            index, data, error = await coro
            if error:
                chunk_failed_requests.append(error)
            elif data:
                all_data.append((index, data))

        if verbose:
            print(f"获取数据所需时间 {datetime.now().timestamp() - curr_time.timestamp()}秒")
        # 按照 index 排序所有数据
        all_data.sort(key=lambda x: x[0])

        # 构建批量插入操作
        mapping_columns = self._get_column_mapping()
        should_include_unknown = self._should_include_unknown()
        curr_time = datetime.now()
        operations = []
        for _, data in all_data:
            for arr in data:
                item = dict()
                item[self.date_key] = datetime.strptime(date_str + end_time, '%Y%m%d%H%M')
                item['start_time'] = start_time
                item['end_time'] = end_time
                mapping = mapping_columns
                for i in range(len(arr)):
                    if i in mapping:
                        item[mapping[i]] = arr[i]
                    else:
                        if should_include_unknown:
                            item[f"Unknown-{i}"] = arr[i]

                combined_index = self._get_combined_index()
                query = {col[0]: item[col[0]] for col in combined_index}
                operations.append(UpdateOne(query, {'$set': item}, upsert=True))
        if verbose:
            print(f"构建批量插入操作所需时间 {datetime.now().timestamp() - curr_time.timestamp()}秒")

        # 将 operations 中的 $set 转成一个csv
        # df1 = pd.DataFrame([op._doc['$set'] for op in operations])
        # df1.to_csv(f'operations_{self._get_collection_name()}_{datetime.now().strftime("%Y%m%d%H%M%S")}.csv',
        #                      index=False)

        # 执行批量插入
        curr_time = datetime.now()
        if operations:
            self.collection.bulk_write(operations)
            if verbose:
                print(f"插入数据所需时间 {datetime.now().timestamp() - curr_time.timestamp()}秒")

        return chunk_failed_requests

    @staticmethod
    def _cal_trade_dates(self, start_date):
        pass

    @abstractmethod
    def _cal_5m_interval(self, rstart: str = None, rend: str = None) -> list[(str, str)]:
        pass

    def close(self):
        self.client.close()

    def _cal_start_date(self, start_date: str) -> datetime:
        # 如果 collection 不存在，则创建一个，并指定 index
        if self._get_collection_name() not in self.db.list_collection_names():
            self.collection.create_index([(self.date_key, 1)], unique=False)
            # 创建唯一索引
            self.collection.create_index(self._get_combined_index(), unique=True)

        last_record = self.collection.find_one(filter={'cal_date': {'$gte': datetime.strptime(start_date, '%Y%m%d')}},
                                               sort=[(self.date_key, -1)])

        # 计算起始日期
        if last_record:
            last_rec_date = last_record[self.date_key]
            if 'end_time' not in last_record:
                start_date = datetime.combine(get_next_trade_date(last_rec_date), datetime.min.time())
                return start_date

            rend = last_record['end_time']
            # TODO 这里可能有漏洞：虽然 rend 是收盘，但是有可能是没有完整数据的。先忽略
            if rend == '1500':
                # last_rec_date 可能是 str 或者 datetime 类型
                start_date = datetime.combine(get_next_trade_date(last_rec_date), datetime.min.time())
            else:
                start_date = last_rec_date
        else:
            start_date = datetime.strptime(start_date, '%Y%m%d')

        return start_date

    @abstractmethod
    def _get_default_type(self) -> int:
        pass

    @abstractmethod
    def _get_column_mapping(self) -> dict:
        pass

    @abstractmethod
    def _should_include_unknown(self) -> bool:
        pass

    def _request(self, date_str: str, rstart: str = '', rend: str = '', index: int = 0, history: bool = True
                 , type: int = 1, page_size: int = 60, force_date_str: bool = False, **kwargs) -> list:
        # 如果 date 是当天时间，则默认请求当天数据而不是历史
        if not force_date_str and date_str == datetime.now().strftime('%Y%m%d'):
            history = False
            date_str = ''

        url = "https://apphis.longhuvip.com/w1/api/index.php" if history else "https://apphwshhq.longhuvip.com/w1/api/index.php"
        method_index = 1 if history else 0

        # data_str 在最近的 API 中，需要是 2025-01-01 格式 @2025-09-08
        new_date_str = datetime.strptime(date_str, '%Y%m%d').strftime('%Y-%m-%d') if date_str else ''

        payload = {
            'Order': "1",
            'a': self._get_info_rank_names()[method_index],
            'st': page_size,
            'c': self._get_stock_rank_names()[method_index],
            'PhoneOSNew': "1",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.21.0.2",
            'index': index,
            'Index': index,  # 兼容不同的 index 名
            self._get_date_param_name(): new_date_str,
            'apiv': "w42",
            'Type': type,
            'RStart': rstart,
            'REnd': rend,
        }
        payload.update(self._get_extra_payload(payload, **kwargs) or {})

        # print(payload)

        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 13; 2201122C Build/TKQ1.220807.001)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip"
        }

        response = requests.post(url, data=payload, headers=headers)

        response_json = json.loads(response.text)
        # 如果是自己定义的返回格式，则直接返回
        if self._customized_response():
            return response_json
        result = []
        # 如果只是获取 Count，则返回 Count 不返回数据
        if kwargs.get(REQUEST_COUNT_FLAG, False):
            return [response_json.get('Count', 0)]

        if response_json.get('list', None):
            result = response_json['list']
        elif response_json.get('List', None):
            result = response_json['List']
        else:
            if self._must_return_data():
                print(
                    f"没有数据: {date_str} {rstart} - {rend} index: {index}, payload: {payload}, headers: {headers} , data: {response_json}")
            result = []
        return self._decorate_response(result, payload, **kwargs)

    def _write(self, items):
        operations = []
        for item in items:
            # 使唯一索引字段（如 '代码' 和 'cal_date'）作为查询条件
            combined_index = self._get_combined_index()
            query = {col[0]: item[col[0]] for col in combined_index}

            # 如果文档存在，则更新；否则插入
            operations.append(UpdateOne(query, {'$set': item}, upsert=True))

        # 执行批量更新操作
        if operations:
            self.collection.bulk_write(operations)

    def _decorate_response(self, result: list, payload, **kwargs) -> list:
        return result

    def _customized_response(self) -> bool:
        return False

    def _must_return_data(self) -> bool:
        return True

    @abstractmethod
    def _get_stock_rank_names(self) -> (str, str):
        pass

    @abstractmethod
    def _get_info_rank_names(self) -> (str, str):
        pass

    @abstractmethod
    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        pass

    def _query(
            self,
            collection: str = None,
            query: dict = None,
            projection: dict = None
    ) -> pd.DataFrame:
        """通用查询接口"""
        col = self.db[collection] if collection else self.collection
        all_data = list(col.find(query, projection))
        for record in all_data:
            if '_id' in record:
                del record['_id']
        return pd.DataFrame(all_data)

    def _get_combined_index(self) -> list:
        combined_index = [('代码', 1), (self.date_key, 1)]
        combined_index.extend(self._get_extra_index_2_combine())
        return combined_index

    def _get_extra_index_2_combine(self) -> list:
        return []

    def _get_date_param_name(self):
        return 'Date'


class DailySync(KaipanlaSync):
    """
    处理字典类型的同步器
    """

    def __init__(self):
        super().__init__()

    def _cal_trade_dates(self, start_date):
        dates = get_trade_date_list(start_date)
        return dates
        # # 只返回一个日期
        # if dates:
        #     return [dates[0]]
        # return []

    def _cal_5m_interval(self, rstart: str = None, rend: str = None) -> list[(str, str)]:
        """
        永远返回一个时间区间
        """
        return [('0930', '1500')]

    def _should_include_unknown(self) -> bool:
        # 是否包含 Unknown 列
        return False


class IntervalSync(KaipanlaSync):
    """
    处理 Interval 的数据
    """

    def __init__(self):
        super().__init__()

    def _cal_trade_dates(self, start_date):
        return get_trade_date_list(start_date)

    def _cal_5m_interval(self, rstart: str = None, rend: str = None) -> list[(str, str)]:
        return cal_5m_interval(rstart, rend)

    def _should_include_unknown(self) -> bool:
        # 是否包含 Unknown 列
        return True


class ChunkEmptyException(Exception):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class CascadeIntervalSync(IntervalSync):
    """
    处理 Interval 的数据
    """

    def __init__(self):
        super().__init__()
        self.excluded_entry_ids = []

    def _sync_chunks(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs) -> list:
        entry_ids = self._get_cascade_entries()
        failed_requests = []
        for entry_id in entry_ids:
            if entry_id in self.excluded_entry_ids:
                if verbose:
                    print(f"跳过已排除的条目: {entry_id}")
                continue
            if verbose:
                print(f"{'-' * 12}当前遍历的条目: {entry_id}")
            kwargs['entry_id'] = entry_id
            try:
                frs = super()._sync_chunks(date_str, start_time, end_time, page_size, verbose=True, **kwargs)
                if frs:
                    failed_requests.extend(frs)
            except ChunkEmptyException as ex:
                # 如果没有数据，则跳以后都跳过
                self.excluded_entry_ids.append(entry_id)

        return failed_requests

    @abstractmethod
    def _get_cascade_entries(self) -> list:
        pass
