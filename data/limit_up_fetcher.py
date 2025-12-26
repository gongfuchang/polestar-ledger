import random
from datetime import datetime

import pandas as pd

from data.stats_fetcher import StatDataFetcher
from db.limit_up import insert_batch_data
import asyncio


class DailyLimitUpFetcher(StatDataFetcher):

    def get_trade_status_index(self):
        return 1

    def get_daily_data(self, date_str=''):
        if False:
            # 生成一个 DataFrame 的 mock 数据
            df = pd.DataFrame({
                '日期': [date_str],
                '代码': [symbol],
                '名称': ['mock'],
                '涨跌幅': [20.0],
                '最新价': [12.0],
                '成交额': [12000000.0],
                '流通市值': [100000000.0],
                '总市值': [200000000.0],
                '换手率': [10.0],
                '封板资金': [1000000.0],
                '首次封板时间': [datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
                '最后封板时间': [datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
                '炸板次数': [1],
                '涨停统计': ['1,2,3'],
                '连板数': [2],
                '所属行业': ['mock']
            })
            # 随机 sleep 0.02~0.06 秒
            asyncio.sleep(0.02 + 0.04 * random.random())
            return df

        df = ak.stock_zt_pool_em(date=date_str)
        return df

    def insert_batch_data(self, rows_df):
        insert_batch_data(self.conn, rows_df)



if __name__ == '__main__':
    import akshare as ak

    stock_zt_pool_previous_em_df = ak.stock_market_activity_legu()
    print(stock_zt_pool_previous_em_df)
