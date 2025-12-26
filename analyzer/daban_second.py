import akshare as ak
import schedule
import time
import logging
from datetime import datetime, time, timedelta
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

from sync.query import AkshareQuery
from utils.price import get_pre_trade_calendar

# 配置日志记录
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('daban_monitor.log'),
        logging.StreamHandler()
    ]
)


class EnhancedBanStrategy:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.last_scan_time = datetime.now()
        self.pre_day = datetime.today() - timedelta(days=1)
        self.watch_list = pd.DataFrame()
        self.ban_pool = {
            'first_ban': [],
            'second_ban': []
        }

        # 初始化数据缓存
        self._init_data_cache()

        self.querier = AkshareQuery()

    def _init_data_cache(self):
        """初始化历史数据缓存"""
        self.board_strength_cache = {}
        self.turnover_threshold_cache = {}
        self.hist_ban_data = ak.stock_zh_a_hist(symbol="", period="daily")  # 全量历史数据

    def run_schedule(self):
        """启动定时任务"""
        schedule.every(30).seconds.do(self._scan_task)  # 每30秒扫描
        schedule.every(10).minutes.do(self._refresh_cache)  # 每10分钟刷新缓存
        schedule.every().day.at("09:25").do(self._pre_market_prepare)  # 早盘准备

        while True:
            schedule.run_pending()
            time.sleep(1)

    def _scan_task(self):
        """核心扫描任务"""
        if not self._is_trading_time():
            return

        self.executor.submit(self._monitor_approaching_first_ban)
        self.executor.submit(self._monitor_approaching_second_ban)
        self._check_trigger_conditions()

    def _pre_market_prepare(self):
        """早盘准备任务"""
        logging.info("执行早盘准备...")
        self._refresh_cache()
        self._prepare_prev_bans()

    def _monitor_approaching_first_ban(self):
        """首板监控（带实时预警）"""
        try:
            df = ak.stock_zh_a_spot_em()
            new_candidates = self._filter_approaching_candidates(df)
            # 排除已监控标的
            new_candidates = new_candidates[~new_candidates['代码'].isin(self.watch_list['代码'])]

            if not new_candidates.empty:
                new_candidates = self._analyze_candidates(new_candidates)
            self.watch_list = pd.concat([self.watch_list, new_candidates])
            logging.info(f"新增首板候选：{new_candidates[['代码', '名称']]}")

        except Exception as e:
            logging.error(f"首板监控异常：{str(e)}")

    def _filter_approaching_candidates(self, df: pd.DataFrame) -> pd.DataFrame:
        # 动态条件筛选 TODO 参数化
        cond = ((df['涨跌幅'].between(5, 7.5)) &
                (df['量比'] > 1.5) &
                (df['5分钟涨速'] > 3) &
                (df['代码'].apply(self._within_strong_board)) | df['代码'].apply(self._is_strong_stock_pre()))

        candidates = df[cond]
        return candidates

    def _analyze_candidates(self, candidates) -> pd.DataFrame:
        # 形态分析（平台突破）
        candidates['is_breakout'] = candidates.apply(
            lambda x: self._check_breakout(x['代码']), axis=1)

        # 资金流验证
        candidates['money_flow'] = candidates['代码'].apply(
            lambda x: self._get_money_flow(x))

        # 排除ST股
        candidates = candidates[~candidates['名称'].str.contains('ST')]

        # 市值过滤（20-500亿）
        candidates = candidates[candidates['总市值'].between(2e9, 5e10)]
        return candidates

    def _check_breakout(self, symbol):
        """检查平台突破"""
        pass

    def _get_money_flow(self, symbol):
        """获取资金流"""
        pass

    # -------------------二板-------------------#

    def _monitor_approaching_second_ban(self):
        """二板监控（严格时间窗口）"""
        try:
            # 严格时间窗口：10:30 之前，之后不再监控 TODO 参数化
            if datetime.now().time() > time(10, 30):
                return

            df = ak.stock_zh_a_spot_em()
            prev_ban = self._get_prev_day_first_bans()

            # 二板策略条件 TODO 参数化
            cond = (
                    (df['代码'].isin(prev_ban['代码'])) &
                    (df['涨跌幅'] >= 9.5) &
                    (df['换手率'] > df['代码'].apply(self._dynamic_turnover_threshold)) &
                    # (df['首次涨停时间'] < "10:30:00") &
                    (df['代码'].apply(self._is_concept_leader))
            )

            second_ban_candidates = df[cond]

            # 触发预警
            for _, row in second_ban_candidates.iterrows():
                if row['代码'] not in self.ban_pool['second_ban']:
                    self._trigger_alert('second_ban', row)
                    self.ban_pool['second_ban'].append(row['代码'])

        except Exception as e:
            logging.error(f"二板监控异常：{str(e)}")

    def _check_trigger_conditions(self):
        """检查触发条件"""
        current_df = ak.stock_zh_a_spot_em()

        # 首板触发检查
        for _, row in self.watch_list.iterrows():
            current_data = current_df[current_df['代码'] == row['代码']]
            if not current_data.empty:
                if current_data['涨跌幅'].values[0] >= 9.8 and \
                        current_data['当前量能'].values[0] > row['基准量能'] * 1.2:
                    self._trigger_order('first_ban', current_data.iloc[0])

    def _dynamic_turnover_threshold(self, symbol):
        """动态换手率阈值计算"""
        hist_data = self.hist_ban_data[self.hist_ban_data['代码'] == symbol]
        if len(hist_data) < 5:
            return 0.2

        recent_max = hist_data['换手率'].iloc[-5:].max()
        avg = hist_data['换手率'].mean()
        return max(recent_max, avg * 1.8)

    def _is_concept_leader(self, symbol):
        """板块龙头判断（增强版）"""
        board_stocks = self._get_concept_stocks(symbol)
        if board_stocks.empty:
            return False

        leader = board_stocks.sort_values(
            by=['涨跌幅', '量比', '5分钟资金流入'],
            ascending=[False, False, False]
        ).iloc[0]

        return leader['涨跌幅'] >= 9.8 and leader['封单额'] > 5000000

    # ----------- 核心工具函数 -----------#
    def _is_trading_time(self):
        """判断是否交易时间"""
        now = datetime.now().time()
        return (time(9, 25) <= now <= time(11, 30)) or \
            (time(13, 0) <= now <= time(15, 0))

    def _trigger_alert(self, ban_type, data):
        """触发预警"""
        msg = f"{ban_type.upper()}预警 || 代码：{data['代码']} | 名称：{data['名称']}"
        msg += f"\n涨幅：{data['涨跌幅']:.2f}% | 换手：{data['换手率']:.2f}%"
        msg += f"\n板块：{data['所属板块']} | 量比：{data['量比']:.1f}"
        logging.warning(msg)

    def _trigger_order(self, ban_type, data):
        """触发下单（模拟）"""
        order_msg = f"触发{ban_type.upper()}订单 || 代码：{data['代码']}"
        order_msg += f"@ {data['最新价']:.2f} | 时间：{datetime.now().strftime('%H:%M:%S')}"
        logging.critical(order_msg)

    def _refresh_cache(self):
        """刷新数据缓存"""
        try:
            self.hist_ban_data = ak.stock_zh_a_hist(symbol="", period="daily")
            logging.info("数据缓存刷新成功")
        except Exception as e:
            logging.error(f"缓存刷新失败：{str(e)}")

    def _prepare_prev_bans(self):
        pass

    def _get_prev_day_first_bans(self) -> list[str]:
        """获取前一交易日首板股票"""
        # 将 now 中的时分秒去掉
        now = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        df = self.querier.query('longhu_limit_up_pre', {'date': now, '昨日连板数': 1})
        return df['代码'].values

    def _within_strong_board(self, symbol):
        """所属板块很强"""
        # df = self._query_current_limit_ups()
        # belong_concepts_df = self._query_stock_concepts(symbol)
        # # 只看当天的板块强度:
        # # 1、930 有超过1个一板涨停
        # df_1 = df[df['连板数'] == 0 & df['封板时间'] == '093000']
        # concept_group_1 = df_1.groupby('所属行业').filter(lambda x: len(x) > 1)
        #
        # # 2、当前连板最高标 1 + 2
        # max_ban_count = df['连板数'].max()
        # df_2_1 = df[df['连板数'] == max_ban_count]
        # df_2_2 = df[df['连板数'] > 0 & (df['连板数'] < max_ban_count)]
        #
        # # 3、当前连板身位大于 3
        # # 不要去找从longhu里查找，否则引入未来函数
        # TODO 现在没有办法确定涨停原因，以后可以通过实时龙虎榜数据来判断
        return True

    def _is_strong_stock_pre(self, symbol):
        """个股强度"""
        # 最近三天上过一次强势股排行榜
        dates = get_pre_trade_calendar(3)
        date_times = [datetime.combine(v, datetime.min.time()) for v in dates]
        df = self.querier.query('longhu_strong_pre', {'date': {'$gte': date_times[0]}})
        return symbol in df['代码'].values

    def _get_concept_stocks(self, board):
        """获取概念板块股票列表"""
        pass

    def _query_stock_concepts(self, symbol) -> pd.DataFrame:
        pass

    def shutdown(self):
        self.querier.close()

    def _query_current_limit_ups(self) -> pd.DataFrame:
        pass


# ================ 测试用例 ================#
# if __name__ == "__main__":
#     strategy = EnhancedBanStrategy()
#
#     # 测试用例1: 交易时间判断
#     print("09:30 是否交易时间:", strategy._is_trading_time(datetime(2023, 1, 1, 9, 30).time()))
#
#     # 测试用例2: 动态换手率阈值计算
#     print("\n换手率阈值测试:", strategy._dynamic_turnover_threshold('sh600000'))
#
#     # 测试用例3: 启动监控任务
#     print("\n启动定时监控体系...")
#     strategy.run_schedule()



if __name__ == '__main__':
    print('同步数据...')
    stock_individual_fund_flow_rank_df = ak.stock_individual_fund_flow_rank(indicator="今日")
    print(stock_individual_fund_flow_rank_df.iloc[0])