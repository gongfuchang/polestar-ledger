import unittest
from unittest.mock import patch

from policy.boost import *
from sync.akshare_sync import AkshareSync
from sync.query import AkshareQuery
from utils.price import *




class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = AkshareSync('../../../config')

    def test_sync_ipo(self):
        try:
            self.syncer.sync_single('stock/ipo.yml')
        finally:
            self.syncer.close()


