import asyncio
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
    1: "名称",
    2: "子板块代码"
}


class PlateStockSync(DailySync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'plate_stock'

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        return COLUMN_MAPPING

    def _get_stock_rank_names(self) -> (str, str):
        return "ZhiShuRanking", "ZhiShuRanking"

    def _get_info_rank_names(self) -> (str, str):
        return "ZhiShuStockList_W8", "ZhiShuStockList_W8"

    def _get_extra_index_2_combine(self) -> list:
        return [('子板块代码', 1)]

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        return {
            'PlateID': kwargs.get('entry_id', '0'),
            'TSZB': "0",
            'old': "1",
            'IsZZ': "0",
            'REnd': "1405",
            'apiv': "w39",
            'Type': "1",
            'IsKZZType': "0",
            'TSZB_Type': "0",
            'filterType': "0"
        }

    def _decorate_response(self, result: list, payload, **kwargs) -> list:
        return [[*item[:2], kwargs.get('entry_id', '0')] for item in result] if result else []

    def _get_default_type(self) -> int:
        return 0

    def _sync_chunks(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs) -> list:
        result = asyncio.run(self._sync_chunks_current(date_str, start_time, end_time, page_size, verbose=True, **kwargs))
        return [result for result in result if result]

    async def _sync_chunks_current(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs):
        # 概念+子版块组合，数目大概为 260+510=770
        entry_ids = self._get_cascade_entries()
        # 5个进程并发执行
        semaphore = asyncio.Semaphore(5)
        task = super()._sync_chunks

        async def fetch_data(entry_id):
            async with semaphore:
                try:
                    if verbose:
                        print(f"{'-' * 15}请求数据: {date_str} {start_time} - {end_time}， plate_id: {entry_id}")
                    args = {'entry_id': entry_id}
                    data = await asyncio.to_thread(
                        task,
                        date_str,
                        start_time,
                        end_time,
                        page_size=page_size,
                        verbose=verbose,
                        **args
                    )
                    return None
                except ChunkEmptyException as ex:
                    # 不是所有的plate里都包含数据
                    print(f"请求无数据: {date_str} {start_time} - {end_time}， plate_id: {entry_id}")
                    pass
                except Exception as e:
                    print(f"请求失败: {e}")
                    return {
                        'date': date_str,
                        'start_time': start_time,
                        'end_time': end_time,
                        'index': 0,
                        'page_size': page_size,
                        'error': str(e)
                    }

        # 执行所有任务
        failed_requests = await asyncio.gather(*[
            fetch_data(entry_id)
            for entry_id in entry_ids
        ])
        return failed_requests

    def _query_last_entries(self, db_name, key_name):
        date_col_name = 'cal_date'
        last_record = self.db[db_name].find_one(sort=[(date_col_name, -1)])
        if not last_record:
            return []
        last_date = last_record[date_col_name]
        query = {
            date_col_name: last_date
        }
        plate_df = self._query(db_name, query)
        return plate_df[key_name].tolist() if not plate_df.empty else []

    def _get_cascade_entries(self) -> list:
        plate_list = self._query_last_entries('concept_plate', '代码')
        # plate_concept_list = self._query_last_entries('concept_plate', '板块代码')
        # 还需要加上 concept 里没有子版块的板块
        concept_list = self._query_last_entries('concept', '代码')
        # 取出 concept 里没有的, 组合
        # return list(set(concept_list) - set(plate_concept_list)) + plate_list
        return plate_list + concept_list

    def _must_return_data(self) -> bool:
        return False

    def _request2(self):
        url = "https://apphwhq.longhuvip.com/w1/api/index.php"

        payload = {
            'Order': "1",
            'TSZB': "0",
            'a': "ZhiShuStockList_W8",
            'st': "60",
            'c': "ZhiShuRanking",
            'PhoneOSNew': "1",
            'RStart': "1010",
            'old': "1",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.18.0.4",
            'IsZZ': "0",
            'Index': "60",
            'REnd': "1405",
            'apiv': "w39",
            'Type': "1",
            'IsKZZType': "0",
            'PlateID': "801160",
            'TSZB_Type': "0",
            'filterType': "0"
        }

        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 13; 2201122C Build/TKQ1.220807.001)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip"
        }

        response = requests.post(url, data=payload, headers=headers)
        jso = json.loads(response.text)

        print(jso)
