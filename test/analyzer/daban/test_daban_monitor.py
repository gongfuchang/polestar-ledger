import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta, date
import pandas as pd
from analyzer.daban import EnhancedBanStrategy
from analyzer.tools.clock import cal_current_5m_time_pair
from utils.price import is_limit_up, get_trade_date_list, cal_5m_interval


class TestEnhancedBanStrategy(unittest.TestCase):

    def setUp(self):
        """初始化测试环境"""
        self.strategy = EnhancedBanStrategy()
        self.query_date = datetime.strptime('2025-04-17 09:25', '%Y-%m-%d %H:%M')

        self.stock_basic_df = None

    def tearDown(self):
        """清理测试环境"""
        self.strategy.shutdown()

    @patch('analyzer.daban.EnhancedBanStrategy._get_clock_pause')
    @patch('analyzer.daban.EnhancedBanStrategy._get_clock')
    @patch('analyzer.daban.EnhancedBanStrategy._sync_data')
    @patch('analyzer.daban.EnhancedBanStrategy._query_stock_ticks')
    def test_schedule(self, mock_query_stock_ticks, mock_sync_data, mock_get_clock, mock_get_clock_pause):
        mock_get_clock_pause.return_value = 1.0 / 2
        # Mock 当前时间
        self.query_date = datetime(2025, 4, 29, 9, 24, 40)

        def get_clock(hit: bool = False):
            if hit:
                self.query_date = self.query_date + timedelta(seconds=20)
            return self.query_date

        mock_get_clock.side_effect = get_clock

        # Mock sync_data
        mock_sync_data.return_value = True

        # Mock query_stock_ticks

        mock_query_stock_ticks.side_effect = self.query_stock_ticks_from_1m

        """测试定时器调度"""
        # Mock the schedule_job method
        self.strategy.run_schedule()

    @patch('analyzer.daban.datetime')
    def test_query_stock_ticks_from_1m(self, mock_datetime):
        # Mock 当前时间
        clock = datetime(2025, 4, 18, 9, 39)
        mock_datetime.now.return_value = clock
        # Call the method
        result = self.query_stock_ticks_from_1m(clock)

        # Assertions
        self.assertIsInstance(result, pd.DataFrame)
        self.assertTrue(result.shape[0] > 5000)

    def query_stock_ticks_from_1m(self, clock: datetime) -> pd.DataFrame:
        if self.stock_basic_df is None:
            # 获取昨天的收盘数据
            last_close_df = self.strategy._query_last_close_data()
            self.stock_basic_df = last_close_df[['代码', '名称', '总市值', '流通值', '收盘价格']].set_index('代码')

        def query_1m_data(_clock):
            querier = self.strategy.akshare_querier
            clock_end = _clock.replace(second=0, microsecond=0)
            clock_start = _clock.replace(hour=9, minute=30, second=0, microsecond=0)
            if clock_end < clock_start:
                return pd.DataFrame()
            df = querier.query('stock_price_1m', {
                "时间": {
                    "$gte": clock_start,
                    "$lte": clock_end
                }
            })
            df.rename(columns={'symbol': '代码'}, inplace=True)
            df.set_index('代码', inplace=True, drop=False)
            return df

        # 获取当天和前一天的 1 分钟数据
        df_1m_today = query_1m_data(clock)
        if df_1m_today.empty:
            return pd.DataFrame()

        df_1m_pre = query_1m_data(clock - timedelta(days=1))  # TODO: 应从交易日历中获取前一个交易日

        # 按照 index 进行 groupby，取最后一个和倒数第5个
        df_last = df_1m_today.groupby(df_1m_today.index).last()
        df_2th_last = df_1m_today.groupby(df_1m_today.index).nth(-2)

        # 计算累计成交量
        df_1m_today['累计成交量'] = df_1m_today.groupby(df_1m_today.index)['成交量'].transform('sum')
        df_1m_pre['累计成交量'] = df_1m_pre.groupby(df_1m_pre.index)['成交量'].transform('sum')
        df_1m_today['累计成交额'] = df_1m_today.groupby(df_1m_today.index)['成交额'].transform('sum')

        df_1m_today_curr = df_1m_today.groupby(df_1m_today.index).last()
        df_1m_pre_curr = df_1m_pre.groupby(df_1m_pre.index).last()

        # 计算 1 分钟涨幅
        df_1m_today_curr['涨速'] = 100 * ((df_last['收盘'] / df_2th_last['收盘']) - 1)
        df_1m_today_curr['区间涨速'] = df_1m_today_curr['涨速']

        # 对齐
        self.stock_basic_df = self.stock_basic_df.reindex(df_1m_today_curr.index)
        df_1m_pre_curr = df_1m_pre_curr.reindex(df_1m_today_curr.index)
        # 计算量比
        df_1m_today_curr['量比'] = df_1m_today_curr['累计成交量'] / df_1m_pre_curr['累计成交量']

        if len(df_1m_today_curr[df_1m_today_curr['量比'].isna()]) > 100:
            print(f"量比计算异常: {len(df_1m_today_curr[df_1m_today_curr['量比'].isna()])} 条数据")

        # 计算涨跌幅
        df_1m_today_curr['涨跌幅'] = 100 * ((df_1m_today_curr['收盘'] / self.stock_basic_df['收盘价格']) - 1)

        # 计算换手率：累计成交额 / 前一日流通值 * 今天涨幅
        df_1m_today_curr['换手率'] = df_1m_today_curr['累计成交额'] / (
                    self.stock_basic_df['总市值'] * (df_1m_today_curr['涨跌幅'] / 100 + 1)) * 100
        df_1m_today_curr['实际换手率'] = df_1m_today_curr['累计成交额'] / (
                    self.stock_basic_df['流通值'] * (df_1m_today_curr['涨跌幅'] / 100 + 1)) * 100

        # 添加总市值和名称信息
        df_1m_today_curr['总市值'] = self.stock_basic_df['总市值']
        df_1m_today_curr['名称'] = self.stock_basic_df['名称']

        # 处理缺失值
        df_1m_today_curr.fillna(0)

        return df_1m_today_curr
