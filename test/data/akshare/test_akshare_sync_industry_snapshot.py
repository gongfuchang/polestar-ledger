import unittest
from unittest.mock import patch

from policy.boost import *
from sync.akshare_sync import AkshareSync
from sync.query import AkshareQuery
from utils.price import *




class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = AkshareSync('../../../config')

    def test_sync_board_name(self):
        try:
            self.syncer.sync_single('industry/board_name.yml')
        finally:
            self.syncer.close()

    def test_sync_board_cons(self):
        try:
            self.syncer.sync_single('industry/board_cons.yml')
        finally:
            self.syncer.close()

    def test_sync_concept_name(self):
        try:
            self.syncer.sync_single('industry/concept_name.yml')
        finally:
            self.syncer.close()

    def test_sync_concept_cons(self):
        try:
            self.syncer.sync_single('industry/concept_cons.yml')
        finally:
            self.syncer.close()