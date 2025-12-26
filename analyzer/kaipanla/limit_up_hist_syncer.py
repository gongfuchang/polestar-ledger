import datetime
from abc import abstractmethod, ABC

from analyzer.kaipanla.dingpan_hist_syncer import DingpanHistSync

TYPES_DICT = {
    "涨停": 4,
    "未涨停": 5,
}
PID_TYPE_DICT = {
    "一板": 1,
    "二板": 2,
    "三板": 3,
    "四板": 4,
    "更高": 5,
}
"""
"info": [
      [
        [
          "001331",
          "胜通能源",
          0,
          "",
          1765502700,
          "实控人变更",
          1084285184,
          3047782807,
          15506580,
          27120767,
          -11614187,
          27120784,
          "实控人变更、天然气",
          928804659,
          2.92,
          1,
          0,
          0,
          "",
          "801787",
          1
        ],
"""
COLUMN_MAPPING_SUCCESS = {
    0: "代码",  # "001331",
    1: "名称",  # "胜通能源",
    # 2: "",  # 0,
    # 3: "",
    4: "涨停时间",  # 1765502700, 精确到分
    5: "涨停原因",  # "实控人变更",
    6: "封单",  # 1084285184,
    7: "最大封单",  # 3047782807,
    8: "主力净额",  # 15506580,
    9: "主力买入",  # 27120767,
    10: "主力卖出",  # -11614187,
    11: "成交额",  # 27120784,
    12: "板块",  # "实控人变更、天然气", 多个值，中文顿号分隔
    13: "实际流通",  # 928804659,
    14: "实际换手",  # 2.92,
    15: "板数",  # 1, 1/2/3版
    16: "是否回封",  # 0, 是否回封
    17: "振幅",  # 0,
    18: "身位",  # "8天7板",
    19: "涨停原因_板块代码",  # "801787",
    20: "板块身位",  # 1，同样的涨停原因的个股数
    21: "价格",
    22: "涨幅",
}
COLUMN_MAPPING_UNSUCCESS = {
    0: "代码",  # "001331",
    1: "名称",  # "胜通能源",
    # 2: "",  # 0,
    # 3: "",
    4: "价格",
    5: "涨幅",
    6: "板块",  # 1084285184,
    7: "主力净额",  # 15506580,
    8: "主力买入",  # 27120767,
    9: "主力卖出",  # -11614187,
    10: "成交额",  # 27120784,
    11: "实际流通",  # 928804659,
    12: "实际换手",  # 2.92,
    13: "板数",  # 1, 1/2/3版
    14: "振幅",  # 0,
    15: "身位",  # "8天7板",
    16: "是否破板",  # 0/1, 是否涨停过、然后破板了
}
COLUMN_MAPPING_FIRST_UNSUCCESS = COLUMN_MAPPING_UNSUCCESS.copy()
COLUMN_MAPPING_FIRST_UNSUCCESS.update({
    13: "涨停时间",  # 1765502700, 精确到分
    17: "板数",  # 1, 0/1/2/3版
})


class LimitUpHisSync(DingpanHistSync):

    def __init__(self, limit_up_count: int, successful: bool):
        super().__init__()
        self.limit_up_count = limit_up_count
        self.successful = successful

    def _get_collection_name(self):
        return 'limit_up_hist'

    def _get_dingpan_column_mapping(self, date_str) -> dict:
        # 特殊处理：当天+未涨停+首板
        if not self.successful and self.limit_up_count == 1 and date_str == datetime.datetime.now().strftime('%Y%m%d'):
            return COLUMN_MAPPING_FIRST_UNSUCCESS
        # 返回映射关系
        return COLUMN_MAPPING_SUCCESS if self.successful else COLUMN_MAPPING_UNSUCCESS

    def _get_info_rank_names(self) -> (str, str):
        performance_type = 'DailyLimitPerformance' if self.successful else 'DailyLimitPerformance2'
        return performance_type, performance_type

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        payload = super()._get_extra_payload(payload, **kwargs)
        payload.update({
            'PidType': self.limit_up_count,
            'Type': TYPES_DICT['涨停'] if self.successful else TYPES_DICT['未涨停'],
        })
        return payload

    def _get_combined_index(self) -> list:
        combined_index = [('代码', 1), (self.date_key, 1)]
        combined_index.extend(self._get_extra_index_2_combine())
        return combined_index

    def _decorate_item(self, item: dict):
        item['收盘封板'] = 1 if self.successful else 0
        return item

    def _get_default_type(self) -> int:
        return list(TYPES_DICT.values())[0]

    def _must_return_data(self) -> bool:
        return False

    def _request2(self):
        import requests

        # url = "https://apphis.longhuvip.com/w1/api/index.php"
        url = "https://apphwshhq.longhuvip.com/w1/api/index.php"

        payload = {
            'Order': "0",
            'st': "2000",
            'a': "DailyLimitPerformance2",  # DailyLimitPerformance：涨停， DailyLimitPerformance2：未涨停
            'c': "HisHomeDingPan",
            'PhoneOSNew': "1",
            'DeviceID': "6e10c5020ea3f820",
            'VerSion': "5.21.0.2",
            'Index': "0",
            'PidType': "1",  # 1-一板 2-二板 3-三板 4-四板 5-更高
            'apiv': "w42",
            'Type': "5",  # 4-涨停，5-未涨停
            'Day': "2025-12-23",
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


class LimitUpHisAllSync(ABC):

    def sync_all(self, start_date: str = None, verbose: bool = True, concurrency: int = 5):
        limit_up_counts = PID_TYPE_DICT.values()
        successful_flags = [True, False]
        zip_entries = [(count, flag) for count in limit_up_counts for flag in successful_flags]
        for limit_up_count, successful in zip_entries:
            print(f'开始同步 {limit_up_count}板 {"成功" if successful else "未成功"} 的数据')
            syncer = LimitUpHisSync(limit_up_count, successful)
            syncer.sync(start_date=start_date, verbose=verbose, concurrency=concurrency, forced_date=True)


if __name__ == '__main__':
    limit_up_all_syncer = LimitUpHisAllSync()
    limit_up_all_syncer.sync_all(start_date='20240101', verbose=True, concurrency=1)

    # syncer = LimitUpHisSync(5, True)
    # # syncer.sync(start_date=datetime.datetime.now().strftime("%Y%m%d"), verbose=False, concurrency=1)
    # # syncer.sync(start_date='20251219', verbose=False, concurrency=1)
    # syncer._request2()
