from abc import ABC, abstractmethod

import pandas as pd

from db.fetcher import upsert_trade_date, update_date_batch_completed, is_date_batch_completed
from utils.price import get_prices, get_trade_date_list, get_prices_sina
import asyncio
from tqdm.asyncio import tqdm
import traceback


class Fetcher(ABC):
    def __init__(self, conn):
        self.conn = conn

    @abstractmethod
    def get_daily_data(self, symbol, date_str):
        pass

    @abstractmethod
    def insert_batch_data(self, rows_df):
        pass

    @abstractmethod
    def get_trade_status_index(self):
        pass

    async def get_daily(self, symbol, trade_date):
        for _ in range(3):
            try:
                loop = asyncio.get_event_loop()
                df = await loop.run_in_executor(None, self.get_daily_data, symbol, trade_date.strftime('%Y%m%d'))

            except Exception as e:
                print(f'获取数据失败准备重试，日期：{trade_date}， 股票代码：{symbol}， 错误：{e}')
                await asyncio.sleep(1)
            else:
                return df

    async def get_daily_with_semaphore(self, semaphore, symbol, trade_date):
        async with semaphore:
            return await self.get_daily(symbol, trade_date)

    async def fetch_batch(self, symbols, trade_date, max_concurrent_requests=50):
        semaphore = asyncio.Semaphore(max_concurrent_requests)
        tasks = [self.get_daily_with_semaphore(semaphore, symbol, trade_date) for symbol in symbols]
        results = await tqdm.gather(*tasks)
        # tasks = [self.get_daily(symbol, trade_date) for symbol in symbols]
        # results = await asyncio.gather(*tasks)
        return pd.concat(results, ignore_index=True)

    async def fetch_all(self, symbols, trade_date):
        batch_size = 1000
        for i in tqdm(range(0, len(symbols), batch_size), desc="Fetching batches"):
            batch_start = i * batch_size
            try:
                batch = symbols[i:i + batch_size]
                df = await self.fetch_batch(batch, trade_date)
                # 插入批量数据
                # 当批量的起始位置重起计算时，先提交 trades 表的插入
                if batch_start == 0:
                    upsert_trade_date(self.conn, df, self.get_trade_status_index())
                self.insert_batch_data(df)
            except Exception as e:
                print(f'获取批量数据失败，日期：{trade_date}， 位置：{i}->{batch_start}')
                traceback.print_exc()
                continue

        update_date_batch_completed(self.conn, trade_date, self.get_trade_status_index())

    async def fetch_data(self, start_date):
        cal_list = get_trade_date_list(start_date)

        prices = get_prices()
        # 过滤掉代码是 68 或 9 开头的
        prices = prices[~prices['代码'].str.startswith(('68', '9'))]
        print(f'\ntotal symbols: {len(prices)}')
        if len(prices) < 4000:
            # 从新浪获取
            prices = get_prices_sina()
        symbols = prices['代码'].values

        data = {}

        for index, date in enumerate(cal_list):
            print(f'{"-" * 20}[日期]{date}, {index + 1}/{len(cal_list)}{"-" * 20}')
            # 从数据库中获取数据，如果数据库中已经有了，就不再获取
            completed = is_date_batch_completed(self.conn, date, self.get_trade_status_index())
            if completed:
                print(f'\n{"-" * 10}[数据]{date} 已经获取完成，跳过{"-" * 10}')
                continue
            try:
                df = await self.fetch_all(symbols, date)
                print(f'\n{"-" * 10}[数据]{date} 获取完成{"-" * 10}')
            except Exception as e:
                print(f'{"-" * 10}[数据]{date} 获取失败{"-" * 10}')
                print(e)
                continue

        print(f'[数据]{data}')
