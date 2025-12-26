import unittest
from unittest.mock import patch

from db.price import get_history_prices
from policy.boost import boost_over_fall
import pandas as pd
import os

from policy.boost import *
from utils.price import *


class TestBoostOverFall(unittest.TestCase):

    @patch('policy.boost.get_prices')
    @patch('policy.boost.get_history_prices')
    def test_boost_over_fall(self, mock_get_history_prices, mock_get_prices):
        # 从 CSV 文件读取数据并模拟 get_prices 返回值
        mock_get_prices.return_value = pd.read_csv('data/current_prices.csv', dtype={'代码': str})

        # 将"代码"这一列由 int 转为 str

        # 根据传入的 symbol 选择不同的 CSV 文件
        def side_effect(symbol, check_date, curr_date):
            file_path = f'data/{symbol}_daily.csv'
            if os.path.exists(file_path):
                return pd.read_csv(file_path, dtype={'代码': str})
            else:
                return pd.DataFrame()

        mock_get_history_prices.side_effect = side_effect

        # 捕获 print 输出
        with patch('builtins.print') as mocked_print:
            boost_over_fall('2024-10-08', '2024-11-22')
            mocked_print.assert_called_with('[2024-11-22]未超过 10/9 高点且最近处于上升期的超跌股： 002950')

    def test_run_boost_3m(self):
        boost_3b('2024-12-23', is_realtime=True)

    def test_generate_prices_mocks(self):
        df = get_prices('2024-11-22')
        df = get_history_prices('002950', '2024-10-08', '2024-11-22')
        df.to_csv(f'002950_daily.csv', index=False)

    def test_boost_over_fall(self):
        stocks = boost_over_fall('2024-10-08', '2024-12-05')
        print(stocks)

import tushare as ts
def get_stocklist():
    pro = ts.pro_api('d0bf482fc51bedbefa41bb38877e169a43d00bd9ebfa1f21d28151c7')
    stocklist=pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry,list_date')
    stocklist=pd.DataFrame(stocklist)
    return stocklist
if __name__ == '__main__':
    # unittest.main()
    print(get_stocklist())

