import random
import time
from datetime import datetime

import akshare as ak
import pandas as pd

from data.batch_fetcher import Fetcher
from data.stats_fetcher import StatDataFetcher
from db.host_search import insert_batch_data
from utils.price import get_prices, get_trade_date_list
import asyncio
from tqdm.asyncio import tqdm
from functools import lru_cache


class HotSearchFetcher(StatDataFetcher):

    def get_trade_status_index(self):
        return 2

    def get_daily_data(self, date_str=''):
        if False:
            # 生成一个 DataFrame 的 mock 数据
            df = pd.DataFrame({
                '交易日期': [date_str],
                '代码': ['mock_code'],
                '股票名称': ['mock'],
                '涨跌幅': ['+20.00%'],
                '所属板块名称': ['mock_sector'],
                '市场代码': ['mock_market_code'],
                '现价': [12.0],
                '市场缩写': ['mock_abbr'],
                '排名变化': [0],
                '市场': ['mock_market']
            # 随机 sleep 0.02~0.06 秒
            })
            asyncio.sleep(0.02 + 0.04 * random.random())
            return df

        df = ak.stock_hot_search_baidu(date=date_str)
        return df

    def insert_batch_data(self, rows_df):
        insert_batch_data(self.conn, rows_df)


if __name__ == '__main__':
    import akshare as ak

    stock_hot_search_df = ak.stock_hot_search_baidu(date='20241129')
    print(stock_hot_search_df)