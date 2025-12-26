import asyncio
import unittest

from data.price_fetcher import DailyPriceFetcher
from db.price import get_history_prices
from datetime import datetime, timedelta

from utils.db import get_db_session


class ApplicationRunner(unittest.TestCase):
    def setUp(self):
        self.conn = get_db_session()
        self.fetcher = DailyPriceFetcher(self.conn)

    def test_fetch_all_prices_data(self):
        start_date = '2023-12-31'
        asyncio.run(self.fetcher.fetch_data(start_date))

    def test_fetch_prices_data(self):
        start_date = datetime.now() + timedelta(days=-2)
        asyncio.run(self.fetcher.fetch_data(start_date.strftime('%Y-%m-%d')))

    def test_get_prices(self):
        prices = get_history_prices(self.conn, '300229', start_date='2024-10-08', end_date='2024-11-22')
        assert len(prices) > 0
        assert prices['代码'][0] == '300229'

    def test_get_prices_by_symbols(self):
        symbols = ['000002', '300229']
        prices = get_history_prices(self.conn, symbols, '2024-11-22')
        assert len(prices) == 2
        assert prices['代码'][0] in symbols
