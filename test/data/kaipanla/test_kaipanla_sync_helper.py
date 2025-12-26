import unittest
from unittest.mock import patch, MagicMock

from analyzer.kaipanla.longhu_hist_syncer import LonghuHisSync
from analyzer.kaipanla.syncer_helper import check_dictionary, check_hist


class ApplicationRunner(unittest.TestCase):
    def setUp(self):
        self.syncer = LonghuHisSync()

    def tearDown(self):
        self.syncer.close()

    @patch('analyzer.kaipanla.syncer.KaipanlaSync._request')
    @patch('analyzer.kaipanla.syncer.KaipanlaSync._write')
    def test_mock_sync_hist(self, mock_request, mock_write):
        def mock_response(date, rstart, rend, index, history=True, type=-4, page_size=60):
            return make_data(page_size)

        # Set the side_effect of the mock to the function
        mock_request.side_effect = mock_response
        mock_write.return_value = None

        pairs = check_hist(table_name='longhu_history', base_line=5000, start_date='20250402')

        for query, dt, start_time, end_time in pairs:
            if start_time is None:
                print(f'{"-" * 20}需要补录数据: {dt} 整天{"-" * 20}')
                self.syncer.sync_daily(dt.strftime('%Y%m%d'))
            else:
                print(f'{"-" * 20}需要补录数据: {dt} {start_time} - {end_time}{"-" * 20}')
                self.syncer.sync_interval(dt.strftime('%Y%m%d'), start_time, end_time, concurrency=1)

    def test_check_dict(self):
        pairs = check_dictionary(table_name='plate_stock', base_line=60000, start_date='20250402')
        self.assertTrue(len(pairs) > 0)
        for query, dt in pairs:
            print(f'{"-" * 20}需要补录数据: {dt} 整天{"-" * 20}')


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
