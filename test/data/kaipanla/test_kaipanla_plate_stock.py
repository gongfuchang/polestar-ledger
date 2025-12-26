import unittest
from datetime import datetime
from unittest.mock import patch

import pandas as pd

from analyzer.kaipanla.concept_plate_hist_syncer import ConceptPlateHisSync
from analyzer.kaipanla.concept_hist_syncer import ConceptHisSync
from analyzer.kaipanla.plate_stock_dict_syncer import PlateStockSync
from analyzer.kaipanla.syncer import KaipanlaSync


def assertTrue(param):
    pass


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = PlateStockSync()

    def tearDown(self):
        self.syncer.close()

    def test_sync(self):
        date_str = datetime.now().strftime('%Y%m%d')
        self.syncer.sync('20250429')

    def test_get_cascade_entries(self):
        entries = self.syncer._get_cascade_entries()
        assert len(entries) > 0, "Entries should not be empty"
        print(entries)

    def test_request2(self):
        self.syncer._request2()