from datetime import datetime, date, timedelta
from decimal import Decimal, ROUND_HALF_UP

import akshare as ak

import pandas as pd

from functools import lru_cache
from utils.common import cache_with_expiry


@cache_with_expiry
@lru_cache(maxsize=None)
def get_prices(trade_date=''):
    stock_sh_a_spot_em_df = ak.stock_sh_a_spot_em()
    stock_sz_a_spot_em_df = ak.stock_sz_a_spot_em()
    df = pd.concat([stock_sh_a_spot_em_df, stock_sz_a_spot_em_df], ignore_index=True)
    df['总市值'] = (df['总市值'] / (10 ** 8)).round(1)
    df = df[~df['名称'].str.startswith('ST') & ~df['名称'].str.startswith('*ST')]
    print(df.head(1))

    return df


@cache_with_expiry
@lru_cache(maxsize=None)
def get_symbols():
    stock_zh_a_spot_em_df = ak.stock_zh_a_spot_em()
    print(stock_zh_a_spot_em_df)
    return stock_zh_a_spot_em_df['代码'].values


def get_symbols2():
    df = ak.stock_a_indicator_lg(symbol="all")
    print(df)
    return df['code'].values


@cache_with_expiry
@lru_cache(maxsize=None)
def get_concepts():
    concepts_pf = ak.stock_board_concept_name_em()
    print(concepts_pf)
    return concepts_pf['板块代码'].values


@cache_with_expiry
@lru_cache(maxsize=None)
def get_concept_names():
    concepts_pf = ak.stock_board_concept_name_em()
    print(concepts_pf)
    return concepts_pf['板块名称'].values


@cache_with_expiry
@lru_cache(maxsize=None)
def get_boards():
    board_pf = ak.stock_board_industry_name_em()
    print(board_pf)
    return board_pf['板块代码'].values


@cache_with_expiry
@lru_cache(maxsize=None)
def get_board_names():
    board_pf = ak.stock_board_industry_name_em()
    print(board_pf)
    return board_pf['板块名称'].values


@cache_with_expiry
@lru_cache(maxsize=None)
def get_prices_sina(trade_date=''):
    df = ak.stock_zh_a_spot()
    df = df[~df['名称'].str.startswith('ST') & ~df['名称'].str.startswith('*ST')]
    print(df.head(1))
    # 将代码的字母前缀去掉
    df['代码'] = df['代码'].str.extract('(\d+)')

    return df


@cache_with_expiry
@lru_cache(maxsize=None)
def get_history_prices_directly(symbol, start_date, end_date):
    start_date = start_date.replace('-', '')
    end_date = end_date.replace('-', '')
    df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
    return df


@cache_with_expiry
@lru_cache(maxsize=None)
def get_hist_min(symbol, trade_date):
    # 获取分时数据
    return ak.stock_zh_a_hist_min_em(symbol=symbol, start_date=trade_date + " 09:30:00",
                                     end_date=trade_date + " 15:00:00", period="1", adjust="")


@lru_cache(maxsize=None)
def get_trade_date_list(start_date: str | date | datetime) -> list[date]:
    cal_df = ak.tool_trade_date_hist_sina()
    # 处理 start_date 为字符串的情况
    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y%m%d').date()

    # 处理 start_date 为 datetime 对象的情况
    elif isinstance(start_date, datetime):
        start_date = start_date.date()

    cal_df = cal_df[cal_df['trade_date'] >= start_date]
    cal_df = cal_df[cal_df['trade_date'] <= datetime.now().date()]

    # 转换为日期格式
    cal_df['trade_date'] = pd.to_datetime(cal_df['trade_date']).dt.date
    cal_list = cal_df['trade_date'].values
    return cal_list.tolist()


def get_pre_trade_calendar(delta: int) -> list[date]:
    """获取前delta个交易日"""
    cal_df = ak.tool_trade_date_hist_sina()
    end_date = datetime.now().date()
    cal_df = cal_df[(cal_df['trade_date'] <= end_date)]
    cal_list = cal_df['trade_date'].values
    return cal_list[-delta:]


def get_next_trade_date(start_date: str | date | datetime) -> date | None:
    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y%m%d').date()
    elif isinstance(start_date, datetime):
        start_date = start_date.date()
    """获取下一个交易日"""
    cal_list = get_trade_date_list(start_date)
    if len(cal_list) == 0 or start_date not in cal_list:
        return None
    if len(cal_list) == 1:
        return cal_list[0]
    # 遍历日期，找到下一个交易日
    return next(cal_list[i + 1] for i in range(len(cal_list) - 1) if cal_list[i] == start_date)


def get_market_rate_by_symbol(symbol) -> tuple[str, float]:
    # 根据代码前缀判断市场
    if symbol.startswith('60'):
        return 'sh', 1.1  # 上证主板
    elif symbol.startswith('68'):
        return 'sh', 1.2  # 上证科创板
    elif symbol.startswith('00'):
        return 'sz', 1.1  # 深证主板
    elif symbol.startswith('30'):
        return 'sz', 1.2  # 深证创业板
    elif symbol.startswith(('8', '9', '4')):
        return 'bj', 1.3  # 北证
    else:
        return '', 0  # 未知市场


def get_market_by_symbol(symbol):
    market, rate = get_market_rate_by_symbol(symbol)
    return market


def is_limit_up(symbol, last_close_price, current_price, hint=None):
    # 根据股票代码前缀自动判断涨停限制
    market, limit_up_rate = get_market_rate_by_symbol(symbol)
    if not market:
        return False

    # TODO 对于新股第一天上市，涨幅大于1.35倍的，直接返回 False。这里假定新股第一天上市的涨幅大于1.35倍
    if limit_up_rate > 1.35:
        return False

    limit_up_price = float(round(Decimal(last_close_price * limit_up_rate), 2))  # 计算涨停价
    # print(f'{"-"*50}')
    # print(f'{symbol} ==>现价: {current_price}, 昨收: {last_close_price}, 计算出的涨停价: {limit_up_price}')

    if last_close_price == 0:  # 有可能是新股第一天上市，所以没有前一天的收盘价
        return False

    if (limit_up_price - current_price) / last_close_price * 100 > 1:
        return False

    # 判断当前价格是否等于涨停价：计算出的涨停价和当前价格，相对于昨收价的涨幅，如果当前价格更接近，则说明是涨停
    diff_cal = (limit_up_price - last_close_price) / last_close_price - (limit_up_rate - 1)
    diff_act = (current_price - last_close_price) / last_close_price - (limit_up_rate - 1)
    if hint and abs(abs(diff_cal) - abs(diff_act)) < 0.001:
        return True

    result = abs(diff_cal) >= abs(diff_act)

    return result


def cal_5m_interval(rstart: str = None, rend: str = None) -> list[(str, str)]:
    """
    从 0925 到 1500，中间有休市 1130-1300，每五分钟请求一次，并限制在 rstart 和 rend 之间
    :param rstart: 开始时间，例如 '0925'
    :param rend: 结束时间，例如 '1500'
    :return: start 和 end 时间，例如 [(0930, 0935), ....]
    """
    # 2025-10-12 fix: 漏掉了 1300-1305，手动补足
    # if True:
    #     return [('1130', '1305')]
    start_time = datetime.strptime('09:25:00', '%H:%M:%S').time()
    end_time = datetime.strptime('15:00:00', '%H:%M:%S').time()
    interval = timedelta(minutes=5)
    current_time = start_time
    intervals = []

    # 将 rstart 和 rend 转换为时间对象
    rstart_time = datetime.strptime(rstart, '%H%M').time() if rstart else datetime.strptime('09:25:00',
                                                                                            '%H:%M:%S').time()
    rend_time = datetime.strptime(rend, '%H%M').time() if rend else datetime.strptime('15:00:00', '%H:%M:%S').time()

    while current_time < end_time:
        next_time = (datetime.combine(date.today(), current_time) + interval).time()
        if current_time == datetime.strptime('13:00:00', '%H:%M:%S').time():
            intervals.append(('1130', '1305'))
        elif current_time < datetime.strptime('11:30:00', '%H:%M:%S').time() or \
                (current_time > datetime.strptime('13:00:00', '%H:%M:%S').time() and next_time <= end_time):
            # 仅保留在 rstart 和 rend 范围内的时间区间
            if current_time >= rstart_time and next_time <= rend_time:
                intervals.append((current_time.strftime('%H%M'), next_time.strftime('%H%M')))
        current_time = next_time

    return intervals
