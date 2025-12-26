import asyncio
import os
from datetime import datetime, date

import pandas as pd

from analyzer.kaipanla.concept_dict_syncer import ConceptSync
from analyzer.kaipanla.concept_plate_dict_syncer import ConceptPlateSync
from analyzer.kaipanla.concept_plate_hist_syncer import ConceptPlateHisSync
from analyzer.kaipanla.concept_hist_syncer import ConceptHisSync
from analyzer.kaipanla.longhu_hist_syncer import LonghuHisSync
from analyzer.kaipanla.plate_stock_dict_syncer import PlateStockSync
from analyzer.sina_price_sync import PriceSyncer
from sync.akshare_sync import AkshareSync
from sync.query import KaipanlaQuery
from utils.price import get_trade_date_list, cal_5m_interval

import tqdm as tqdm


class PostSyncer:
    def __init__(self):
        # 昨日强势股
        self.akshare_syncer = AkshareSync('../config')

        self.kpl_querier = KaipanlaQuery()

        # 概念板块
        # 【关系】:
        # 概念 >> concept 1:n plate => concept & concept_plate, 250+/d & 450+/d
        # 板块 >> plate 1:n stock => concept_plate/plate_stock，450+/d & 6w+/d
        # 【历史数据】:
        # 概念历史（5m） >> concept_history，concept * 48 = 1.2w+/d
        # 板块历史（5m） >> concept_plate_history，concept_plate * 48 = 2.2w+/d
        # 个股历史（实时龙虎榜，5m） >> longhu_history，5000+ * 48 = 25w+/d
        self.concept_syncer = ConceptSync()  # 概念
        self.concept_plat_syncer = ConceptPlateSync()  # 概念下的子版块
        self.plate_stock_syncer = PlateStockSync()  # 板块下的个股

        self.concept_his_syncer = ConceptHisSync()  # 概念历史数据
        self.concept_plate_his_syncer = ConceptPlateHisSync()  # 子版块历史数据
        self.longhu_his_syncer = LonghuHisSync()  # 实时龙虎榜

        self.sina_price_syncer = PriceSyncer()  # 新浪历史数据 daily

    def close(self):
        self.akshare_syncer.close()
        self.kpl_querier.close()
        self.concept_syncer.close()
        self.concept_plat_syncer.close()
        self.plate_stock_syncer.close()

        self.longhu_his_syncer.close()
        self.concept_his_syncer.close()
        self.concept_plate_his_syncer.close()

        self.sina_price_syncer.close()

    def sync(self, start_date: str = None, forced_date: bool = False):
        """
        Sync the post data to the database.
        """
        if start_date is None:
            start_date = datetime.now()

        try:
            self.akshare_syncer.sync_single('index/index_daily.yml')
        except Exception as e:
            print(f'同步每日指数数据失败: {e}')

        # if True: return

        try:
            self.akshare_syncer.sync_single('index/sse_daily.yml')
        except Exception as e:
            print(f'同步上证指数数据失败: {e}')

        try:
            self.akshare_syncer.sync_single('index/szse_daily.yml')
        except Exception as e:
            print(f'同步深证指数数据失败: {e}')

        # if True: return

        # try:
        #     start_date = datetime.strptime(start_date, '%Y%m%d')
        #     self.sina_price_syncer.sync(start_date.strftime('%Y-%m-%d'), fill_lost=True)
        # except Exception as e:
        #     print(f'同步新浪历史数据失败: {e}')
        #
        # if True:
        #     return

        try:
            # 同步昨日龙虎榜
            self.akshare_syncer.sync_single('longhu/lhb_detail_daily.yml')
        except Exception as e:
            print(f'同步昨日龙虎榜失败: {e}')

        # if True:
        #     return

        try:
            # 同步强势股
            self.akshare_syncer.sync_single('longhu/strong_pre.yml')
        except Exception as e:
            print(f'同步强势股失败: {e}')

        try:
            print('开始同步概念板块数据')
            self.concept_syncer.sync(start_date, forced_date=forced_date)
        except Exception as e:
            print(f'同步概念板块数据失败: {e}')

        try:
            print('开始同步概念板块历史分时(5m)数据')
            self.concept_his_syncer.sync(start_date, forced_date=forced_date)
        except Exception as e:
            print(f'同步概念板块历史分时(5m)数据失败: {e}')

        try:
            print('开始同步概念板块下的子版块数据')
            self.concept_plat_syncer.sync(start_date, forced_date=forced_date)
        except Exception as e:
            print(f'同步子板块数据失败: {e}')

        try:
            print('开始同步概念板块下的子版块历史分时(5m)数据')
            self.concept_plate_his_syncer.sync(start_date, forced_date=forced_date)
        except Exception as e:
            print(f'同步子板块历史分时(5m)数据失败: {e}')

        try:
            print(f'同步实时龙虎榜数据')
            self.longhu_his_syncer.sync(start_date, True, 5, forced_date=forced_date)
        except Exception as e:
            print(f'同步实时龙虎榜数据失败: {e}')

        try:
            print('开始同步概念板块下的个股数据')
            self.plate_stock_syncer.sync(start_date, True, forced_date=forced_date)
        except Exception as e:
            print(f'同步概念板块包含股票数据失败: {e}')


if __name__ == '__main__':
    syncer = PostSyncer()
    # syncer.sync('20220912')
    # syncer.sync('20251224', forced_date=False)
    syncer.sync('20251225', forced_date=True)
    syncer.close()
