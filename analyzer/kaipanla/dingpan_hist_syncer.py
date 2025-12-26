from datetime import datetime

import pandas as pd
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timedelta, date

from analyzer.kaipanla.syncer import KaipanlaSync, IntervalSync, CascadeIntervalSync, DailySync, ChunkEmptyException
from utils.price import get_next_trade_date, get_trade_date_list
import requests
import json
import time
import random


class DingpanHistSync(DailySync):

    def __init__(self):
        super().__init__()

    def _get_stock_rank_names(self) -> (str, str):
        return "HomeDingPan", "HisHomeDingPan"

    def _get_date_param_name(self):
        return 'Day'

    def _get_extra_payload(self, payload: dict = None, **kwargs) -> dict:
        return {"st": 2000}

    def _get_default_type(self) -> int:
        return 1

    def _get_column_mapping(self) -> dict:
        # 返回映射关系
        return {}

    def _get_dingpan_column_mapping(self, date_str: str) -> dict:
        return self._get_column_mapping()

    def _customized_response(self) -> bool:
        return True

    def _decorate_item(self, item: dict):
        return item

    def _sync_chunks(self, date_str, start_time, end_time, page_size, verbose=True, **kwargs) -> list:
        chunk_failed_requests = []
        index = 0
        while True:
            if verbose:
                print(f"{'-' * 15}请求数据: {date_str} ")
            items = []
            try:
                data = self._request(
                    date_str,
                    force_date_str=False,
                    index=index * page_size,
                    page_size=page_size,
                    **kwargs
                )
                info_json = data['info']
                if not info_json:
                    if self._must_return_data():
                        raise RuntimeError("没有获取到数据，也没抛出异常，需要重试！")

                # 如果 info_json 是一个 dict，直接写入
                if isinstance(info_json, dict):
                    item = {self.date_key: datetime.strptime(date_str + end_time, '%Y%m%d%H%M')}
                    item.update(info_json)
                    items.append(self._decorate_item(item))
                elif isinstance(info_json, list):
                    # 第一个元素是数据列表
                    list_data = info_json[0]
                    if self._must_return_data() and (not list_data or len(list_data) == 0):
                        raise ChunkEmptyException("没有数据")
                    # 把 date、end_time 合并成一个日期时间字段，存入数据中
                    for arr in list_data:
                        # item 是一个数组，按照 mapping 映射成字典
                        item = dict()
                        item[self.date_key] = datetime.strptime(date_str + end_time, '%Y%m%d%H%M')
                        mapping = self._get_dingpan_column_mapping(date_str)
                        for i in range(len(arr)):
                            if i in mapping:
                                item[mapping[i]] = arr[i]
                            else:
                                if self._should_include_unknown():
                                    item[f"Unknown-{i}"] = arr[i]

                        items.append(self._decorate_item(item))
                else:
                    raise RuntimeError(f"无法解析返回的数据格式！{info_json}")
            except Exception as e:
                print(f"请求失败: {e}")
                chunk_failed_requests.append({
                    'date': date_str,
                    'start_time': start_time,
                    'end_time': end_time,
                    'index': index * page_size,
                    'page_size': page_size,
                    'error': str(e)
                })
                break

            if (not items or len(items) == 0) and not self._must_return_data():
                # raise ChunkEmptyException("没有数据，也不强制返回数据，跳过...")
                break

            # 数据存入数据库
            # 构建批量更新操作
            self._write(items)

            index += 1

            if len(data) < page_size:
                break

        return chunk_failed_requests
