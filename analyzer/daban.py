import asyncio

import akshare as ak
import schedule
import time
import logging
from datetime import datetime, timedelta, time as dtime, date
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

from analyzer.daban_notify import send_candidates_to_wechat_message
from analyzer.daban_post_sync import PostSyncer
from analyzer.kaipanla.longhu_hist_syncer import LonghuHisSync
from analyzer.tools.clock import cal_current_5m_time_pair
from analyzer.tools.em_data_fetcher import EmDataFetcher
from analyzer.tools.log import BanLogEntry, get_tabulate_candidates_info
from sync.query import KaipanlaQuery, AkshareQuery
from utils.price import get_trade_date_list, is_limit_up
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)

# 配置日志记录
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('daban_monitor.log'),
        logging.StreamHandler()
    ]
)

INTERVAL = 10  # seconds


class EnhancedBanStrategy:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.watch_list = pd.DataFrame()
        self.ban_pool = {
            'first_ban': [],
            'second_ban': []
        }

        self.querier = KaipanlaQuery()
        self.akshare_querier = AkshareQuery()
        self.longhu_syncer = LonghuHisSync()

        self.post_syncer = PostSyncer()

        self.trade_calendar: list[date] = None

        self.limit_up_930_cache = None
        self.limit_up_current_cache = None

        self.pre_strong_stocks_cache = None
        self.stock_concepts_cache = None
        self.last_close_data_cache = None
        self.last_shapes_data_cache = None

        self.monitor_threading_locked = False

    def shutdown(self):
        self.querier.close()
        self.akshare_querier.close()
        self.longhu_syncer.close()
        self.post_syncer.close()

    def _sync_data(self):
        # 如果是午休时间，执行 11:25-11:30 的数据同步
        if not self._is_trading_time():
            now = self._get_clock().time()
            if dtime(13, 00) > now >= dtime(11, 30):
                if not hasattr(self, 'synced_during_lunch') or not self.synced_during_lunch:
                    self._sync_interval_data(self._get_clock().date().strftime('%Y%m%d'), '1125', '1130')
                    self.synced_during_lunch = True  # 标记为已同步
                return
            else:
                # 如果当前时间不在午休时间段，重置标志变量
                self.synced_during_lunch = False
            return

        start_time, end_time = cal_current_5m_time_pair(self._get_clock())
        self._sync_interval_data(self._get_clock().date().strftime('%Y%m%d'), start_time, end_time)

    def _sync_interval_data(self, start_date_str, start_time, end_time):
        successful = asyncio.run(
            self.longhu_syncer.sync_interval(start_date_str, start_time, end_time, 5))
        if successful:
            logging.info(f"数据同步成功: {end_time}")
        else:
            logging.error(f"数据同步失败: {end_time}")

    def run_schedule(self):
        """使用 while 循环替代 schedule"""
        next_scan_time = self._get_clock()  # 初始化下次扫描时间

        # 如果当前时间已过 9:25，则立刻执行早盘准备
        today_925 = self._get_clock().replace(hour=9, minute=25, second=0, microsecond=0)
        if today_925 < self._get_clock():
            self._pre_market_prepare()
            next_prepare_time = today_925 + timedelta(days=1)
        else:
            next_prepare_time = today_925

        while True:
            now = self._get_clock(True)
            # print(f"当前时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")

            # 每 N 秒扫描
            if now >= next_scan_time:
                self._scan_task()
                next_scan_time += timedelta(seconds=INTERVAL)

            # 每天 9:25 执行早盘准备
            if now >= next_prepare_time:
                self._pre_market_prepare()
                next_prepare_time += timedelta(days=1)

            # 每个整点的 5 分钟执行
            if now.minute % 5 == 0 and now.second == 0:  # 整点的 5 分钟执行
                self._sync_data()
                # 同步后刷新缓存
                self._refresh_interval_cache()

            # 当天16:00 执行收盘准备
            if now.hour == 16 and now.minute == 0 and now.second == 0:
                self.post_syncer.sync()

            schedule.run_pending()

            time.sleep(self._get_clock_pause())  # 避免高频循环

    def _scan_task(self):
        """核心扫描任务"""
        if not self._is_trading_time():
            return

        if self.monitor_threading_locked:
            logging.info(f"[{self._get_clock()}]监控线程锁定，等待下一次扫描...")
            return
        self.executor.submit(self._monitor_approaching_first_ban)

    def _pre_market_prepare(self):
        """早盘准备任务"""
        # 注意这里只要是交易日即可，午休也可以启动
        if not self._is_today_trade_day():
            return
        logging.info("执行每日准备工作...")
        self._refresh_daily_cache()

    def _monitor_approaching_first_ban(self):
        """首板监控（带实时预警）"""
        self.monitor_threading_locked = True
        try:
            df = self._query_stock_ticks(self._get_clock())
            new_candidates = self._filter_approaching_candidates(df)
            # 排除已监控标的
            if not self.watch_list.empty:
                new_candidates = new_candidates[~new_candidates['代码'].isin(self.watch_list['代码'])]

            if not new_candidates.empty:
                new_candidates = self._analyze_candidates(new_candidates)
                logging.info(f"[{self._get_clock()}]新增首板候选")
                # 打印新增首板候选
                info = get_tabulate_candidates_info(new_candidates)
                logging.info(info)
                # 发送通知
                send_candidates_to_wechat_message(new_candidates)

            self.watch_list = pd.concat([self.watch_list, new_candidates])

        except Exception as e:
            logging.error(f"[{self._get_clock()}]首板监控异常：{str(e)}")
            raise e
        finally:
            self.monitor_threading_locked = False

    def _filter_approaching_candidates(self, df: pd.DataFrame) -> pd.DataFrame:
        # 动态条件筛选 TODO 参数化
        if df.empty:
            return df
        cond = ((df['涨跌幅'].between(3, 7.5)) &  # 涨跌幅不能太大，要不来不及；也不能太小，还没成型
                (df['量比'] > 1.5) &  # 突然起量
                (df['涨速'] > 2.5) &  # TODO 整个涨速可能滞后了，需要换成分钟级别、自己计算
                (~df['名称'].str.contains('ST', na=False)) &  # 暂时不考虑 ST
                (~df['名称'].str.contains('退市', na=False))  # 暂时不考虑 退市
                # (df['总市值'].between(20e8, 600e8))  # 20-600亿之间，太小有控盘风险，太大所需资金太多 TODO 这个字段直接获取不到，后续联机查
                )
        # TODO 过滤庄股
        # filter_zhuang_stock

        candidates = df[cond]

        # 打印 涨速和 涨速x
        for index, row in candidates.iterrows():
            logging.info(f"{row['代码']}-{row['名称']} ==>涨速: {row['涨速']}")

        return candidates

    def _analyze_candidates(self, candidates) -> pd.DataFrame:
        try:
            candidates = candidates.copy()

            # 形态分析（平台突破）
            candidates['形态'] = candidates.apply(
                lambda x: self._check_breakout_shape(x['代码']), axis=1)

            # 资金流验证
            candidates['资金流'] = candidates['代码'].apply(
                lambda x: self._check_money_flow(x))

            # 区间资金流验证
            candidates['区间资金流'] = candidates['代码'].apply(
                lambda x: self._check_duration_money_flow(x))

            # 是否强势板块
            candidates['强势板块'] = candidates['代码'].apply(
                lambda x: self._check_within_strong_board(x))

            # 是否强势个股
            candidates['强势个股'] = candidates['代码'].apply(
                lambda x: self._check_strong_stock_pre(x))

        except Exception as e:
            print(f'检测出异常: {e}')

        return candidates

    # ---------------------------备选判断逻辑---------------------------

    def _check_breakout_shape(self, symbol) -> (bool, list[BanLogEntry]):
        """检查平台突破"""
        # 基本形态
        bs_df = self.last_shapes_data_cache
        if bs_df.empty:
            return False, None
        symbol_df = bs_df[bs_df['股票代码'] == symbol]
        logs = []
        if not symbol_df.empty:
            # 压缩在一个字段，是一个数组 [key, name, chinese_name, trend]
            shapes = symbol_df['形态'].values[0]
            for shape in shapes:
                shape_df = pd.DataFrame({
                    '形态': shape
                })
                logs.append(BanLogEntry(shape_df, '基本形态'))
            return True, logs
        # TODO 突破形态分析

        return False, logs

    def _check_money_flow(self, symbol) -> (bool, list[BanLogEntry]):
        """获取资金流"""
        start_time, end_time = cal_current_5m_time_pair(self._get_clock())
        df = self._query_daily_longhu_history(symbol=symbol, check_point=end_time)
        if df is None or df.empty:
            return False, None

        # 将所有行的如下列进行：主力买/主力卖/区间净额 累加，买成占比/卖成占比/净成占比 平均
        sum_cols = ['主力买', '主力卖', '区间净额']
        avg_cols = ['买成占比', '卖成占比', '净成占比']

        # Apply absolute value transformation to 主力买 and 主力卖
        df['主力买'] = df['主力买'].abs()
        df['主力卖'] = df['主力卖'].abs()
        df['买成占比'] = df['买成占比'].abs()
        df['卖成占比'] = df['卖成占比'].abs()
        row = {}
        row.update(df[sum_cols].sum().to_dict())
        row.update(df[avg_cols].mean().to_dict())
        df['区间净额'] = df['区间净额'].abs() * ((df['主力买'] - df['主力卖']).apply(lambda x: 1 if x >= 0 else -1))
        df['净成占比'] = df['净成占比'].abs() * ((df['买成占比'] - df['卖成占比']).apply(lambda x: 1 if x >= 0 else -1))

        return True, [BanLogEntry(pd.DataFrame([row]), '资金流')]

    def _check_duration_money_flow(self, symbol) -> (bool, list[BanLogEntry]):
        """获取区间资金流"""
        start_time, end_time = cal_current_5m_time_pair(self._get_clock())
        df = self._query_duration_longhu_history(symbol=symbol, start_time=start_time, end_time= end_time)
        if df is None or df.empty:
            return False, None

        # Apply absolute value transformation to 主力买 and 主力卖
        df['主力买'] = df['主力买'].abs()
        df['主力卖'] = df['主力卖'].abs()
        df['买成占比'] = df['买成占比'].abs()
        df['卖成占比'] = df['卖成占比'].abs()
        row = {}
        df['区间净额'] = df['区间净额'].abs() * ((df['主力买'] - df['主力卖']).apply(lambda x: 1 if x >= 0 else -1))
        df['净成占比'] = df['净成占比'].abs() * ((df['买成占比'] - df['卖成占比']).apply(lambda x: 1 if x >= 0 else -1))

        return True, [BanLogEntry(pd.DataFrame([row]), f'区间资金流[{start_time}-{end_time}]')]

    def _check_within_strong_board(self, symbol) -> (bool, list[BanLogEntry]):
        """所属板块很强"""
        lu_df = self.limit_up_current_cache
        concepts_df = self._get_concepts_of_stock(symbol, with_parent_concept=True)

        logs = []

        if lu_df is None or lu_df.empty or concepts_df is None or concepts_df.empty:
            return False, logs

        # 只看当天的板块强度:
        # 1、930 有超过1个以上一板涨停
        within_lu_930 = False
        lu_930_df = self.limit_up_930_cache
        if lu_930_df is not None and not lu_930_df.empty:
            lu_930_concepts = lu_930_df.groupby('板块').filter(lambda x: len(x) > 0)
            lu_930_concepts = lu_930_concepts[['代码', '名称', '板块']]
            intersect_df = lu_930_concepts[lu_930_concepts['板块'].isin(concepts_df['板块名称'])]
            within_lu_930 = not intersect_df.empty
            if within_lu_930:
                logs.append(BanLogEntry(intersect_df[['代码', '名称', '板块']], '一字板加速'))

        # 2、当前连板身位大于 4
        within_high_ban = False
        if lu_df is not None and not lu_df.empty:
            high_ban_concepts = lu_df[lu_df['连板数'] >= 4]
            intersect_df = high_ban_concepts[high_ban_concepts['板块'].isin(concepts_df['板块名称'])]
            within_high_ban = not intersect_df.empty
            if within_high_ban:
                logs.append(BanLogEntry(intersect_df[['代码', '名称', '板块', '连板数', '身位']], '身位优势'))

        # 3、当前连板最高标有身位优势： 1 + 2，其中5板及以上称为高板
        within_max_ban = False
        if lu_df is not None and not lu_df.empty:
            max_ban_count = lu_df['连板数'].max()
            max_ban_df = lu_df[(lu_df['连板数'] == max_ban_count) & (lu_df['连板数'] >= 5)]
            lu_max_concepts = lu_df[lu_df['板块'].isin(max_ban_df['板块'])].groupby('板块').filter(lambda x: len(x) > 0)
            if not lu_max_concepts.empty:
                lu_max_concepts = lu_max_concepts.reset_index()
                lu_max_concepts.rename(columns={'index': '梯队'}, inplace=True)

            def calculate_tiers(group):
                return '+'.join(map(str, sorted(group['连板数'], reverse=True)))

            # Explicitly select grouping columns after groupby
            lu_max_concepts = lu_max_concepts.groupby('板块', group_keys=False).apply(calculate_tiers)

            if isinstance(lu_max_concepts, pd.Series):
                lu_max_concepts = pd.DataFrame(lu_max_concepts)
                lu_max_concepts = lu_max_concepts.reset_index()

            intersect_df = lu_max_concepts[lu_max_concepts['板块'].isin(concepts_df['板块名称'])]
            within_max_ban = not intersect_df.empty
            if within_max_ban:
                logs.append(BanLogEntry(intersect_df, '梯队优势'))

        return (within_lu_930 or within_high_ban or within_max_ban), logs

    def _check_strong_stock_pre(self, symbol) -> (bool, list[BanLogEntry]):
        """强势个股"""
        pre_strong_df = self.pre_strong_stocks_cache
        # 查看是否在强势股列表，如果在，
        if symbol in pre_strong_df['代码'].values:
            # 按天遍历
            pre_strong_df = pre_strong_df[pre_strong_df['代码'] == symbol]
            logs = []
            # 打印哪天、入选理由、强势股排名（序号）、涨停统计、是否新高
            selected_columns = ['date', '入选理由', '序号', '涨停统计', '是否新高']
            pre_strong_df = pre_strong_df[selected_columns]
            pre_strong_df.rename(columns={'date': '入选日期', '序号': '强度排名'}, inplace=True)
            for _, row in pre_strong_df.iterrows():
                logs.append(BanLogEntry(pd.DataFrame(row).T, '强势个股榜单'))

            return True, logs

        return False, []

    # ---------------------------准备工作相关方法---------------------------
    def _refresh_daily_cache(self):
        """刷新数据缓存"""
        try:
            # 前 N 天强势个股
            self.pre_strong_stocks_cache = self._query_pre_strong_stocks(delta=3)  # TODO 参数化

            # 个股对应的概念板块
            self.stock_concepts_cache = self._query_stock_concepts()

            # 前一天的收盘数据
            self.last_close_data_cache = self._query_last_close_data()

            # Pre-day basic shapes
            self.last_shapes_data_cache = self._query_last_shapes_data()

            logging.info("数据缓存刷新成功")
        except Exception as e:
            logging.error(f"每日缓存刷新失败：{str(e)}")

    def _refresh_interval_cache(self):
        """刷新数据缓存"""
        try:
            if not self._is_trading_time():
                return

            limit_up_930_df = self._query_930_limit_ups()
            # 如果没有 930 数据，只能说明没有同步过 930数据，比如是 930 之后开始的监控。需要手动同步一次
            if limit_up_930_df.empty:
                self._sync_interval_data(self._get_clock().date().strftime('%Y%m%d'), '0925', '0930')
                limit_up_930_df = self._query_930_limit_ups()

            self.limit_up_current_cache = self._query_current_limit_ups()

            # 注意：当前涨停 并且 930 一字涨停，才是最终结果。否则，可能得到是 930 涨停、但是已经开板的个股
            self.limit_up_930_cache = limit_up_930_df[limit_up_930_df['代码'].isin(self.limit_up_current_cache['代码'])]

            logging.info(f"[{self._get_clock()}]数据缓存刷新成功")
        except Exception as e:
            logging.error(f"间隔缓存刷新失败：{str(e)}")

    # ---------------------------查询方法---------------------------
    def _query_daily_longhu_history(self, symbol: str, query_date: datetime = None,
                                    check_point: str = None) -> pd.DataFrame:
        """
        获取个股的龙虎榜当天截止到给定时间点的历史数据
        :param check_point: 时间点，例如：0935
        :param symbol: 股票代码，例如：000001
        :return:
        """
        return self._query_duration_longhu_history(symbol, query_date, start_time='0925', end_time=check_point)

    def _query_duration_longhu_history(self, symbol: str, query_date: datetime = None, start_time: str = None,
                                       end_time: str = None) -> pd.DataFrame:
        """
        获取个股的龙虎榜当天截止到给定时间点的历史数据（左开右闭）
        :param query_date: 查询日期
        :param start_time: 开始时间，例如：0935
        :param end_time: 结束时间，例如：1500
        :param symbol: 股票代码，例如：000001
        :return:
        """
        if query_date is None:
            query_date = self._get_clock()
        if start_time is None:
            start_time = '0925'
        # 去掉时间，以给定的时间点为准，过滤
        start_time_param = query_date.replace(hour=int(start_time[:2]), minute=int(start_time[2:])
                                              , second=0, microsecond=0)
        end_time_param = query_date.replace(hour=int(end_time[:2]), minute=int(end_time[2:])
                                            , second=0, microsecond=0)
        query = {
            'cal_date':
                {
                    '$lte': end_time_param,
                    '$gt': start_time_param,
                },
            '代码': symbol
        }
        df = self.querier.query('longhu_history', query)
        return df

    def _query_pre_strong_stocks(self, query_date: datetime = None, delta: int = 0) -> pd.DataFrame:
        """
            获取强势个股名单
            :param delta: 0-今天，大于0表示几天以来
        """
        # 将 now 中的时分秒去掉
        if query_date is None:
            query_date = self._get_clock()
        query_date = query_date.replace(hour=0, minute=0, second=0, microsecond=0)
        query = {
            'date':
                {
                    '$gte': self._get_pre_trade_days(query_date, delta),
                    '$lt': query_date,
                }
        }
        df = self.akshare_querier.query('longhu_strong_pre', query)
        return df

    def _query_stock_concepts(self) -> pd.DataFrame:
        """
        获取所有概念板块
        :return: 包含子板块代码和名称的 DataFrame
        """
        # Step 1: Get the latest cal_date
        latest_record = self.querier.query(
            'plate_stock',
            query={},
            projection={'cal_date': 1},
            limit=1,
            sort=[('cal_date', -1)]
        )
        if latest_record.empty:
            return pd.DataFrame()

        latest_cal_date = latest_record.iloc[0]['cal_date']

        # Step 2: Query all records with the same cal_date
        query = {'cal_date': latest_cal_date}
        df = self.querier.query('plate_stock', query=query,
                                projection={'_id': 0, '代码': 1, '名称': 1, '子板块代码': 1})
        if df.empty:
            return df

        df = df[['代码', '名称', '子板块代码']]

        # Extract unique 子板块代码
        sub_plate_codes = df['子板块代码'].unique().tolist()

        # 获取所有概念板块
        concept_df = self.querier.query('concept_plate')
        concept_df = concept_df[['代码', '名称']]
        concept_df['是否子版块'] = True
        # Merge with parent concept names
        parent_concept_df = self.querier.query('concept')
        parent_concept_df = parent_concept_df[['代码', '名称']]
        parent_concept_df['是否子版块'] = False
        concept_df = pd.concat([concept_df, parent_concept_df], ignore_index=True)
        if concept_df.empty:
            return df

        # 将 concept_df 的字段改名位 板块代码、板块名称
        concept_df.rename(columns={'代码': '板块代码', '名称': '板块名称'}, inplace=True)
        df = df.merge(concept_df[['板块代码', '板块名称', '是否子版块']], left_on='子板块代码', right_on='板块代码',
                      how='right')
        df = df.drop(columns=['子板块代码'])
        return df

    def _query_current_limit_ups(self, query_date: datetime = None, query=None) -> pd.DataFrame:
        if query is None:
            if query_date is None:
                query_date = self._get_clock()

            start_time, end_time = cal_current_5m_time_pair(query_date)
            query_date = query_date.replace(hour=int(end_time[:2]), minute=int(end_time[2:]), second=0, microsecond=0)
            query = {
                'cal_date': query_date,
                '当前涨幅':
                    {
                        '$gte': 9,  # 尽量少比较，不考虑 st
                    }

            }
        df = self.querier.query('longhu_history', query)
        # 调用判断是否涨停的逻辑
        limit_up_df = df[
            df.apply(lambda x: is_limit_up(x['代码'], self._get_last_close_price(x['代码']), x['价格'], x['身位']),
                     axis=1)]
        limit_up_df = limit_up_df.copy()
        # 一旦没有合适的数据，直接返回
        if not ('身位' in limit_up_df.columns):
            return pd.DataFrame()

        limit_up_df.loc[:, '连板数'] = limit_up_df['身位'].apply(extract_ban_count)
        return limit_up_df

    def _query_last_close_data(self, query_date=None):
        if query_date is None:
            query_date = self._get_clock()
        # 构造昨天 1500 的时间
        query_date = self._get_pre_trade_days(query_date, 1)
        query_date = query_date.replace(hour=15, minute=0, second=0, microsecond=0)
        query = {
            'cal_date': query_date,
        }
        df = self.querier.query('longhu_history', query)
        return df

    def _query_last_shapes_data(self, query_date=None):
        if query_date is None:
            query_date = self._get_clock()
        query_date = self._get_pre_trade_days(query_date, 1)
        query_date = query_date.replace(hour=0, minute=0, second=0, microsecond=0)
        query = {
            '日期': query_date,
        }
        df = self.akshare_querier.query('stock_shape', query)
        return df

    def _query_930_limit_ups(self, query_date: datetime = None) -> pd.DataFrame:
        if query_date is None:
            query_date = self._get_clock()

        query = {
            'cal_date':
                {
                    '$gte': query_date.replace(hour=9, minute=25, second=0, microsecond=0),
                    '$lte': query_date.replace(hour=9, minute=30, second=0, microsecond=0),
                },
            '当前涨幅':
                {
                    '$gte': 9,
                }
        }
        return self._query_current_limit_ups(query=query)

    def _query_stock_ticks(self, clock: datetime) -> pd.DataFrame:
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # df = ak.stock_zh_a_spot_em()
                df = EmDataFetcher.request()
                if df.empty:
                    return pd.DataFrame()
                # 改名：涨速
                if '涨速' not in df.columns:
                    df.rename(columns={'涨速': '区间涨速'}, inplace=True)
                if '5分钟涨跌' in df.columns:
                    df.rename(columns={'5分钟涨跌': '涨速'}, inplace=True)
                if '成交额' in df.columns:
                    df.rename(columns={'成交额': '成交'}, inplace=True)
                # 添加一列 时间
                df['时间'] = clock
                return df
            except Exception as e:
                logging.error(f"[AKShare]即时查询股票数据失败，重试 {attempt + 1}/{max_retries}：{str(e)}")
                if attempt == max_retries - 1:
                    logging.error("[AKShare]重试次数已用尽，返回空数据")
                    return pd.DataFrame()
                time.sleep(1)  # 等待 1 秒后重试

    # ---------------------------misc---------------------------
    def _is_today_trade_day(self) -> bool:
        """判断今天是否是交易日"""
        if self.trade_calendar is None:
            # 获取前后各30个交易日
            start_date = self._get_clock() - timedelta(days=30)
            self.trade_calendar = get_trade_date_list(start_date)

        return len(self.trade_calendar) > 0 and self._get_clock().date() in self.trade_calendar

    def _get_pre_trade_days(self, start_date: datetime, delta: int) -> datetime:
        """获取前 N 个交易日"""
        if self.trade_calendar is None or len(self.trade_calendar) == 0:
            raise ValueError("交易日历未初始化，请先调用 _is_today_trade_day() 方法")

        trade_days = [day for day in self.trade_calendar if day <= start_date.date()]
        # 如果没有找到交易日，说明超过了三十天
        if len(trade_days) == 0:
            raise ValueError(f"没有找到[{start_date}]的前 {delta} 个交易日，请检查交易日历: {self.trade_calendar}")
        pre_trade_day = trade_days[-1]
        if delta > 0:
            pre_trade_day = trade_days[-(delta + 1)]
        return datetime.combine(pre_trade_day, start_date.time())

    def _is_trading_time(self):
        if not self._is_today_trade_day():
            return False
        now = self._get_clock().time()
        return (dtime(9, 25) <= now <= dtime(11, 30)) or \
            (dtime(13, 0) < now <= dtime(15, 0))

    def _get_last_close_price(self, symbol):
        if self.last_close_data_cache is None or self.last_close_data_cache.empty:
            return 0

        last_close_price = self.last_close_data_cache[self.last_close_data_cache['代码'] == symbol]['价格'].values
        return last_close_price[0] if len(last_close_price) > 0 else 0

    def _get_concepts_of_stock(self, symbol, with_parent_concept=False) -> pd.DataFrame:
        """
        获取个股的概念板块，并添加子板块名称
        :param symbol: 股票代码，例如：000001
        :param with_parent_concept: 是否包含父概念
        :return: 包含子板块代码和名称的 DataFrame
        """
        if self.stock_concepts_cache is None or self.stock_concepts_cache.empty:
            return pd.DataFrame()

        # 过滤出当前股票的概念板块
        stock_concepts = self.stock_concepts_cache[self.stock_concepts_cache['代码'] == symbol]
        if stock_concepts.empty:
            return pd.DataFrame()
        if not with_parent_concept:
            stock_concepts = stock_concepts[stock_concepts['是否子版块'] == True]

        return stock_concepts[['板块代码', '板块名称']]

    def _get_clock(self, hit: bool = False) -> datetime:
        return datetime.now()

    def _get_clock_pause(self):
        return 1.0  # 1秒的暂停时间


def extract_ban_count(value):
    # 提取连板数
    if '天' in value:  # 如果包含 "天"，返回 0
        return 0
    match = pd.Series(value).str.extract(r'(\d+)')  # 提取数字部分
    if match.isna().iloc[0, 0]:  # 检查是否为 NaN
        return 1  # 默认值为 1
    return int(match.iloc[0, 0])  # 转换为整数


import sys

# ================ 测试用例 ================#
if __name__ == "__main__":
    # ak.stock_zh_a_spot_em()
    strategy = EnhancedBanStrategy()
    print("\n启动定时监控体系...")
    strategy.run_schedule()
