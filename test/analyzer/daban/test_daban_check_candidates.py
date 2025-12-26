import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime
import pandas as pd
from analyzer.daban import EnhancedBanStrategy
from analyzer.tools.log import BanLogEntry, get_tabulate_candidates_info, get_notify_candidates_info


class TestEnhancedBanStrategy(unittest.TestCase):

    def setUp(self):
        """初始化测试环境"""
        self.strategy = EnhancedBanStrategy()
        self.query_date = datetime.strptime('2025-04-02', '%Y-%m-%d')

    def tearDown(self):
        """清理测试环境"""
        self.strategy.shutdown()

    @patch('analyzer.daban.datetime')
    def test_check_break_through_shape(self, mock_datetime):
        # Mock 当前时间
        mock_datetime.now.return_value = datetime(2025, 4, 18, 9, 31, 0)
        self.strategy._pre_market_prepare()

        result, logs = self.strategy._check_breakout_shape('000020')  # 深华发A

        # 断言结果
        self.assertTrue(result)
        self.assertEqual(len(logs), 2)
        self.assertEqual(logs[0].desc, '基本形态')
        self.assertEqual(logs[0].stock_data['形态'].values[2], '两只乌鸦')



    @patch('analyzer.daban.datetime')
    def test_check_money_flow(self, mock_datetime):
        # Mock 当前时间
        mock_datetime.now.return_value = datetime(2025, 4, 18, 9, 31, 0)

        # 调用方法
        result, log_entry = self.strategy._check_money_flow('002090')  # 金智科技

        # 断言结果
        self.assertTrue(result)
        self.assertEqual(log_entry.desc, '资金流')
        self.assertFalse(log_entry.stock_data.empty)
        sell_amount = log_entry.stock_data.iloc[0]['主力卖']
        buy_amount = log_entry.stock_data.iloc[0]['主力买']
        nut_amount = log_entry.stock_data.iloc[0]['区间净额']
        self.assertTrue(sell_amount < 0)
        self.assertTrue(buy_amount > 0)
        self.assertEqual(nut_amount, sell_amount + buy_amount)

        sell_percent = log_entry.stock_data.iloc[0]['卖成占比']
        buy_percent = log_entry.stock_data.iloc[0]['买成占比']
        nut_percent = log_entry.stock_data.iloc[0]['净成占比']
        self.assertTrue(sell_percent > 0)
        self.assertTrue(buy_percent > 0)
        self.assertEqual(round(nut_percent, 1), round(buy_percent - sell_percent, 1))

    @patch('analyzer.daban.datetime')
    def test_check_within_strong_board(self, mock_datetime):
        # Mock 当前时间
        mock_datetime.now.return_value = datetime(2025, 4, 18, 9, 35)

        self.strategy._pre_market_prepare()
        self.strategy._refresh_interval_cache()

        # 调用方法
        # 国中水务：概念板块[医药] 有“立方制药” 925一字板加速，4连板身位优势，梯队 4+1
        result, logs = self.strategy._check_within_strong_board('600187')

        # 断言结果
        self.assertTrue(result)
        self.assertIsInstance(logs, list)
        self.assertGreater(len(logs), 0)
        self.assertTrue(any(log.desc == '一字板加速' for log in logs))
        self.assertTrue(any(log.desc == '身位（连板数大于3）优势' for log in logs))
        self.assertTrue(any(log.desc == '高位板（连板数大于4）梯队优势' for log in logs))

        # 验证日志条目内容
        for log in logs:
            self.assertIsInstance(log, BanLogEntry)
            self.assertIsNotNone(log.data)
            self.assertIsInstance(log.desc, str)

    @patch('analyzer.daban.datetime')
    def test_check_strong_stock_pre(self, mock_datetime):
        # Mock 当前时间
        mock_datetime.now.return_value = datetime(2025, 4, 17, 10, 00)
        self.strategy._pre_market_prepare()

        # Act
        result, logs = self.strategy._check_strong_stock_pre('001234')  # 泰慕士

        # Assert
        self.assertTrue(result)
        self.assertIsInstance(logs, list)
        self.assertEqual(len(logs), 4)
        self.assertIsInstance(logs[0], BanLogEntry)
        self.assertEqual(logs[0].desc, '强势个股榜单')
        self.assertFalse(logs[0].stock_data.empty)

    def _get_candiates_test_data(self):
        # 构造测试数据
        test_data = pd.DataFrame({
            '代码': ['000001', '688605', '920116', '301581'],  # 增加两行数据
            '时间': [
                datetime(2025, 4, 18, 9, 35),
                datetime(2025, 4, 18, 9, 30, 20),
                datetime(2025, 4, 18, 9, 40),
                datetime(2025, 4, 18, 9, 45)
            ],
            '成交量': [100000000.4, 2000000000, 150000000, 250000000],
            '名称': ['测试股票1', '测试股票2', '测试股票3', '测试股票4'],
            '涨跌幅': [5.0, 6.0, 4.5, 7.0],
            '量比': [2.0, 1.8, 1.5, 2.2],
            '涨速': [3.5, 4.0, 2.5, 5.0],
            '总市值': [30e8, 50e8, 20e8, 60e8],
            '形态': [
                (True, [BanLogEntry(pd.DataFrame({'形态': ['Eyes', '天眼地量', 100]}), '平台突破')]),
                (True, [BanLogEntry(pd.DataFrame({'形态': ['Tristar Pattern', '三星', 1]}), '基本形态')]),
                (True, [BanLogEntry(pd.DataFrame({'形态': ['Three Black Crows', '三只乌鸦', -100]}), '基本形态')]),
                (False, [])
            ],
            '资金流': [
                (True, [
                    BanLogEntry(pd.DataFrame({'主力买': [10000000001.2], '主力卖': [-50], '区间净额': [50]}), '资金流')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'主力买': [200555], '主力卖': [-100], '区间净额': [100]}), '资金流')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'主力买': [500000], '主力卖': [-200], '区间净额': [300]}), '资金流')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'主力买': [800000], '主力卖': [-400], '区间净额': [400]}), '资金流')
                ])
            ],
            '强势板块': [
                (True, [
                    BanLogEntry(pd.DataFrame({'板块': ['医药'], '连板数': [4], '身位': ['5+2+1']}), '梯队优势')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'板块': ['科技'], '连板数': [3]}), '一字板加速'),
                    BanLogEntry(pd.DataFrame({'板块': ['科技'], '连板数': [3]}), '身位优势'),
                    BanLogEntry(pd.DataFrame({'板块': ['算力'], '连板数': [5], '身位': ['5+2+1']}),
                                '高位板（连板数大于4）梯队优势')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'板块': ['新能源'], '连板数': [2]}), '板块优势')
                ]),
                (False, [])
            ],
            '强势个股': [
                (True, [
                    BanLogEntry(pd.DataFrame({'入选日期': ['2025-04-01'], '强度排名': [1]}), '强势个股榜单')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'入选日期': ['2025-04-02'], '强度排名': [2]}), '强势个股榜单')
                ]),
                (True, [
                    BanLogEntry(pd.DataFrame({'入选日期': ['2025-04-03'], '强度排名': [3]}), '强势个股榜单')
                ]),
                (False, [])
            ]
        })
        return test_data

    def test_print_tablulate_analyze_candidates(self):
        test_data = self._get_candiates_test_data()
        info = get_tabulate_candidates_info(test_data)
        print(info)

    def test_print_markdown_analyze_candidates(self):
        test_data = self._get_candiates_test_data()
        fragments = get_notify_candidates_info(test_data, 600)
        self.assertEqual(len(fragments), 4)

        fragments = get_notify_candidates_info(test_data, 2048)
        self.assertEqual(len(fragments), 2)

        fragments = get_notify_candidates_info(test_data, 100000)
        self.assertTrue(isinstance(fragments, str))


