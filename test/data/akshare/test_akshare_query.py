import unittest

from test.data.akshare.test_akshare import assertTrue
from utils.price import *

import akshare as ak


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        # self.querier = AkshareQuery()
        self.querier = None
        print("setUp")

    def test_query_price_date_range(self):
        query = {
            "日期": {
                "$gte": datetime(2025, 3, 5),
                "$lte": datetime(2025, 3, 8)
            }
        }
        try:
            df = self.querier.query("price", query)
            print(df)
            assert len(df) > 0
        finally:
            self.querier.close()

    def test_query_price_by_symbol(self):
        query = {
            "$and":[
                {"symbol": "688053"},
                {"涨跌幅": {"$gte": 5}}
            ]
        }
        try:
            df = self.querier.query("price", query)
            print(df)
            assert len(df) > 0
            assertTrue(df['symbol'].iloc[0] == "688053")
            assertTrue(df['涨跌幅'].iloc[0] >= 5)
        finally:
            self.querier.close()

    def test_query_sse_daily_date_range(self):
        # 查询使用
        start = datetime(2022, 6, 15)
        end = datetime(2025, 3, 1)
        query = {
            "date": {
                "$gte": start,
                "$lte": end
            }
        }
        try:
            df = self.querier.query("sse_daily", query)

            # 查看所有可用数据集
            print(df)
            assert len(df) > 0
            assertTrue(start <= df['date'].iloc[0] <= end)
        finally:
            self.querier.close()

    def test_query_sse_daily_ttm(self):

        query = {
          '$and': [
              {'单日情况': '平均市盈率'},
              {'主板A': {
                    '$gte': 15,
                    '$lte': 100
              }}
          ]
        }

        try:
            pj = {
                "date": 1,
                "单日": 1,
                "主板A": 1
            }
            df = self.querier.query(collection="sse_daily", query=query, projection=pj)
            assert len(df) > 0

        finally:
            self.querier.close()

    def test_query_basic(self):
        stock_comment_detail_scrd_focus_em_df = ak.stock_comment_detail_scrd_focus_em(symbol="002261")
        print(stock_comment_detail_scrd_focus_em_df)