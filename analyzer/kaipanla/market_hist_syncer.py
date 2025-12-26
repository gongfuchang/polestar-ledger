from datetime import datetime

import pandas as pd
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timedelta, date

from analyzer.kaipanla.dingpan_hist_syncer import DingpanHistSync
from analyzer.kaipanla.syncer import KaipanlaSync, IntervalSync, CascadeIntervalSync, DailySync
from utils.price import get_next_trade_date, get_trade_date_list
import requests
import json
import time
import random

"""
{  
  "info": {  
    "-1": "835",  
    "-10": "16",  
    "-2": "1240",  
    "-3": "1031",  
    "-4": "478",  
    "-5": "175",  
    "-6": "71",  
    "-7": "37",  
    "-8": "13",  
    "-9": "16",  
    "0": "67",  
    "1": "506",  
    "10": "11",  
    "2": "250",  
    "3": "112",  
    "4": "77",  
    "5": "59",  
    "6": "30",  
    "7": "23",  
    "8": "11",  
    "9": "5",  
    "DT": "33",  // 跌停
    "SJDT": "22",  // 实际跌停（过滤ST）
    "SJZT": "54",  // 实际涨停（过滤ST）
    "STDT": "11",  // ST 跌停
    "STZT": "10",  // ST涨停
    "SZJS": "1148",  // 上涨家数
    "XDJS": "3945",  // 下跌家数
    "ZSZDFB": "521,1661,38,161,324,15,71,215,7,11,38,1,34,16,0,145,146,9,",  
    "ZT": "64",  // 涨停
    "sign": "市场人气较好",  
    "szln": 72090875,  // 深证量能
    "qscln": 172590845,  // 全市场量能
    "s_zrcs": 79094859,  // 昨日深证量能
    "q_zrcs": 192606772,  // 昨日总量能
    "s_zrtj": 79094859,  
    "q_zrtj": 192606772  
  }
"""
class MarketHisSync(DingpanHistSync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'market_hist'

    def _get_info_rank_names(self) -> (str, str):
        return "HisZhangFuDetail", "HisZhangFuDetail"

    def _get_combined_index(self) -> list:
        return [(self.date_key, 1)]

    # TODO 只对 2024-3-19 及其之后的数据使用，之前的数据需要补足
    def _request2(self):
        import requests

        url = "https://apphis.longhuvip.com/w1/api/index.php"

        payload = {
            'a': "HisZhangFuDetail",
            'apiv': "w42",
            'c': "HisHomeDingPan",
            'PhoneOSNew': "1",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.21.0.2",
            'Day': "2025-11-19",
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
    syncer = MarketHisSync()
    # syncer._request2()
    # syncer.sync(start_date='20231020', verbose=False, concurrency=1)
    syncer.sync(start_date="20251222", verbose=True, concurrency=1)
