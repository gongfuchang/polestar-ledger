import unittest
from unittest.mock import patch

from policy.boost import *
from utils.price import *


class ApplicationRunner(unittest.TestCase):

    def test_run_boost_3m(self):
        boost_3b('2024-11-14', is_realtime=True)

    def test_generate_prices_mocks(self):
        df = get_prices('2024-11-22')
        df = get_history_prices('002950', '2024-10-08', '2024-11-22')
        df.to_csv(f'002950_daily.csv', index=False)

    def test_boost_over_fall(self):
        stocks = boost_over_fall('2024-10-08', '2024-11-22')
        print(stocks)
