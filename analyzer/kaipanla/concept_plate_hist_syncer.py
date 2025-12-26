from datetime import datetime

import pandas as pd
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timedelta, date

from analyzer.kaipanla.syncer import KaipanlaSync, IntervalSync, CascadeIntervalSync
from utils.price import get_next_trade_date, get_trade_date_list
import requests
import json
import time
import random

COLUMN_MAPPING = {
    0: "代码",
    1: "名称",
    2: "区间强度"
}


class ConceptPlateHisSync(CascadeIntervalSync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'concept_plate_history'

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        return COLUMN_MAPPING

    def _get_stock_rank_names(self) -> (str, str):
        return "ZhiShuRanking", "ZhiShuRanking"

    def _get_info_rank_names(self) -> (str, str):
        return "SonPlate_Info", "SonPlate_Info"

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        return {
            'PlateID': kwargs.get('entry_id', '0'),
            'DEnd': payload.get('REnd', '0'),
            'IsShow': '1',
        }

    def _get_default_type(self) -> int:
        return 0

    def _get_cascade_entries(self) -> list:
        date_col_name = 'cal_date'
        last_record = self.db['concept'].find_one(sort=[(date_col_name, -1)])
        if not last_record:
            return []
        last_date = last_record[date_col_name]
        query = {
            date_col_name: last_date
        }
        df = self._query('concept', query)
        return df['代码'].tolist() if not df.empty else []

    def _must_return_data(self) -> bool:
        return False

    def _request2(self):
        url = "https://apphis.longhuvip.com/w1/api/index.php"

        payload = {
            'a': "SonPlate_Info",
            'c': "ZhiShuRanking",
            'PhoneOSNew': "1",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.18.0.4",
            'DEnd': "1355",
            'IsShow': "1",
            'Date': "2025-04-14",
            'apiv': "w39",
            'PlateID': "801045"
        }

        payload = {'IsShow': "1", 'Order': '1', 'a': 'SonPlate_Info', 'st': 60, 'c': 'ZhiShuRanking', 'PhoneOSNew': '1',
                   'DeviceID': '6e10c5020ea3f820', 'VerSion': '5.18.0.4', 'index': 0, 'Index': 0, 'Date': '20250401',
                   'apiv': 'w39', 'Type': 1, 'RStart': '0925', 'REnd': '0930', 'PlateID': '801114', 'DEnd': '0930'}
        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 13; 2201122C Build/TKQ1.220807.001)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip"
        }

        response = requests.post(url, data=payload, headers=headers)

        # response text 中有 unicode 字符，需要进行解码
        content = response.text.encode('utf-8').decode('unicode_escape')
        print(content)


if __name__ == '__main__':
    syncer = ConceptPlateHisSync()
    syncer._request2()
