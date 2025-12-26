import unittest

from data.hot_search_fetcher import HotSearchFetcher
from datetime import datetime, timedelta

from db.host_search import get_history_data
from utils.db import get_db_session


class HotSearchFetcherTest(unittest.TestCase):
    def setUp(self):
        self.conn = get_db_session()
        self.fetcher = HotSearchFetcher(self.conn)

    def test_fetch_data(self):
        start_date = datetime.now() + timedelta(days=-21)
        self.fetcher.fetch_data(start_date.strftime('%Y-%m-%d'))

    def test_get_data(self):
        data = get_history_data(self.conn, '2024-01-01', '2024-11-29', '300059')
        assert len(data) > 0
        assert data['代码'][0] == '300059'

    def test_get_data_by_symbols(self):
        symbols = ['300059', '600030']
        data = get_history_data(self.conn, '2024-01-01', '2024-11-29', symbols)
        assert len(data) == 2
        assert data['代码'][0] in symbols


if __name__ == '__main__':
    unittest.main()