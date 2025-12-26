import akshare as ak
from datetime import datetime, date

import pandas as pd
from pymongo import UpdateOne
from pymongo.errors import BulkWriteError

from sync.akshare_sync import AkshareSync
from sync.query import KaipanlaQuery, AkshareQuery
from utils.price import get_trade_date_list, cal_5m_interval, get_market_by_symbol

from tqdm import tqdm


class PriceSyncer:
    def __init__(self):
        self.akshare_syncer = AkshareSync('../config')

        self.kpl_querier = KaipanlaQuery()
        self.ak_querier = AkshareQuery()

    def close(self):
        self.akshare_syncer.close()
        self.kpl_querier.close()
        self.ak_querier.close()

    def sync(self, start_date: str = None, fill_lost: bool = False):
        """
        Sync the post data to the database.
        """
        if start_date is None:
            start_date = datetime.now()

        self._sync_hist(start_date, True, fill_lost)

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

    def _sync_hist(self, start_date: str = None, re_sync=False, fill_lost: bool = False):
        if start_date is None:
            start_date = datetime.now().date()
        else:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        # total_trade_dates: list[date] = get_trade_date_list(start_date)
        symbols = self._cal_symbols()
        end_date = datetime.now().date()
        if fill_lost:
            lost_symbols = []
            for symbol in symbols:
                query = {
                    'symbol': f'{get_market_by_symbol(symbol)}{symbol}',
                    'date': {'$gte': datetime.combine(start_date, datetime.min.time())}  # Convert to datetime
                }
                df = self.ak_querier.query('stock_price_sina', query, projection={'_id': 1})
                # 如果没有数据，则需要补录
                if df.shape[0] < 1:
                    # print(f'{"-" * 20}需要补录数据: {symbol}{"-" * 20}')
                    lost_symbols.append(symbol)

                # if df.shape[0] != len(total_trade_dates) - 2:
                #     print(f'{"-" * 20}需要补录数据: {symbol}，已有数据: {df.shape[0]}, 需要补录: {len(total_trade_dates)}{"-" * 20}')
                #     lost_symbols.append(symbol)

            # 计算 end_date：补漏的数据，和数据同步是反着的，要把最新的日期作为截止日期
            df_one = self.ak_querier.query('stock_price_sina', limit=1, sort=[('date', -1)])
            if df_one.shape[0] > 0:
                start_date = df_one.iloc[0]['date'].date()

            # 如果只是取当天一天的数据，则不通过接口
            if start_date == end_date and end_date == datetime.now().date():
                self.fillup_today_data()
                return

            print(f'总共需要补录数据: {len(lost_symbols)}')
            symbols = lost_symbols
        else:
            # 数据同步：从最新的日期开始，以免重复同步
            df_one = self.ak_querier.query('stock_price_sina', limit=1, sort=[('date', -1)])
            if df_one.shape[0] > 0:
                start_date = df_one.iloc[0]['date'].date()

        # df = self._cal_ipo_dates(lost_symbols)
        # for index, row in tqdm(df.iterrows(), total=len(df)):
        for symbol in tqdm(symbols, total=len(symbols)):
            # if row['股票代码'] != '301092':
            #     continue
            # ipo_date = row['上市日期']
            # if pd.isna(ipo_date):
            #     ipo_date = start_date
            # elif ipo_date > end_date:
            #     continue
            # elif ipo_date > start_date:
            #     start_date = ipo_date
            symbol = f'{get_market_by_symbol(symbol)}{symbol}'
            print(f'{"-" * 20}开始补录数据: {symbol}，起始日期: {start_date}, 结束日期: {end_date}{"-" * 20}')
            self.akshare_syncer.sync_single('stock/price_sina.yml', start_date=start_date.strftime('%Y-%m-%d'),
                                            end_date=end_date.strftime('%Y-%m-%d'), spec_key_list=[symbol])

    def fillup_today_data(self):
        curr_df = ak.stock_zh_a_spot()
        today = datetime.now().date()
        curr_df['date'] = today
        # 先写文件
        curr_df.to_csv('./today_sina_price.csv', index=False, encoding='utf-8')
        # 写入数据库
        operations = []
        missed_fields_df = self._cal_daily_missed_fields(today)
        for _, row in curr_df.iterrows():
            update_filter = {
                'symbol': row['代码'],
                'date': row['date'],
            }
            data_dict = {
                '日期': row['date'],
                '股票代码': row['代码'],
                '开盘': row['今开'],
                '最高': row['最高'],
                '最低': row['最低'],
                '收盘': row['最新价'],
                # '换手率': row['换手率'],
                # '成交量': row['成交量'],
                # '成交额': row['成交额'],
            }
            operations.append(
                UpdateOne(
                    update_filter,
                    {"$set": data_dict},
                    upsert=True
                )
            )
        if operations:
            try:
                self.ak_querier.db['stock_price_sina'].bulk_write(operations)
            except BulkWriteError as bwe:
                print(f'批量写入时出错: {bwe.details}')
                for error in bwe.details['writeErrors']:
                    print(f'错误索引: {error["index"]}, 错误信息: {error["errmsg"]}')

    def _cal_daily_missed_fields(self, today):
        # 从当日的 longhu_history 数据表中获取所有股票代码对应的数据
        query_date = datetime.combine(today, datetime.min.time())
        start_date = query_date.replace(hour=9, minute=30, second=0, microsecond=0)
        end_date = query_date.replace(hour=15, minute=0, second=0, microsecond=0)
        query = {
            'cal_date': {'$gte': start_date, '$lte': end_date}
        }
        df = self.kpl_querier.query('longhu_history', query, projection={'代码': 1, '区间涨幅': 1, '流通值': 1, '区间成交': 1})


if __name__ == '__main__':
    syncer = PriceSyncer()
    syncer.sync(start_date=datetime.now().strftime('%Y-%m-%d'), fill_lost=True)
    # syncer.sync(start_date="2025-12-03", fill_lost=True)
    # syncer.fillup_today_data()
    # syncer.sync()
    syncer.close()
