from db.price import get_history_prices
from utils.checker import *
from utils.db import get_db_session
from utils.filter import *
from utils.filter import filter_unstable_boost, filter_ma_volumn_unboost
from utils.price import get_prices
from datetime import datetime


def boost_3b(trade_date, is_realtime=True):
    """
    连续三日量升、价涨，3-5%+ 的中小盘活跃股
    :param trade_date:
    :param is_realtime:
    :return:
    """
    # 一些配置
    if is_realtime:
        # 获取当前日期和时间
        now = datetime.now()
        # 格式化日期为 '%Y-%m-%d' 格式
        trade_date = now.strftime('%Y-%m-%d')
    above_percent = 75
    df_0 = get_prices(trade_date) if is_realtime else get_history_prices(conn=get_db_session(), trade_date=trade_date)
    # 振幅在3%到5%之间
    df_1 = filter_change_pct(df_0, 1, 8)
    # 换手率在5%到20%之间
    df_2 = filter_turnover_rate(df_1, 3, 50)
    # 量比在1+
    df_3 = filter_volume_ratio(df_2, 1)
    # df_3 = df_2
    # 总市值在50亿到300亿之间
    df_4 = filter_total_mv(df_3, 50, 1000)
    # 过滤不稳定的股票
    df_5 = filter_unstable_boost(df_4, trade_date, above_percent)
    # 过滤价和量不是上升期的股票
    df_67 = filter_ma_volumn_unboost(df_5, trade_date)
    df_8 = filter_st_stocks(df_67)

    print(f'[{trade_date}] Step1#量价齐升/形态量化 & 多因子截面/向量回测 选股： ' + ','.join(df_8['代码'].apply(str)))
    # print(f'[{trade_date}] Step2#板块共振 过滤： 603798,603190,300050,601022')
    # print(f'[{trade_date}] Step3#板块协同 粗排： 300050,601022,603798')
    # print(f'[{trade_date}] Step3#板块轮动 精排： 300050,603798。择时因子：先锋3-Alpha5')



def boost_over_fall(check_date, curr_date):
    conn = get_db_session()
    df_0 = get_history_prices(conn, trade_date=curr_date)
    df_1 = filter_not_falling(df_0)
    stocks = []
    for index in df_1.index:
        symbol = df_1.loc[index, '代码']
        print(f"{10 * '*'}filter for [{symbol}]")
        hist_df = get_history_prices(conn, symbol, check_date, curr_date)
        is_boost = check_four_day_boost(hist_df)
        if is_boost and check_new_highest(hist_df.head(len(hist_df) - 4), check_date):
            print(f"{symbol} is boosted over falling")
            stocks.append(symbol)

    print(f'[{curr_date}]未超过 10/9 高点且最近处于上升期的超跌股： ' + ','.join(stocks))
    return stocks
