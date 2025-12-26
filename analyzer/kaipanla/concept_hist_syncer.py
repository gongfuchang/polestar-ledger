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

TYPES_DICT = {
    "区间强度": 1,
    "区间净额": 5,
    "第四季度机构增仓": 12,
    "2024年平均PE": 13,
    "2025年平均PE": 14,
    "300W大单净额": 11,
    "量比": 8,
}

COLUMN_MAPPING = {
    0: "代码",
    1: "名称",
    2: "区间强度",
    3: "换手",
    4: "涨速",
    5: "区间成交",
    6: "区间净额",
    7: "主买",
    8: "主卖",
    9: "量比",
    10: "流通值",
    11: "区间涨幅",
    12: "300W大单净额",
    13: "总市值",
    14: "第四季度机构增仓",
    15: "2024年平均PE",
    16: "2025年平均PE",
    17: "收盘强度",
    18: "涨幅"
}


class ConceptHisSync(IntervalSync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'concept_history'

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        return COLUMN_MAPPING

    def _get_stock_rank_names(self) -> (str, str):
        return "ZhiShuRanking", "ZhiShuRanking"

    def _get_info_rank_names(self) -> (str, str):
        return "RealRankingInfo", "RealRankingInfo"

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        return {
            'ZSType': "7"
        }

    def _get_default_type(self) -> int:
        return list(TYPES_DICT.values())[0]

    def _request2(self):
        import requests

        url = "https://apphwshhq.longhuvip.com/w1/api/index.php"

        payload = {
            'Order': "1",
            'a': "RealRankingInfo",
            'st': "30",
            'c': "ZhiShuRanking",
            'PhoneOSNew': "1",
            'RStart': "1130",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.21.0.2",
            'Index': "0",
            'REnd': "1305",
            'apiv': "w42",
            'Type': "1",
            'ZSType': "7",
            '': ""
        }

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
    syncer = ConceptHisSync()
    syncer._request2()