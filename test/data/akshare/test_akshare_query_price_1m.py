import unittest

import yaml
from pymongo import UpdateOne

from sync.query import AkshareQuery
from utils.price import *
from pytz import timezone

# tz_shanghai = timezone('Asia/Shanghai')
tz_shanghai = timezone('UTC')


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.querier = AkshareQuery()

    def test_validate_query_1m(self):
        symbols = get_symbols2()

        config_file_path = '../../../config/stock/price_1m.yml'
        with open(config_file_path, encoding='utf-8') as f:
            config = yaml.safe_load(f)
        start_date = str(config['start_date'])
        trade_dates = get_trade_date_list(start_date)  # Adjust the start date as needed

        missing_data = []

        try:

            for trade_date in trade_dates:
                try:
                    df = self.query_1m([], trade_date)
                    # 按照 symbol 进行分组
                    grouped = df.groupby('symbol')
                    for symbol, data in grouped:
                        if data.empty or len(data) != 241:  # Assuming 240 minutes in a trading day
                            missing_minutes = 241 - len(data)
                            missing_periods = []
                            expected_times = pd.date_range(start=f'{trade_date} 09:30:00', end=f'{trade_date} 15:00:00',
                                                           freq='1min')
                            # 定义需要排除的时间段
                            start_drop = pd.Timestamp(f'{trade_date} 11:30:00')
                            end_drop = pd.Timestamp(f'{trade_date} 13:00:00')

                            # 创建掩码，保留早于11:30或晚于等于13:00的时间点
                            mask = (expected_times < start_drop) | (expected_times > end_drop)
                            expected_times = expected_times[mask]

                            actual_times = pd.to_datetime(data['时间'])
                            missing_times = expected_times.difference(actual_times)
                            for time in missing_times:
                                missing_periods.append(time.strftime('%H:%M'))
                            missing_data.append((trade_date, symbol, missing_minutes, missing_periods))
                except Exception as e:
                    missing_data.append((trade_date, None, 'Error', str(e)))

            ms_data_df = pd.DataFrame(missing_data,
                                      columns=['trade_date', 'symbol', 'missing_minutes', 'missing_periods'])
            if not ms_data_df.empty:
                print("Missing data for the following symbol, trade date, and time periods:")
                print(ms_data_df)
            else:
                print("All data is complete.")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.querier.close()

    def query_1m(self, symbols, start_date):
        start_date_str = start_date.strftime('%Y-%m-%d')
        # 将本地时间转换为上海时区的时区感知对象
        start_utc = datetime.strptime(f'{start_date_str} 09:30:00', '%Y-%m-%d %H:%M:%S')
        end_utc = datetime.strptime(f'{start_date_str} 15:00:00', '%Y-%m-%d %H:%M:%S')

        query = {
            "时间": {
                "$gte": start_utc,
                "$lte": end_utc
            }
        }
        if symbols and len(symbols) > 0:
            query["symbol"] = symbols[0] if len(symbols) == 1 else {"$in": symbols}

        print(f"Querying trade date: {start_date}, query: {query}")
        df = self.querier.query("stock_price_1m", query)
        print(f"Query result: {len(df)} records.")
        return df

    def test_update_time_field(self):
        try:
            while True:
                collection_name = "stock_price_1m"
                query = {
                    "时间": {
                        "$type": "string"
                    }
                }

                df = self.query_and_update_time_field(collection_name, query)
                if df.empty:
                    print("No records to update.")
                    break
        finally:
            self.querier.close()

    def query_and_update_time_field(self, collection_name, query):
        # 查询数据
        df = self.querier.query(collection_name, query, limit=100000, drop_id=False)
        print(f"Query result: {len(df)} records. From records: {df.head(1)}")

        # 检查并转换时间字段
        if not df.empty:
            print("Converting 时间 field from string to datetime...")
            df['时间'] = pd.to_datetime(df['时间'], format='%Y-%m-%d %H:%M:%S')

            # 准备批量更新操作
            bulk_operations = []
            for _, row in df.iterrows():
                update_query = {"_id": row["_id"]}
                update_data = {"$set": {"时间": row["时间"]}}
                bulk_operations.append(UpdateOne(update_query, update_data))

            # 执行批量更新
            if bulk_operations:
                result = self.querier.db[collection_name].bulk_write(bulk_operations)
                print(f"Bulk write result: {result.bulk_api_result}")

            print("时间字段已更新为 datetime 类型。")
        else:
            print("时间字段无需更新或数据为空。")

        return df
