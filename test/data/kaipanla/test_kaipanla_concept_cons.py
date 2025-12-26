import unittest
from datetime import datetime
from unittest.mock import patch

import pandas as pd

from analyzer.kaipanla.concept_dict_syncer import ConceptSync
from analyzer.kaipanla.concept_hist_syncer import ConceptHisSync
from analyzer.kaipanla.concept_plate_dict_syncer import ConceptPlateSync
from analyzer.kaipanla.syncer import KaipanlaSync


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = ConceptSync()
        self.plate_syncer = ConceptPlateSync()

    def tearDown(self):
        self.syncer.close()
        self.plate_syncer.close()

    def test_sync(self):
        date_str = datetime.now().strftime('%Y%m%d')
        self.syncer.sync(date_str)

    def test_sync_plate(self):
        date_str = datetime.now().strftime('%Y%m%d')
        self.plate_syncer.sync(date_str)
