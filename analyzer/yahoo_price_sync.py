import akshare as ak
from datetime import datetime, date

import yfinance as yf
import pandas as pd
from pymongo import UpdateOne
from pymongo.errors import BulkWriteError
import concurrent.futures
import requests
from io import BytesIO
import os
import time
from sync.query import KaipanlaQuery, AkshareQuery
from utils.price import get_trade_date_list, cal_5m_interval, get_market_by_symbol

from tqdm import tqdm


class YahooPriceSyncer:
    def __init__(self):
        self.kpl_querier = KaipanlaQuery()

    def close(self):
        self.kpl_querier.close()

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
        day_count = len(get_trade_date_list(start_date))
        if 'stock_yahoo_price' not in self.kpl_querier.db.list_collection_names():
            # 创建唯一索引
            self.kpl_querier.db['stock_yahoo_price'].create_index(['date', 'symbol'], unique=True)
        if fill_lost:
            lost_symbols = []
            for symbol in symbols:
                query = {
                    'symbol': f'{get_market_by_symbol(symbol)}{symbol}',
                    'date': {'$gte': datetime.combine(start_date, datetime.min.time())}  # Convert to datetime
                }
                df = self.kpl_querier.query('stock_yahoo_price', query, projection={'_id': 1})
                # 如果没有数据，则需要补录
                if df.shape[0] < day_count:
                    # print(f'{"-" * 20}需要补录数据: {symbol}{"-" * 20}')
                    lost_symbols.append(symbol)

                # if df.shape[0] != len(total_trade_dates) - 2:
                #     print(f'{"-" * 20}需要补录数据: {symbol}，已有数据: {df.shape[0]}, 需要补录: {len(total_trade_dates)}{"-" * 20}')
                #     lost_symbols.append(symbol)

            # 计算 end_date：补漏的数据，和数据同步是反着的，要把最新的日期作为截止日期
            df_one = self.kpl_querier.query('stock_yahoo_price', limit=1, sort=[('date', -1)])
            if df_one.shape[0] > 0:
                start_date = df_one.iloc[0]['date'].date()

            print(f'总共需要补录数据: {len(lost_symbols)}')
            symbols = lost_symbols
        else:
            # 数据同步：从最新的日期开始，以免重复同步
            df_one = self.kpl_querier.query('stock_yahoo_price', limit=1, sort=[('date', -1)])
            if df_one.shape[0] > 0:
                start_date = df_one.iloc[0]['date'].date()

        # df = self._cal_ipo_dates(lost_symbols)
        # for index, row in tqdm(df.iterrows(), total=len(df)):
        # for symbol in tqdm(symbols, total=len(symbols)):
        #     symbol = f'{get_market_by_symbol(symbol)}{symbol}'
        #     print(f'{"-" * 20}开始补录数据: {symbol}，起始日期: {start_date}, 结束日期: {end_date}{"-" * 20}')
        yahoo_symbols = [f'{s}.{get_market_by_symbol(s).upper()}' for s in symbols]
        self.multithreaded_download_all(yahoo_symbols)

    # 4. 定义下载单个股票数据的函数
    def download_stock_data(self, symbol):
        """下载单个股票的K线数据，并保存为CSV文件"""
        # print(f'ticker: {ticker}')
        try:
            # 使用 period='max' 获取所有可用历史数据
            # “1d”、“5d”、“1mo”、“3mo”、“6mo”、“1y”、“2y”、“5y”、“10y”、“ytd”、“max”
            period = 'max'
            data = yf.download(symbol, period='max', interval='1d', progress=False, auto_adjust=True)
            if not data.empty:
                self.write_bulks(data, symbol)
                return f'成功下载 {symbol}'
            else:
                return f'无法获取 {symbol} 的数据'
        except Exception as e:
            return f'下载 {symbol} 时出错: {e}'

    # 5. 使用 ThreadPoolExecutor 实现多线程下载
    def multithreaded_download_all(self, all_symbols):
        tickers = all_symbols
        if not tickers:
            print("没有可用的股票代码列表，停止下载。")
            return

        output_dir = 'a_share_data'
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        print(f"开始使用多线程下载 {len(tickers)} 只股票的数据...")
        start_time = time.time()

        # 控制并发线程数
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            results = list(
                tqdm(executor.map(self.download_stock_data, tickers), total=len(tickers), desc='Downloading stocks'))

        for result in results:
            # 可以注释掉这行以减少日志输出
            # print(result)
            pass

        end_time = time.time()
        print(f"\n所有任务完成，总耗时: {end_time - start_time:.2f} 秒")
        print(f"所有数据已保存到 '{output_dir}' 文件夹中。")

    def write_bulks(self, data, ticker):
        df_flat = data.reset_index()
        operations = []
        for _, row in df_flat.iterrows():
            update_filter = {
                'symbol': row['代码'],
                'date': row['date'],
            }
            data_dict = {
                '日期': row['date'],
                '股票代码': row['代码'],
                '开盘': row['Open'],
                '最高': row['High'],
                '最低': row['Low'],
                '收盘': row['Close'],
                '成交量': row['Volume'],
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
                self.kpl_querier.db['stock_yahoo_price'].bulk_write(operations)
            except BulkWriteError as bwe:
                print(f'批量写入时出错: {bwe.details}')
                for error in bwe.details['writeErrors']:
                    print(f'错误索引: {error["index"]}, 错误信息: {error["errmsg"]}')


if __name__ == '__main__':
    syncer = YahooPriceSyncer()
    # syncer.sync(start_date=datetime.now().strftime('%Y-%m-%d'), fill_lost=True)
    syncer.sync('2025-12-05', fill_lost=False)
    syncer.close()
