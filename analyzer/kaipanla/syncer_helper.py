import asyncio
import os
from datetime import datetime, date

import pandas as pd

from analyzer.kaipanla.concept_dict_syncer import ConceptSync
from analyzer.kaipanla.concept_plate_hist_syncer import ConceptPlateHisSync
from analyzer.kaipanla.concept_hist_syncer import ConceptHisSync
from analyzer.kaipanla.longhu_hist_syncer import LonghuHisSync
from analyzer.kaipanla.plate_stock_dict_syncer import PlateStockSync
from sync.akshare_sync import AkshareSync
from sync.query import KaipanlaQuery
from utils.price import get_trade_date_list, cal_5m_interval

import tqdm as tqdm


def _get_trade_dates(start_date: str = None) -> list[date]:
    # 从本地文件中读取 trade date list，如果读取不到，就从网络获取
    datas: list[date] = []
    tmp_date_list_file = f"trade_date_list_{start_date}.pkl"
    if os.path.exists(tmp_date_list_file):
        dates = pd.read_pickle(tmp_date_list_file)
        print(f'从本地文件中读取交易日列表，共{len(dates)}个交易日')
    else:
        dates = get_trade_date_list(start_date)
        # 保存 dates 到 pkl 文件中
        pd.to_pickle(dates, tmp_date_list_file)
    return dates


def check_dictionary(table_name, base_line=0, start_date: datetime | str = None) -> list:
    if start_date is None:
        start_date = datetime.now().strftime('%Y%m%d')

    dates = _get_trade_dates(start_date)
    gap_interval_paris = []
    kpl_querier = KaipanlaQuery()

    for dt in tqdm.tqdm(dates, desc=f'检查缺失的日期和时间段 [{table_name}]'):
        query = {
            'cal_date': datetime.combine(dt, datetime.min.time()).replace(hour=15, minute=0, second=0, microsecond=0)
        }
        proj = {'_id': 1}
        allday_df = kpl_querier.query(table_name, query, projection=proj)
        if allday_df.shape[0] == 0:
            gap_interval_paris.append((query, dt))

    kpl_querier.close()

    return gap_interval_paris


def check_hist(table_name, base_line=0, start_date: datetime | str = None) -> list:
    if start_date is None:
        start_date = datetime.now().strftime('%Y%m%d')

    dates = _get_trade_dates(start_date)
    intervals: list[(str, str)] = cal_5m_interval()
    gap_interval_paris = []
    kpl_querier = KaipanlaQuery()

    for dt in tqdm.tqdm(dates, desc=f'检查缺失的日期和时间段 [{table_name}]'):
        # print(f'{"-" * 20}查询日期: {dt}')
        # 如果区间没有任何数据，就补录一整天的
        query = {
            'cal_date': {
                '$gt': datetime.combine(dt, datetime.min.time()),
                '$lt': datetime.combine(dt, datetime.max.time())
            }
        }
        proj = {'start_time': 1, 'end_time': 1}
        now = datetime.now()
        allday_df = kpl_querier.query(table_name, query, projection=proj)
        elapsed = datetime.now() - now
        if elapsed.total_seconds() > 10:
            kpl_querier.close()
            kpl_querier = KaipanlaQuery()
            print("重启 kpl_querier")
        print(f"查询消耗时间: {datetime.now() - now}")
        # kpl_querier.close()
        if allday_df.shape[0] == 0:
            gap_interval_paris.append((query, dt, None, None))
            print(f'整天没有数据: {dt}')
            continue

        # 当天有数据，但是不全，则一段一段补全
        for start_time, end_time in intervals:
            # 从 df 中查找数据
            df = allday_df[
                (allday_df['start_time'] == start_time) & (allday_df['end_time'] == end_time)]
            # print(f"查询日期: {dt.strftime('%Y%m%d')}, 查询结果: {df.shape[0]}")
            if df.shape[0] < base_line:
                gap_interval_paris.append((query, dt, start_time, end_time))

    kpl_querier.close()

    return gap_interval_paris


def sync_hist(gap_interval_paris):
    for query, dt, start_time, end_time in gap_interval_paris:
        print(f'{"-" * 20}开始补录数据: {dt} {start_time} - {end_time}{"-" * 20}')
        asyncio.run(
            self.longhu_his.sync_interval_data(dt.strftime('%Y%m%d'), start_time, end_time,
                                                      concurrency=5))
        df = self.kpl_querier.query('longhu_history', query, projection={'_id': 1})
        if df.shape[0] > 0:
            print(
                f'{"-" * 20}补录数据完成: {dt} {start_time} - {end_time}{"-" * 20}: {df.shape[0]}条数据{"-" * 20}')


if __name__ == '__main__':
    # check_dictionary(table_name='concept', base_line=200, start_date='20250402')
    # check_dictionary(table_name='concept_plate', base_line=450, start_date='20250402')
    check_dictionary(table_name='plate_stock', base_line=60000, start_date='20250402')

    # check_hist(table_name='longhu_history', base_line=5000, start_date='20250402')
    # check_hist(table_name='concept_history', base_line=200, start_date='20250402')
    # check_hist(table_name='concept_plate_history', base_line=450, start_date='20250402')
