from abc import ABC, abstractmethod

from db.fetcher import upsert_trade_date, update_date_batch_completed
from utils.price import get_trade_date_list

import traceback


class StatDataFetcher(ABC):
    def __init__(self, conn):
        self.conn = conn

    @abstractmethod
    def get_daily_data(self, date_str):
        pass

    @abstractmethod
    def insert_batch_data(self, rows_df):
        pass

    @abstractmethod
    def get_trade_status_index(self):
        pass

    def fetch_all(self, trade_date):
        date_str = trade_date.strftime('%Y%m%d')
        df = self.get_daily_data(date_str)
        if '日期' not in df.columns:
            df['日期'] = date_str
        # 插入批量数据
        if len(df) > 0:
            upsert_trade_date(self.conn, df, self.get_trade_status_index())
            self.insert_batch_data(df)
            update_date_batch_completed(self.conn, trade_date, self.get_trade_status_index())

        return df

    def fetch_data(self, start_date):
        cal_list = get_trade_date_list(start_date)

        data = {}
        for index, date in enumerate(cal_list):
            print(f'{"-" * 20}[日期]{date}, {index + 1}/{len(cal_list)}{"-" * 20}')
            try:
                df = self.fetch_all(date)
                print(f'\n{"-" * 10}[数据]{date} 获取完成{"-" * 10}')
                data[date] = df
            except Exception as e:
                print(f'{"-" * 10}[数据]{date} 获取失败{"-" * 10}')
                traceback.print_exc()
                continue

        print(f'[数据]{data}')
