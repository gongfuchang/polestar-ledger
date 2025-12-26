import unittest
from unittest.mock import patch

from policy.boost import *
from sync.akshare_sync import AkshareSync
from sync.query import AkshareQuery
from utils.price import *




class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = AkshareSync('../../../config')

    def test_sync_strong_pre(self):
        try:
            self.syncer.sync_single('longhu/strong_pre.yml')
        finally:
            self.syncer.close()

    def test_sync_limit_up_pre(self):
        try:
            self.syncer.sync_single('longhu/limit_up_pre.yml', True)
        finally:
            self.syncer.close()

    def test_sync_limit_up_broken_pre(self):
        try:
            self.syncer.sync_single('longhu/limit_up_broken_pre.yml')
        finally:
            self.syncer.close()

    def test_sync_limit_down_pre(self):
        try:
            self.syncer.sync_single('longhu/limit_down_pre.yml')
        finally:
            self.syncer.close()

    def test_sync_lhb_detail_daily(self):
        try:
            self.syncer.sync_single('longhu/lhb_detail_daily.yml')
        finally:
            self.syncer.close()

