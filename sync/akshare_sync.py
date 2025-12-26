import random
import time

import pandas as pd

from datetime import datetime, date
from pymongo import MongoClient, ASCENDING, UpdateOne
import yaml
import glob
import os

from pymongo.errors import BulkWriteError

import io
import sys
import numpy as np

from analyzer.tools.akshare_concurrency import exec_tasks
from utils.price import get_trade_date_list, get_next_trade_date, get_concepts, get_boards, \
    get_symbols2, get_board_names, get_concept_names, get_market_by_symbol

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import asyncio


class AkshareAsyncTask:
    def __init__(self, collection, config, task_key_list):
        self.collection = collection
        self.task_key_list = task_key_list

        self.task_name = config['name']
        self.task_params = config.get('params') or {}
        self.field_mappings = config.get('mappings') or None
        self.batch_size = config['batch_size']
        self.retrieve_type = config['retrieve_type']
        self.start_date = config.get('start_date', None)
        self.end_date = config.get('end_date', None)
        self.index_key = config.get('index_key')
        self.combine_key = config.get('combine_key', False)
        self.sleep_interval = int(config.get('sleep_interval', 0))
        self.date_key = config.get('date_key', None)

        self.dt_format = config.get('dt_format', '%Y%m%d')

        self.failed_symbols = []
        self.success_data = pd.DataFrame()

        self.should_sync_db = config.get('sync_db', True)

    def get_success_data(self):
        return self.success_data

    def get_failed_symbols(self):
        return self.failed_symbols

    def bulk_data(self, batch_result):
        if not batch_result:
            return

        self.success_data = pd.concat([self.success_data, *batch_result], ignore_index=True)

        if not self.should_sync_db:
            print(f'{"*" * 10}跳过数据库同步{"*" * 10}')
            return

        operations = self.convert_2_operations(batch_result)
        if operations:
            try:
                self.collection.bulk_write(operations)
            except BulkWriteError as bwe:
                print(f'批量写入时出错: {bwe.details}')
                for error in bwe.details['writeErrors']:
                    print(f'错误索引: {error["index"]}, 错误信息: {error["errmsg"]}')

    async def exec(self):
        params = {
            'task_name': self.task_name,
            'task_params': self.task_params,
            'sleep_interval': self.sleep_interval,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'dt_format': self.dt_format,
        }
        await exec_tasks(self.task_key_list, self.batch_size, params, self.bulk_data)

    def convert_2_operations(self, batch_result):
        operations = []
        for data_pf in batch_result:
            if data_pf is None or data_pf.empty:
                print(f'{"*" * 10}数据为空，跳过{"*" * 10}')
                continue

            # 遍历 data_pf 的所有行
            for index, row in data_pf.iterrows():
                data_dict = row.to_dict()

                filter = {}
                # 替换 datetime 类型并合并到 data_dict
                data_dict.update(
                    {k: datetime.combine(v, datetime.min.time()) for k, v in data_dict.items() if
                     isinstance(v, date)})

                # 如果包含 date_key，则按照日期进行更新 data_dict
                if self.date_key and self.date_key not in data_dict.keys():
                    data_dict.update({
                        self.date_key: datetime.strptime(index, self.dt_format)
                    })

                # 如果 data_key 是字符串，则转换为 datetime
                if isinstance(data_dict[self.date_key], str):
                    data_dict[self.date_key] = datetime.strptime(data_dict[self.date_key], '%Y-%m-%d %H:%M:%S')

                if self.index_key not in data_dict.keys():
                    data_dict.update({
                        self.index_key: index
                    })

                # 主键
                if self.retrieve_type == 'date':
                    key = data_pf.index[0]
                    filter = {'date': datetime.combine(key, datetime.min.time())}
                else:
                    filter = {self.index_key: index}

                # 对 combine_key 进行处理
                if self.combine_key:
                    if isinstance(self.combine_key, list):
                        is_ck_nan = False
                        for ck in self.combine_key:
                            # 如果 ck 对应值是 nan，则跳过
                            if pd.isna(data_dict[ck]):
                                is_ck_nan = True
                                break
                            filter[ck] = data_dict[ck]
                        if is_ck_nan:
                            continue
                    else:
                        # 如果 ck 对应值是 nan，则跳过
                        if pd.isna(data_dict[self.combine_key]):
                            continue
                        filter[self.combine_key] = data_dict[self.combine_key]

                # 针对 field_mappings 映射
                if self.field_mappings:
                    for old_key in list(data_dict.keys()):
                        if old_key in self.field_mappings:
                            data_dict[self.field_mappings[old_key]] = data_dict.pop(old_key)

                operations.append(
                    UpdateOne(
                        filter,
                        {"$set": data_dict},
                        upsert=True
                    )
                )

        return operations


class AkshareSync:
    def __init__(self, config_path='config/'):
        self.client = MongoClient('localhost', 27017)
        self.db = self.client['akshare']
        self.config_path = config_path

    def _cal_start_date(self, config):
        collection = self.db[config['collection']]
        # 查找最后一条记录，如果发现有记录，则从最后一条记录的下一天开始同步
        date_key = config.get('date_key', None)
        # 可以不指定日期字段，如果没有指定，则不做增量同步
        if date_key is None:
            return None

        last_record = collection.find_one(sort=[(date_key, -1)])

        # 计算起始日期
        start_date_str = str(config.get('start_date', '20200101'))
        start_date = datetime.strptime(start_date_str, '%Y%m%d')
        if last_record:
            last_rec_date = last_record[date_key]
            # last_rec_date 可能是 str 或者 datetime 类型
            start_date = datetime.strptime(last_record[date_key], '%Y%m%d').date() if not isinstance(last_rec_date,
                                                                                                     datetime) else last_rec_date
            start_date = datetime.combine(get_next_trade_date(start_date), datetime.min.time())

        # 如果 start_date 是当天的且在当天 15:00前，则是无效时间，返回空
        # if start_date.date() == datetime.now().date() and datetime.now().hour < 15:
        #     return None

        return start_date

    def _get_date_range(self, config):
        start_date = config['start_date']
        # 生成日期列表
        if not isinstance(start_date, datetime):
            start_date = datetime.strptime(str(start_date), '%Y%m%d')
        date_list = get_trade_date_list(start_date.date())
        return [date.strftime('%Y%m%d') for date in date_list]

    def _calc_collection_name(self, config_file_path, collection):
        """根据配置文件路径和 collection，计算数据库表 collection 名"""
        # 例如 config_file_path = 'config/industry/board_cons.yml', 取 industry，再跟 collection 合并
        # 为了保持简单，目前只支持一级目录，先获取最前面一级目录 industry
        directory_name = os.path.basename(os.path.dirname(config_file_path))
        # 合并目录名和 collection 名
        return f"{directory_name}_{collection}"

    def sync_single(self, config_file_path, forced=False, start_date=None, end_date=None, dt_format=None, sync_db=True,
                    spec_key_list=None) -> pd.DataFrame:
        """同步单个接口数据"""
        # 拼接配置文件路径
        config_file_path = os.path.join(self.config_path, config_file_path)
        with open(config_file_path, encoding='utf-8') as f:
            config = yaml.safe_load(f)

        config['collection'] = self._calc_collection_name(config_file_path, config['collection'])

        # 默认是按照日期，分批同步
        config['batch_size'] = config.get('batch_size', 1000)
        config['retrieve_type'] = config.get('retrieve_type', 'daily')

        # 设置日期格式
        if dt_format:
            config['dt_format'] = dt_format
        else:
            config['dt_format'] = config.get('dt_format', '%Y%m%d')

        # 设置合适的 start_date
        if start_date:  # 如果指定了 start_date，则直接使用
            config['start_date'] = datetime.strptime(start_date, config['dt_format'])
        else:  # 如果没有指定 start_date，则根据配置文件中的 start_date 读取，并根据数据库中的数据进行增量读取
            is_need_spec_start_date = config.get('start_date', None)
            if is_need_spec_start_date:
                config['start_date'] = self._cal_start_date(config)
                if not forced and config['start_date'] is None:
                    print(f'无需同步 {config["name"]} 数据，因为已经是最新数据')
                    return
        # 如果指定了 end_date，则直接使用
        if end_date:
            config['end_date'] = datetime.strptime(end_date, config['dt_format'])

        config['sync_db'] = sync_db

        # 创建索引
        index_key = config.get('index_key')
        date_key = config.get('date_key')
        if index_key is None and date_key is None:
            print(f'无法创建索引，因为没有指定索引字段，至少需要指定 index_key 或者 date_key')
            return
        if index_key is None and date_key is not None:
            config['index_key'] = config['date_key']
            index_key = config['index_key']

        collection = self.db[config['collection']]
        combine_key = config.get('combine_key')
        if combine_key is None:
            collection.create_index(index_key, unique=True)
        else:
            # 如果 combine_key 是一个数组，则创建复合索引
            if isinstance(combine_key, list):
                index_list = [(index_key, ASCENDING)]
                for ck in combine_key:
                    index_list.append((ck, ASCENDING))
                collection.create_index(index_list, unique=True)
            else:
                collection.create_index([(index_key, ASCENDING), (combine_key, ASCENDING)], unique=True)

        if config['retrieve_type'] == 'check-point':  # 从某个时间点取，不需要批处理
            config['batch_size'] = 1

        # 根据不同的同步类型，生成 key_list
        key_list = []
        if spec_key_list:
            key_list = spec_key_list
        else:
            if config['retrieve_type'] == 'all':  # 不需要参数
                key_list = [None]

            elif config['retrieve_type'] == 'check-point':  # 从某个时间点取，不需要批处理
                date_str = config['start_date'].strftime('%Y%m%d')
                key_list = [date_str]

            elif config['retrieve_type'] == 'symbol':  # 如果按代码分批处理，则遍历每一天，按代码分批处理
                # 如果有指定 symbols，则使用指定的 symbols
                symbols = []
                if config.get('symbols'):
                    symbols = config['symbols']
                else:
                    symbols = get_symbols2()

                # 找到位置，从这个位置开始取数据
                # index = np.where(symbols == '600860')[0][0]
                # symbols = symbols[index:]
                # config['start_date'] = datetime.strptime('20220101', '%Y%m%d')

                # # 取前5个代码
                # symbols = symbols[:5]
                print(f'\ntotal symbols: {len(symbols)}')
                key_list = symbols
                symbol_with_market = config.get('symbol_with_market', False)
                if symbol_with_market:
                    key_list = [f'{get_market_by_symbol(sb)}{sb}' for sb in key_list]

            elif config['retrieve_type'] == 'concept':  # 如果按概念分批处理，则遍历每一天，按概念分批处理
                concepts = get_concepts()
                key_list = concepts

            elif config['retrieve_type'] == 'concept_name':  # 如果按概念分批处理，则遍历每一天，按概念分批处理
                concepts = get_concept_names()
                key_list = concepts

            elif config['retrieve_type'] == 'board':  # 如果按行业分批处理，则遍历每一天，按行业分批处理
                boards = get_boards()
                key_list = boards

            elif config['retrieve_type'] == 'board_name':  # 如果按行业分批处理，则遍历每一天，按行业分批处理
                board_names = get_board_names()
                key_list = board_names

            else:
                dates = self._get_date_range(config)
                key_list = dates

        task = AkshareAsyncTask(collection, config=config, task_key_list=key_list)
        asyncio.run(task.exec())

        # 如果有失败的任务，则记录到csv文件，文件名包含 name 和日期
        failed_symbols = task.get_failed_symbols()
        if failed_symbols:
            df_failed = pd.DataFrame(failed_symbols)
            df_failed.to_csv(f'failed_{config["name"]}_{datetime.now().strftime("%Y%m%d%H%M%S")}.csv', index=False)

        # 返回成功的数据
        success_data = task.get_success_data()
        return success_data

    def sync_all(self):
        """同步所有配置的接口"""
        for f in glob.glob(os.path.join(self.config_path, "*.yml")):
            self.sync_single(f)

    def close(self):
        """关闭MongoDB客户端"""
        self.client.close()
