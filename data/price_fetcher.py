import random

import akshare as ak
import pandas as pd

from data.batch_fetcher import Fetcher
from db.price import insert_batch_data
import asyncio

class DailyPriceFetcher(Fetcher):

    def get_trade_status_index(self):
        return 0

    def get_daily_data(self, symbol='', date_str=''):
        if False:
            # 生成一个 DataFrame 的 mock 数据
            df = pd.DataFrame({
                '日期': [date_str],
                '股票代码': [symbol],
                '开盘': [10.0],
                '收盘': [12.0],
                '最高': [13.0],
                '最低': [9.0],
                '成交量': [1000000],
                '成交额': [12000000.0],
                '振幅': [10.0],
                '涨跌幅': [20.0],
                '涨跌额': [2.0],
                '换手率': [10.0]
            })
            # 随机 sleep 0.02~0.06 秒
            asyncio.sleep(0.02 + 0.04 * random.random())
            return df

        df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=date_str, end_date=date_str, adjust="qfq")
        return df

    def insert_batch_data(self, rows_df):
        insert_batch_data(self.conn, rows_df)
