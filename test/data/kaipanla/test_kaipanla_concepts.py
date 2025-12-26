import unittest
from unittest.mock import patch

import pandas as pd

from analyzer.kaipanla.concept_hist_syncer import ConceptHisSync
from analyzer.kaipanla.syncer import KaipanlaSync


def assertTrue(param):
    pass


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = ConceptHisSync()

    def tearDown(self):
        self.syncer.close()

    def test_sync(self):
        self.syncer.sync('20250401')

    def test_request_concept(self):
        # Test the _request_longhu method
        date_str = '20250401'
        start_time = '1430'
        end_time = '1500'
        index = 66
        page_size = 60
        data = self.syncer._request(date_str, start_time, end_time, type=1, index=index * page_size, page_size=page_size)
        # Convert the list to a DataFrame
        df = pd.DataFrame(data)

        # Save the DataFrame to a CSV file
        df.to_csv('concept_test.csv', index=False)
        assert isinstance(data, list), "Data should be a list"
        assert len(data) > 0, "Data list should not be empty"

    def test_request2(self):
        self.syncer.request2()
