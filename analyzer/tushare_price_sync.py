import akshare as ak
from datetime import datetime, date

import pandas as pd

from sync.akshare_sync import AkshareSync
from sync.query import KaipanlaQuery, AkshareQuery
from utils.price import get_trade_date_list, cal_5m_interval, get_market_by_symbol


class PriceSyncer:
    def __init__(self):
        self.akshare_syncer = AkshareSync('../config')

        self.kpl_querier = KaipanlaQuery()
        self.ak_querier = AkshareQuery()

    def close(self):
        self.akshare_syncer.close()
        self.kpl_querier.close()
        self.ak_querier.close()

    def sync(self, start_date: str = None):
        """
        Sync the post data to the database.
        """
        if start_date is None:
            start_date = datetime.now()

        self._sync_hist(start_date, True)

        # try:
        #     self._sync_hist(start_date, True)
        # except Exception as e:
        #     print(f'同步今日数据失败: {e}')

    def _cal_ipo_dates(self, symbols):
        df_ipo_info = ak.stock_xgsr_ths()
        df_symbols = pd.DataFrame({'股票代码': symbols})
        df_ipo_info = df_symbols.merge(df_ipo_info, on='股票代码', how='left')
        df_ipo_info['上市日期'] = df_ipo_info['上市日期'].fillna(pd.NA)
        return df_ipo_info

    def _cal_symbols(self):
        # 获取 longhu_history 数据表中最新的一条记录
        df_one = self.kpl_querier.query('longhu_history', limit=1, sort=[('cal_date', -1)])
        dt = df_one.iloc[0]['cal_date']
        query_date = datetime.combine(dt, datetime.min.time())
        query_date = query_date.replace(hour=9, minute=30, second=0, microsecond=0)
        query = {
            'cal_date': query_date
        }
        df = self.kpl_querier.query('longhu_history', query, projection={'代码': 1})
        return df['代码'].tolist()

    def _sync_hist(self, start_date: str = None, re_sync=False):
        if start_date is None:
            start_date = datetime.now().date()
        else:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        total_trade_dates: list[date] = get_trade_date_list(start_date)
        symbols = self._cal_symbols()
        lost_symbols = []
        for symbol in symbols:
            query = {
                'symbol': f'{get_market_by_symbol(symbol)}{symbol}',
                'date': {'$gte': datetime.combine(start_date, datetime.min.time())}  # Convert to datetime
            }
            df = self.ak_querier.query('stock_price_sina', query, projection={'_id': 1})
            # 如果没有数据，则需要补录
            if df.shape[0] == 0:
                # print(f'{"-" * 20}需要补录数据: {symbol}{"-" * 20}')
                lost_symbols.append(symbol)

            if df.shape[0] != len(total_trade_dates) - 2:
                print(f'{"-" * 20}需要补录数据: {symbol}，已有数据: {df.shape[0]}, 需要补录: {len(total_trade_dates)}{"-" * 20}')
                lost_symbols.append(symbol)

        # 计算 end_date
        df_one = self.ak_querier.query('stock_price_sina', limit=1, sort=[('date', -1)])
        if df_one.shape[0] == 0:
            end_date = datetime.now().date()
        else:
            end_date = df_one.iloc[0]['date'].date()

        print(f'总共需要补录数据: {len(lost_symbols)}')
        df = self._cal_ipo_dates(lost_symbols)
        for index, row in df.iterrows():
            if row['股票代码'] != '301092':
                continue
            ipo_date = row['上市日期']
            if pd.isna(ipo_date):
                ipo_date = start_date
            elif ipo_date > end_date:
                continue
            elif ipo_date > start_date:
                start_date = ipo_date
            symbol = row['股票代码']
            symbol = f'{get_market_by_symbol(symbol)}{symbol}'
            print(f'{"-" * 20}开始补录数据: {symbol}，起始日期: {start_date}, 结束日期: {end_date}{"-" * 20}')
            self.akshare_syncer.sync_single('stock/price_sina.yml', start_date=start_date.strftime('%Y-%m-%d'),
                                        end_date=end_date.strftime('%Y-%m-%d'), spec_key_list=[symbol])


if __name__ == '__main__':
    import tushare as ts
    pro = ts.pro_api('107000f499ef85198b5fe0803de6c2be1c78dfef9fb82155c675bbd7')
    df = pro.daily(ts_code='000001.SZ', start_date='20180701', end_date='20180718')
    print(df.head())

