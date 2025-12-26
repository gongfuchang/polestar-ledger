import asyncio
import json
import re
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from pymongo import MongoClient, UpdateOne
from pymongo.errors import BulkWriteError

from sync.query import AkshareQuery
import ktalib as kta


class BasicShapeSync:
    def __init__(self):
        self.querier = AkshareQuery()
        self.client = MongoClient('localhost', 27017)
        self.db = self.client['akshare']
        self.collection = self.db['stock_shape']

    def close(self):
        """关闭数据库连接"""
        self.querier.close()

    async def process_symbol(self, symbol, symbol_df, configs, semaphore):
        """处理单个 symbol 的形态检测"""
        async with semaphore:
            symbol_pattern_dict = {}
            for conf in configs:
                fun_name = conf['key']
                intervals = conf['intervals']
                symbol_df = symbol_df[:intervals]
                open_prices = symbol_df['开盘'].values
                high_prices = symbol_df['最高'].values
                low_prices = symbol_df['最低'].values
                close_prices = symbol_df['收盘'].values
                result = getattr(kta, fun_name)(open_prices, high_prices, low_prices, close_prices)
                desc = conf['name']
                # hit_days = np.where(result != 0)[0]  # TODO 滑动查找

                if result != 0:
                    name = re.sub(r'[^\x00-\x7F]+', '', conf['name'])
                    chinese_name = re.sub(r'[\x00-\x7F]+', '', conf['name'])
                    if symbol not in symbol_pattern_dict:
                        symbol_pattern_dict[symbol] = []  # Initialize the key with an empty list
                    symbol_pattern_dict[symbol].append([fun_name, name, chinese_name, result])
            return symbol_pattern_dict

    def sync(self, stat_date_str: str = None):
        df = asyncio.run(self.detect_shapes(stat_date_str=stat_date_str))
        if df.empty:
            print("No patterns detected.")
            return
        # 保存
        if 'stock_shape' not in self.db.list_collection_names():
            # 创建唯一索引
            self.collection.create_index(['日期', '股票代码'], unique=True)
        operations = []
        for _, row in df.iterrows():
            update_filter = {
                '日期': row['日期'],
                '股票代码': row['股票代码'],
            }
            data_dict = {
                '日期': row['日期'],
                '股票代码': row['股票代码'],
                '形态': row['形态']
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
                self.collection.bulk_write(operations)
            except BulkWriteError as bwe:
                print(f'批量写入时出错: {bwe.details}')
                for error in bwe.details['writeErrors']:
                    print(f'错误索引: {error["index"]}, 错误信息: {error["errmsg"]}')

    def query(self, stat_date_str: str = None):
        pass

    async def detect_shapes(self, stat_date_str: str = None) -> pd.DataFrame:
        """异步检测形态"""
        stat_date = datetime.now() if stat_date_str is None else datetime.strptime(stat_date_str, '%Y%m%d')
        start_date = stat_date - timedelta(days=30)
        all_df = self.querier.fetch_sina_stock_data(start_date.strftime('%Y%m%d'), stat_date.strftime('%Y%m%d'))

        if all_df.empty:
            print("No data fetched.")
            return pd.DataFrame()

        with open('basic_ta_shape.json', 'r') as f:
            configs: list[dict] = json.load(f)['data']
            # configs = [conf for conf in configs if conf['key'] in ['CDLXSIDEGAP3METHODS']]
            # configs = [conf for conf in configs if conf['key'] in ['CDLHAMMER']]
            # 排除掉一些不需要的形态
            configs = [conf for conf in configs if conf['key'] not in ['CDLSPINNINGTOP', 'CDLDOJI']]

        symbols = all_df['股票代码'].unique()
        semaphore = asyncio.Semaphore(20)  # 限制同时运行的任务数量
        tasks = []

        for symbol in symbols:
            symbol_df = all_df[all_df['股票代码'] == symbol]
            tasks.append(self.process_symbol(symbol, symbol_df, configs, semaphore))

        results = await asyncio.gather(*tasks)

        # 合并结果
        final_result = {}
        for result in results:
            final_result.update(result)

        # 打印结果
        for symbol, patterns in final_result.items():
            patterns_str = ', '.join([str(pattern) for pattern in patterns])
            print(f"Symbol: {symbol}, Patterns: {patterns_str}")

        stats_data = []
        data = []
        for symbol, patterns in final_result.items():
            data.append({'日期': stat_date, '股票代码': symbol, '形态': patterns})
            # 统计形态
            for pattern in patterns:
                stats_data.append({'股票代码': symbol, '形态': pattern[2], '值': pattern[3]})
        # 按照形态进行统计
        stats_data_df = pd.DataFrame(stats_data)
        stats = stats_data_df.groupby('形态').size().reset_index(name='出现次数').sort_values(by='出现次数',
                                                                                              ascending=False)
        print(stats)

        df = pd.DataFrame(data)
        return df


def mock_pattern():
    df = pd.DataFrame({
        '开盘': [53, 12.0, 15.0],
        '最高': [53.38, 14.0, 18.0],
        '最低': [52.11, 11.0, 14.0],
        '收盘': [53.38, 13.0, 17.0],
        '振幅': [0.1, 0.2, 0.3],
        '涨跌幅': [0.01, 0.02, 0.03],
        '涨跌额': [0.1, 0.2, 0.3],
        '换手率': [0.1, 0.2, 0.3],
        '成交量': [1000, 2000, 3000],
        '成交额': [10000, 20000, 30000],
        '股票代码': ['000001', '000002', '000003']
    })
    # 按现有顺序逆序排列
    # df = df.iloc[::-1]
    df = df[:1]
    # 逆序排列
    # Ensure the columns are of type float64
    open_prices = df['开盘'].astype(float).values
    high_prices = df['最高'].astype(float).values
    low_prices = df['最低'].astype(float).values
    close_prices = df['收盘'].astype(float).values

    # Call the TA-Lib function
    result = kta.CDLHAMMER(open_prices, high_prices, low_prices, close_prices)
    print(result)
    return result


if __name__ == "__main__":
    syncer = BasicShapeSync()
    syncer.sync(stat_date_str='20250520')
    # mock_pattern()
    # # import akshare as ak
    # # # #
    # # # # # 注意：该接口返回的数据只有最近一个交易日的有开盘价，其他日期开盘价为 0
    # # now = datetime.now()
    # # stock_zh_a_hist_min_em_df = ak.stock_zh_a_hist_min_em(symbol="300229", start_date="2025-05-09 14:09:00", period="5", adjust="")
    # # print(stock_zh_a_hist_min_em_df)
    # #
    # # print(f'耗时: {datetime.now() - now}')
    # # stock_zh_a_spot_em_df = ak.stock_sh_a_spot_em()
    # # print(stock_zh_a_spot_em_df)
    # # while True:
    # #     now = datetime.now()
    # #     df = ak.stock_zh_a_spot_em_async()
    # #     print(f'[{datetime.now() - now}][{len(df)}]\n{df.iloc[0]}')
    # #     time.sleep(20)
    # import requests
    # import os
    # os.environ['NO_PROXY'] = 'baidu.com'
    # url = 'https://82.push2.eastmoney.com/api/qt/clist/get'
    # url = 'https://www.quick-mind.cn/'
    # params = {'pn': '1', 'pz': '100', 'po': '1', 'np': '1', 'ut': 'bd1d9ddb04089700cf9c27f6f7426281', 'fltt': '2', 'invt': '2',
    #  'fid': 'f12', 'fs': 'm:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048',
    #  'fields': 'f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f22,f11,f62,f128,f136,f115,f152'}
    #
    # # proxies = {
    # #     'https': 'https://127.0.0.1:4780'
    # # }
    # proxies = {}
    # result = requests.get(url, params=params, proxies=proxies, verify=False)
    # print(result)
