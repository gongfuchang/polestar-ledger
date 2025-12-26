import unittest
from unittest.mock import patch

from policy.boost import *
from sync.akshare_sync import AkshareSync
from sync.query import AkshareQuery
from utils.price import *


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = AkshareSync('../../../config')

    def test_sync_price(self):
        try:
            self.syncer.sync_single('stock/price.yml')
        finally:
            self.syncer.close()

    def test_sync_price_sina(self):
        try:
            self.syncer.sync_single('stock/price_sina.yml')
        finally:
            self.syncer.close()

    def test_sync_price_1m(self):
        try:
            self.syncer.sync_single('stock/price_1m.yml')
        finally:
            self.syncer.close()

    def test_sync_price_1m_specify_dates(self):
        try:
            result = self.syncer.sync_single('stock/price_1m.yml',
                                             start_date='2025-05-08 14:09:00',
                                             end_date='2025-05-08 14:10:00',
                                             dt_format='%Y-%m-%d %H:%M:%S',
                                             sync_db=False)
            print(result)
        finally:
            self.syncer.close()

    def test_sync_price_5m(self):
        try:
            self.syncer.sync_single('stock/price_5m.yml')
        finally:
            self.syncer.close()

    def test_sync_sse_daily(self):
        try:
            self.syncer.sync_single('sse_daily.yml')
        finally:
            self.syncer.close()

    def test_sync_jgdy_tj(self):
        try:
            self.syncer.sync_single('jgdy_tj.yml')
        finally:
            self.syncer.close()
