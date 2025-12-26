
import asyncio
import unittest

from data.strong_pool_fetcher import StrongPoolFetcher
from datetime import datetime, timedelta

from db.strong_pool import get_history_strong_pools
from utils.db import get_db_session


class StrongPoolFetcherTest(unittest.TestCase):
    def setUp(self):
        self.conn = get_db_session()
        self.fetcher = StrongPoolFetcher(self.conn)

    def test_fetch_data(self):
        start_date = datetime.now() + timedelta(days=-21)
        self.fetcher.fetch_data(start_date.strftime('%Y-%m-%d'))

    def test_get_data(self):
        prices = get_history_strong_pools(self.conn, '920008', start_date='2024-01-01', end_date='2024-11-29')
        assert len(prices) > 0
        assert prices['代码'][0] == '920008'

    def test_get_data_by_symbols(self):
        symbols = ['920008', '430139']
        prices = get_history_strong_pools(self.conn, symbols, '2024-11-29')
        assert len(prices) == 2
        assert prices['代码'][0] in symbols