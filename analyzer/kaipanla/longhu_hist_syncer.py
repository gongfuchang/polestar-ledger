from datetime import datetime, timedelta, date

from analyzer.kaipanla.syncer import KaipanlaSync, IntervalSync
import requests
import json

TYPES_DICT = {
    "当前/区间涨幅": -4,
    "区间净额": 1,
    # "板块": -1,
    "区间成交": 8,
    "区间涨幅": 5,
    "当前涨幅": 6,
    "主力卖": 4,
    "价格": 10,
    "主力买": 3,
    "总市值": 25,
    "流通市值": 26,
    "实际流通": 2,
    "换手率": 18,
    "实际换手": 9,
    "买成占比": 11,
    "卖成占比": 12,
    "净成占比": 13,
    "买流占比": 15,
    "卖流占比": 15,
    "净流占比": 16,
    "量比": 17,
    "振幅": 19,
    "第四季度机构增仓": 29,
    "收盘价格": -2,
    "收盘涨幅": -3
}

# The corresponding mapping for the CSV columns
COLUMN_MAPPING = {
    0: '代码',
    1: '名称',
    4: '概念板块',
    5: '价格',
    6: '当前涨幅',
    7: '区间成交',
    8: '实际换手',
    9: '涨速',
    10: '实际流通',
    11: '主力买',
    12: '主力卖',
    13: '区间净额',
    14: '买成占比',
    15: '卖成占比',
    16: '净成占比',
    17: '买流占比',
    18: '卖流占比',
    19: '净流占比',
    20: '区间涨幅',
    21: '量比',
    23: '身位',
    25: '换手率',
    33: '振幅',
    34: '竞价量比',
    35: '竞价金额',
    36: '竞价涨幅',
    37: '总市值',
    38: '流通值',
    39: '板块',  # 涨停原因
    42: '上季度机构增仓',
    # 44: '归母净利润',
    # 47: '市盈率',
    53: '市净率',
    54: '收盘涨幅',
    55: '2分钟成交额',  # 最后两分钟成交额（元）
    56: '收盘价格',
    57: '区间涨幅-r',
    58: '人气值',
    59: '人气排名升降'
}

class LonghuHisSync(IntervalSync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'longhu_history'

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        return COLUMN_MAPPING

    def _get_stock_rank_names(self) -> (str, str):
        return "NewStockRanking", "HisStockRanking"

    def _get_info_rank_names(self) -> (str, str):
        return "RealRankingInfo_W8", "HisRankingInfo_W8"

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        return {
            'Isst': "0",
            'FilterMotherboard': "0",
            'Filter': "0",
            'Ratio': "6",
            'FilterBJS': "0",
            'FilterTIB': "0",
            'FilterGem': "0",
        }

    def _get_default_type(self) -> int:
        return list(TYPES_DICT.values())[0]

    def _request2(self):

        url = "https://apphwshhq.longhuvip.com/w1/api/index.php"
        url = "https://apphis.longhuvip.com/w1/api/index.php"
        payload = {
            'Order': "1",
            'a': "HisRankingInfo_W8",
            'st': "26",
            'c': "HisStockRanking",
            'PhoneOSNew': "1",
            'RStart': "1100",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.21.0.0",
            'Isst': "0",
            'index': "0",
            'Date': "2025-12-17",
            'REnd': "1415",
            'apiv': "w42",
            'Type': "1",
            'FilterMotherboard': "0",
            'Filter': "0",
            'Ratio': "6",
            'FilterBJS': "1",
            'FilterTIB': "0",
            'FilterGem': "0",
            '': ""
        }
        # payload = {
        #     'Order': "1",
        #     'a': "RealRankingInfo_W8",
        #     'st': "26",
        #     'c': "NewStockRanking",
        #     'PhoneOSNew': "1",
        #     # 'RStart': "",
        #     'DeviceID': "6e10c5020ea3f820",
        #     'VerSion': "5.21.0.2",
        #     'Isst': "0",
        #     'index': "0",
        #     'Date': "2025-12-16",
        #     # 'REnd': "",
        #     'apiv': "w42",
        #     'Type': "1",
        #     'FilterMotherboard': "0",
        #     'Filter': "0",
        #     'Ratio': "6",
        #     'FilterBJS': "1",
        #     'FilterTIB': "0",
        #     'FilterGem': "0",
        #     '': ""
        # }

        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 13; 2201122C Build/TKQ1.220807.001)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip"
        }

        response = requests.post(url, data=payload, headers=headers)

        # response text 中有 unicode 字符，需要进行解码
        content = response.text.encode('utf-8').decode('unicode_escape')
        print(content)

if __name__ == "__main__":
    syncer = LonghuHisSync()
    # syncer._request2()  # Call the method to execute the request
    syncer.sync(start_date=(datetime.now() - timedelta(1)).strftime("%Y%m%d"), verbose=True, forced_date=True, concurrency=5)