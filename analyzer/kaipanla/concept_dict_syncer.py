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
class ConceptSync(DailySync):

    def __init__(self):
        super().__init__()

    def _get_collection_name(self):
        return 'concept'

    def _get_column_mapping(self) -> dict:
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

