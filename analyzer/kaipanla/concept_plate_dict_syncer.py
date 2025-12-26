from datetime import datetime

import pandas as pd
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timedelta, date

from analyzer.kaipanla.concept_hist_syncer import TYPES_DICT
from analyzer.kaipanla.syncer import KaipanlaSync, IntervalSync, DailySync, ChunkEmptyException
from utils.price import get_next_trade_date, get_trade_date_list
import requests
import json
import time
import random


COLUMN_MAPPING = {
    0: "代码",
    1: "名称"
}

class ConceptPlateSync(DailySync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'concept_plate'

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        columns = COLUMN_MAPPING.copy()
        columns.update({
            2: '板块代码'
        })
        return columns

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

    def _decorate_response(self, result: list, payload, **kwargs) -> list:
        return [[*item[:2], kwargs.get('entry_id', '0')] for item in result] if result else []

    def _get_default_type(self) -> int:
        return 0

    def _sync_chunks(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs) -> list:
        entry_ids = self._get_cascade_entries()
        failed_requests = []
        for entry_id in entry_ids:
            print(f"{'-' * 12}当前遍历的条目: {entry_id}")
            kwargs['entry_id'] = entry_id
            try:
                frs = super()._sync_chunks(date_str, start_time, end_time, page_size, verbose=True, **kwargs)
                if frs:
                    failed_requests.extend(frs)
            except ChunkEmptyException as ex:
                # 如果没有数据，则跳以后都跳过
                pass

        return failed_requests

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