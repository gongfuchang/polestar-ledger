import time
import unittest
from datetime import datetime

import akshare as ak
from pymongo import MongoClient, UpdateOne


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.client = MongoClient('localhost', 27017)
        self.db = self.client['akshare']

    def tearDown(self):
        self.client.close()

    def test_sync_famous_stock(self):
        collection = self.db['us_famous_stock']

        # 创建唯一索引（如果不存在）
        if 'us_famous_stock' not in self.db.list_collection_names():
            collection.create_index([("type", 1), ("代码", 1)], unique=True)

        types = ['科技类', '金融类', '医药食品类', '媒体类', '汽车能源类', '制造零售类']

        for type in types:  # 只处理第一个类型
            df = ak.stock_us_famous_spot_em(symbol=type)
            valid_rows = df[df['代码'].notnull()]

            if valid_rows.empty:
                print(f"类型 {type} 没有有效数据")
                continue

            print(valid_rows.iloc[0])

            # 使用 UpdateOne 配合 upsert=True 来覆盖现有数据
            operations = []
            for _, row in valid_rows.iterrows():
                operations.append(UpdateOne(
                    {
                        "type": type,
                        "代码": row['代码']
                    },
                    {
                        "$set": {
                            "type": type,
                            "名称": row['名称'],
                            "代码": row['代码'],
                            "updated_at": datetime.now()
                        }
                    },
                    upsert=True  # 如果存在就更新，不存在就插入
                ))

            if operations:
                result = collection.bulk_write(operations)
                print(f"更新了 {result.modified_count} 条记录，插入了 {result.upserted_count} 条新记录")

    def test_sync_daily(self):
        # 从数据库中获取所有股票代码
        famous_stock_col = self.db['us_famous_stock']
        stock_codes = famous_stock_col.distinct("代码")
        if not stock_codes:
            print("数据库中没有股票代码")
            return

        end_date = datetime.now().strftime('%Y%m%d')
        collection = self.db['us_famous_stock_price']
        if 'us_famous_stock_price' not in self.db.list_collection_names():
            collection.create_index([("代码", 1), ("日期", 1)], unique=True)
        for stock_code in stock_codes:
            # 先获取数据库中最新日期，如果已经是今天，就不更新
            latest_date = collection.find_one({"代码": stock_code}, sort=[("日期", -1)])
            # if latest_date and latest_date['日期'] == end_date:
            if latest_date and latest_date['日期'] == '2025-11-11':
                print(f"股票 {stock_code} 已经是最新数据，无需更新")
                continue

            df = ak.stock_us_hist(symbol=stock_code, period="daily", start_date="20250101",
                                                end_date=end_date, adjust="qfq")
            print(df.iloc[-1])
            operations = []
            for _, row in df.iterrows():
                operations.append(UpdateOne(
                    {
                        "代码": stock_code,
                        "日期": row['日期']
                    },
                    {
                        "$set": {
                            "代码": stock_code,
                            "日期": row['日期'],
                            "开盘": row['开盘'],
                            "收盘": row['收盘'],
                            "最高": row['最高'],
                            "最低": row['最低'],
                            "成交量": row['成交量'],
                            "成交额": row['成交额'],
                            "振幅": row['振幅'],
                            "涨跌幅": row['涨跌幅'],
                            "涨跌额": row['涨跌额'],
                            "换手率": row['换手率']
                        }
                    },
                    upsert=True  # 如果存在就更新，不存在就插入
                ))
            if operations:
                result = collection.bulk_write(operations)
                print(f"更新了 {result.modified_count} 条记录，插入了 {result.upserted_count} 条新记录")

            time.sleep(5)

