import unittest

from data.limit_up_fetcher import DailyLimitUpFetcher
from datetime import datetime, timedelta

from db.limit_up import get_history_limit_ups
from utils.db import get_db_session


class ApplicationRunner(unittest.TestCase):
    def setUp(self):
        self.conn = get_db_session()
        self.fetcher = DailyLimitUpFetcher(self.conn)

    def test_fetch_data(self):
        start_date = datetime.now() + timedelta(days=-21)
        self.fetcher.fetch_data(start_date.strftime('%Y-%m-%d'))

    def test_get_data(self):
        prices = get_history_limit_ups(self.conn, '300229', start_date='2024-01-01', end_date='2024-11-29')
        assert len(prices) > 0
        assert prices['代码'][0] == '300229'

    def test_get_data_by_symbols(self):
        symbols = ['300229', '601933']
        prices = get_history_limit_ups(self.conn, symbols, '2024-11-29')
        assert len(prices) == 2
        assert prices['代码'][0] in symbols
