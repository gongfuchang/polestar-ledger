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
        self.query_date = datetime.strptime('2025-04-17', '%Y-%m-%d')

    def tearDown(self):
        """清理测试环境"""
        self.strategy.shutdown()

    def test_query_duration_longhu_history(self):
        result = self.strategy._query_duration_longhu_history(symbol='000001', query_date=self.query_date,
                                                              start_time='1430', end_time='1455')

        self.assertEqual(result.iloc[-1]['end_time'], '1455')
        self.assertEqual(result.iloc[0]['start_time'], '1430')

        result = self.strategy._query_duration_longhu_history(symbol='000001', query_date=self.query_date,
                                                              start_time='1450', end_time='1455')

        self.assertEqual(result.iloc[-1]['end_time'], '1455')
        self.assertEqual(result.iloc[0]['start_time'], '1450')

    def test_query_daily_longhu_history(self):
        result = self.strategy._query_daily_longhu_history(symbol='000001', query_date=self.query_date,
                                                           check_point='0940')
        self.assertEqual(result.iloc[-1]['end_time'], '0940')
        self.assertEqual(result.iloc[0]['start_time'], '0925')

    def test_query_pre_strong_stocks(self):
        result = self.strategy._query_pre_strong_stocks(query_date=self.query_date, delta=3)
        self.assertFalse(result.empty)
        symbol_df = result[result['代码'] == '002549']  # 凯美特气
        self.assertFalse(symbol_df.empty)
        self.assertEqual(symbol_df.iloc[0]['代码'], '002549')

    def test_query_stock_concepts(self):
        result = self.strategy._query_stock_concepts()
        self.assertFalse(result.empty)

        entry = result[result['板块代码'] == '801001'].iloc[0]  # 芯片
        self.assertEqual(entry['板块名称'], '芯片')
        self.assertEqual(entry['是否子版块'], False)

        entry = result[result['板块代码'] == '801222'].iloc[0]  # 光刻胶
        self.assertEqual(entry['板块名称'], '光刻胶')
        self.assertEqual(entry['是否子版块'], True)

    @patch('analyzer.daban.datetime')
    def test_get_concepts_of_stock(self, mock_datetime):
        query_date = datetime(2025, 4, 17, 10, 00)
        mock_datetime.now.return_value = query_date
        self.strategy._pre_market_prepare()
        result = self.strategy._get_concepts_of_stock('002549', True)
        self.assertFalse(result.empty)
        self.assertTrue('801001' in result['板块代码'].values)  # 芯片
        self.assertTrue('芯片' in result['板块名称'].values)
        self.assertTrue('801222' in result['板块代码'].values)  # 芯片
        self.assertTrue('光刻胶' in result['板块名称'].values)

    def test_query_current_limit_ups(self):
        curr_date_time = self.query_date.replace(hour=10, minute=30)
        result = self.strategy._query_current_limit_ups(query_date=curr_date_time)
        self.assertFalse(result.empty)
        self.assertIn('代码', result.columns)
        print(result['连板数'].values)

    @patch('analyzer.daban.datetime')
    def test_query_930_limit_ups(self, mock_datetime):
        query_date = datetime(2025, 4, 17, 10, 00)
        mock_datetime.now.return_value = query_date
        self.strategy._pre_market_prepare()

        result = self.strategy._query_930_limit_ups(query_date=query_date)
        self.assertFalse(result.empty)
        self.assertTrue(result.iloc[0]['start_time'] == '0925')
        self.assertTrue(result.iloc[0]['end_time'] == '0930')

    def test_cal_current_5m_time_pair(self):
        # 测试交易时间内的时间
        query_date = datetime.strptime('2025-04-02 10:32', '%Y-%m-%d %H:%M')
        result = cal_current_5m_time_pair(query_date)
        self.assertEqual(result, ("1025", "1030"))

        # 测试交易时间结束后的时间
        query_date = datetime.strptime('2025-04-02 16:00', '%Y-%m-%d %H:%M')
        result = cal_current_5m_time_pair(query_date)
        self.assertEqual(result, ("1455", "1500"))

        # 测试交易时间开始前的时间
        query_date = datetime.strptime('2025-04-02 09:00', '%Y-%m-%d %H:%M')
        result = cal_current_5m_time_pair(query_date)
        self.assertEqual(result, ("0925", "0930"))

        # 测试时间正好在5分钟边界
        query_date = datetime.strptime('2025-04-02 10:30', '%Y-%m-%d %H:%M')
        result = cal_current_5m_time_pair(query_date)
        self.assertEqual(result, ("1025", "1030"))

        # 测试时间在5分钟边界之前1分钟
        query_date = datetime.strptime('2025-04-02 10:29', '%Y-%m-%d %H:%M')
        result = cal_current_5m_time_pair(query_date)
        self.assertEqual(result, ("1020", "1025"))

    def test_is_limit_up_price(self):
        query_date = datetime.strptime('2025-04-03 00:00', '%Y-%m-%d %H:%M')
        last_close_df = self.strategy._query_last_close_data(query_date=query_date)

        # 4/3 的高涨幅数据作为测试：代码、当前价格、涨幅、预期涨停价
        test_data = [
            ['300871', '回盛生物', 34.99, 19.83, ''],
            ['838275', '驱动力', 10.43, 20.3, ''],
            ['300281', '金明精机', 7.04, 13.92, ''],
            ['839371', '欧福蛋业', 9.91, 11.35, ''],
            ['002165', '红宝丽', 7.03, 10.02, '首板'],
            ['000008', '神州高铁', 2.81, 10.2, '首板'],
            ['601008', '连云港  ', 4.25, 10.1, '首板'],
            ['301016', '雷尔伟', 27.1, 20.02, '首板'],
            ['000677', '恒天海龙', 4.25, 10.1, '首板'],
            ['000822', '山东海化', 6.35, 10.05, '首板'],
            ['001356', '富岭股份', 18.57, 10.01, '首板'],
            ['000599', '青岛双星', 4.8, 10.09, '首板'],
            ['600292', '远达环保', 13.59, 10.04, '首板'],
            ['300240', '飞力达', 7.5, 20.0, '首板'],
            ['002982', '湘佳股份', 21.33, 10.01, '首板'],
            ['603739', '蔚蓝生物', 15.16, 10.01, '3天2板'],
            ['001382', '新亚电缆', 27.13, 10.02, '首板'],
            ['301156', '美农生物', 18.64, 20.03, '首板'],
            ['603169', '兰石重装', 9.56, 10.01, '4天3板'],
            ['601086', '国芳集团', 5.24, 10.08, '首板'],
            ['600593', '大连圣亚', 34.28, 10.01, '首板'],
            ['002306', '中科云网', 2.39, 10.14, '首板'],
            ['603335', '迪生力  ', 4.48, 10.07, '首板'],
            ['002900', '哈三联', 13.39, 10.02, '3连板'],
            ['600215', '派斯林  ', 10.29, 10.05, '首板'],
            ['000722', '湖南发展', 13.07, 10.02, '2连板'],
            ['603718', '海利生物', 7.76, 10.07, '首板'],
            ['872351', '华光源海', 16.67, 29.93, '首板'],
            ['839729', '永顺生物', 10.58, 29.98, '首板'],
            ['600540', '新赛股份', 4.26, 10.08, '首板'],
            ['300485', '赛升药业', 8.77, 13.9, ''],
            ['871970', '大禹生物', 8.21, 10.2, '']]

        for symbol, name, cur_price, rate, expected in test_data:
            last_close_price = last_close_df[last_close_df['代码'] == symbol]['价格'].values[0]
            is_lu = is_limit_up(symbol=symbol, last_close_price=last_close_price, current_price=cur_price,
                                hint=expected)
            print(f'{symbol} ==>现价: {cur_price}, 昨收: {last_close_price}, 预期涨停价: {expected}, 结果: {is_lu}')
            self.assertEqual(is_lu, len(expected) > 0)
