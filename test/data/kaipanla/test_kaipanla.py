import asyncio
import time
import unittest
from datetime import datetime, date
from unittest.mock import patch, MagicMock

import pandas as pd

from analyzer.daban_post_sync import PostSyncer
from analyzer.kaipanla.longhu_hist_syncer import LonghuHisSync
from analyzer.kaipanla.syncer import REQUEST_COUNT_FLAG
from sync.query import KaipanlaQuery
from utils.price import get_trade_date_list, cal_5m_interval


def assertTrue(param):
    pass


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.syncer = LonghuHisSync()
        self.querier = KaipanlaQuery()
        self.post_syncer = PostSyncer()

    def tearDown(self):
        self.syncer.close()
        self.querier.close()
        self.post_syncer.close()

    def test_cal_5m_interval_util(self):
        intervals = cal_5m_interval()
        assert len(intervals) > 0, "Interval list should not be empty"
        print(intervals)
        for start, end in intervals:
            assert start < end, "Start time should be less than end time"

    @patch('analyzer.kaipanla.syncer.KaipanlaSync._request_longhu')
    def test_mock_sync_hist(self, mock_request_longhu):

        def mock_response(date, rstart, rend, index, history=True, type=-4, page_size=60):
            return make_data(page_size)

        # Set the side_effect of the mock to the function
        mock_request_longhu.side_effect = mock_response
        self.syncer.sync('20250101')

    def test_sync_hist(self):
        self.syncer.sync('20250401')

    def test_sync_intervals(self):
        asyncio.run(self.syncer.sync_interval('20250717', '1450', '1455', concurrency=1))

    def test_request2(self):
        self.syncer._request2()

    def test_cal_5m_interval(self):
        # Test the _cal_5m_interval method
        intervals = self.syncer._cal_5m_interval()
        assert len(intervals) > 0, "Interval list should not be empty"
        print(intervals)
        for start, end in intervals:
            assert start < end, "Start time should be less than end time"

    def test_request_longhu(self):
        # Test the _request_longhu method
        date_str = '20240924'
        start_time = '0925'
        end_time = '1500'
        index = 0
        page_size = 30
        data = self.syncer._request(date_str, start_time, end_time, type=1, index=index * page_size,
                                    page_size=page_size)
        # Convert the list to a DataFrame
        df = pd.DataFrame(data)

        # Save the DataFrame to a CSV file
        df.to_csv('test.csv', index=False)
        assert isinstance(data, list), "Data should be a list"
        assert len(data) > 0, "Data list should not be empty"

    def _check_longhu_hist(self, re_sync=False):
        start_date = datetime(2025, 4, 22)
        self.post_syncer._check_hist(start_date, re_sync=re_sync)

    def test_check_longhu_hist(self):
        self._check_longhu_hist(re_sync=False)

    def test_re_sync_longhu_hist(self):
        self._check_longhu_hist(re_sync=True)

    def test_concurrency_sync(self):
        # 测试并发数
        date_str = '20250423'
        start_time = '1455'
        end_time = '1500'
        concurrency = 10
        self.syncer.sync_interval(date_str, start_time, end_time, concurrency=concurrency)

    def test_sync_chunks(self):

        # Define side_effect for mock_request
        def mock_request_side_effect(date_str: str, rstart: str, rend: str, index: int, history: bool = True
                                     , type: int = 1, page_size: int = 60, **kwargs) -> list:
            time.sleep(0.1)  # Sleep for 10 milliseconds
            if kwargs.get(REQUEST_COUNT_FLAG):
                return [5379]
            return make_data(index, page_size=page_size)  # Simulate a successful response

        # Define side_effect for mock_bulk_write
        def mock_bulk_write_side_effect(operations, *args, **kwargs):
            time.sleep(0.1)  # Sleep for 10 milliseconds
            return len(operations)  # Simulate successful write

        # Assign side_effects
        self.syncer._request = MagicMock(side_effect=mock_request_side_effect)
        # Mock the `collection` attribute
        mock_collection = MagicMock()
        self.syncer.collection = mock_collection
        mock_bulk_write = MagicMock(side_effect=mock_bulk_write_side_effect)
        mock_collection.bulk_write = mock_bulk_write

        self.syncer.date_key = 'cal_date'
        self.syncer._get_column_mapping = MagicMock(return_value={0: '代码', 1: '名称', 2: '涨幅', 3: '板块'})
        self.syncer._get_combined_index = MagicMock(return_value=[('代码', 1), ('cal_date', 1)])
        self.syncer._must_return_data = MagicMock(return_value=True)
        self.syncer._should_include_unknown = MagicMock(return_value=False)

        date_str = '20250423'
        start_time = '1455'
        end_time = '1500'

        # Act
        asyncio.run(self.syncer.sync_interval(date_str, start_time, end_time, concurrency=5))


# Define a function to return different values based on input arguments

def make_data(index, page_size=60):
    jso = ['301665', 'N泰禾', '', 0, '专精特新、农药', 40.05, 289.97, 1221055635, 82.87, 0, 1438046874,
           204026330, -820015, 203206315, 16.71, 0.07, 16.64, 14.19, 0.06, 14.13, -11, 0, 0, '', '', 82.87, '',
           0, 0, 0, '', '', 0, 55.89, 0, 55935000, 338.17, 18022500000, 1438046874, '', 0, 0, 0, 0, 0, 0, 0, 0,
           0, '', 6266518, 0, 0, 5.29, 289.97, 9251670, 40.05, 289.97, 5172, 5, 0, 0, 0]
    page_size = 60
    total_items = 5300
    item = jso.copy()
    # 重复 N 次，模拟返回 N 条数据，
    items = [item.copy() for _ in range(page_size)]
    # 第一个元素是 股票代码，修改为： 300000 + 下标
    for i in range(len(items)):
        items[i][0] = str(300000 + i + index)
    # 假设有 5300 个股票，整除60后，返回不足60条数据
    last_page_index = (total_items // page_size) * page_size
    if index == last_page_index:
        items = items[:(total_items - last_page_index)]
    # 返回数据
    return items
