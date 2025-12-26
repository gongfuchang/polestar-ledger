import random
import time
from datetime import datetime

import akshare as ak
import pandas as pd

from data.batch_fetcher import Fetcher
from data.stats_fetcher import StatDataFetcher
from db.strong_pool import insert_batch_data
from utils.price import get_prices, get_trade_date_list
import asyncio
from tqdm.asyncio import tqdm
from functools import lru_cache


class StrongPoolFetcher(StatDataFetcher):

    def get_trade_status_index(self):
        return 3

    def get_daily_data(self, date_str=''):
        if False:
            # 生成一个 DataFrame 的 mock 数据
            df = pd.DataFrame({
                'trade_date': [date_str],
                'code': ['mock_code'],
                'name': ['mock_name'],
                'change_rate': [20.0],
                'latest_price': [12.0],
                'limit_up_price': [13.0],
                'turnover_amount': [12000000],
                'circulating_market_value': [100000000.0],
                'total_market_value': [200000000.0],
                'turnover_rate': [10.0],
                'speed_up': [5.0],
                'is_new_high': [1],
                'volume_ratio': [1.5],
                'limit_up_statistics': ['1,2,3'],
                'selection_reason': ['2'],
                'industry': ['mock_industry']
            })
            # 随机 sleep 0.02~0.06 秒
            asyncio.sleep(0.02 + 0.04 * random.random())
            return df

        df = ak.stock_zt_pool_strong_em(date=date_str)
        return df

    def insert_batch_data(self, rows_df):
        insert_batch_data(self.conn, rows_df)


if __name__ == '__main__':
    import akshare as ak

    stock_zt_pool_strong_em_df = ak.stock_zt_pool_strong_em(date='20241009')
    print(stock_zt_pool_strong_em_df)