from abc import ABC

import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from pymongo import MongoClient, ASCENDING
import pytz
import yaml
import glob
import os

from utils.price import get_market_by_symbol


class MongoDbQuery(ABC):
    def __init__(self, db_name: str):
        self.client = MongoClient('localhost', 27017)
        self.db_name = db_name

    @property
    def db(self):
        return self.client[self.db_name]

    def query(
            self,
            collection: str,
            query: dict = None,
            projection: dict = None,
            limit: int = None,
            drop_id: bool = True,
            sort: list = None,
    ) -> pd.DataFrame:
        """通用查询接口"""
        col = self.db[collection]
        cursor = col.find(filter=query, projection=projection, sort=sort)
        if limit:
            cursor = cursor.limit(limit)
        all_data = list(cursor)
        if drop_id:
            for record in all_data:
                if '_id' in record:
                    del record['_id']
        return pd.DataFrame(all_data)

    def get_collections(self) -> list:
        """获取所有可用数据集"""
        return self.db.list_collection_names()

    def close(self):
        self.client.close()


class AkshareQuery(MongoDbQuery):
    def __init__(self):
        super().__init__('akshare')

    def fetch_stock_data(self, start: str, end: str, symbol: str=None) -> pd.DataFrame:
        """获取股票历史数据"""
        try:
            df = self.query("stock_price", self._get_query('日期', start, end, symbol))
            if df.empty:
                return df
            # 按照日期降序排列
            # df = df.sort_values(by='日期', ascending=False)
            # 其实涨跌幅、涨跌额、振幅 都是冗余字段，计算时也用不到
            return df[
                ['日期', '开盘', '最高', '最低', '收盘', '振幅', '涨跌幅', '涨跌额', '换手率', '成交量', '成交额',
                 '股票代码']]
        except Exception as e:
            print(f"Error fetching data: {e}")
            return pd.DataFrame()

    def fetch_sina_stock_data(self, start: str, end: str = None, symbol: str = None) -> pd.DataFrame:
        """获取股票历史数据"""
        try:
            if symbol:
                if isinstance(symbol, list):
                    symbol = [f'{get_market_by_symbol(s)}{s}' for s in symbol]
                else:
                    symbol = f'{get_market_by_symbol(symbol)}{symbol}'
            df = self.query("stock_price_sina", self._get_query('date', start, end, symbol))
            if df.empty:
                return df
            # 按照日期降序排列
            # df = df.sort_values(by='date', ascending=False)
            # 股票代码前缀有两个字符，例如 'sh' 或 'sz'，去掉
            df['股票代码'] = df['股票代码'].str[2:]
            # 这里 日期 和 date 是 冗余字段
            return df[
                ['日期', '开盘', '最高', '最低', '收盘', '换手率', '成交量', '成交额', '股票代码']]
        except Exception as e:
            print(f"Error fetching data: {e}")
            return pd.DataFrame()

    def _get_query(self, date_key_name, start, end, symbol):
        """构建查询条件"""
        if not start:
            start = '19700101'
        query = {
            date_key_name: {
                "$gte": datetime.strptime(start, '%Y%m%d')
            }
        }
        if end:
            query[date_key_name]["$lte"] = datetime.strptime(end, '%Y%m%d')
        if symbol:
            # 如果 symbol 是列表，则使用 $in 查询
            if isinstance(symbol, list):
                query["symbol"] = {"$in": symbol}
            else:
                query["symbol"] = symbol
        return query


class KaipanlaQuery(MongoDbQuery):
    def __init__(self):
        super().__init__('kaipanla')

if __name__ == "__main__":
    stock_lhb_detail_daily_sina_df = ak.stock_lhb_detail_daily_sina(date="20220105")
    print(stock_lhb_detail_daily_sina_df)