import pandas as pd

from utils.checker import check_strong_average_perf, check_stable_bias_perf, check_ma_boost, check_volumn_boost
from utils.price import get_hist_min


def filter_change_pct(df, low, high):
    return df[(df['涨跌幅'] >= low) & (df['涨跌幅'] <= high)]


def filter_turnover_rate(df, low, high):
    return df[(df['换手率'] >= low) & (df['换手率'] <= high)]


def filter_volume_ratio(df, low, high=100):
    return df[(df['量比'] >= low) & (df['量比'] <= high)]


def filter_total_mv(df, low, high):
    return df[(df['总市值'] >= low) & (df['总市值'] <= high)]


# 收了一个十字星
def filter_star_close(df):
    return df[(df['涨跌幅'] >= -1) & (df['涨跌幅'] <= 1) & (df['振幅'] > 8) & (
            df['最高'] - df['今开'] < df['最新价'] - df['最低'])]


def filter_unstable_boost(df, trade_date, above_percent):
    """
    过滤不稳定的股票，只保留稳定的股票
    :param df: 数据集
    :param trade_date: 交易日期
    :param above_percent: 高于均线的比例
    :return: 过滤后的数据集
    """
    if len(df) == 0:
        return df
    df_filter = pd.DataFrame(index=df.index)
    for index in df.index:
        symbol = df.loc[index, '代码']
        # print(f"{10 * '*'}filter for [{symbol}]")
        min_df = get_hist_min(symbol, trade_date)
        is_above_given_percent, is_retrace = check_strong_average_perf(min_df, above_percent)
        df_filter.loc[index, 'is_above_given_percent'] = is_above_given_percent
        df_filter.loc[index, 'is_retrace'] = is_retrace

        is_small_fluctuation, is_all_positive = check_stable_bias_perf(min_df)
        df_filter.loc[index, 'is_small_fluctuation'] = is_small_fluctuation
        df_filter.loc[index, 'is_all_positive'] = is_all_positive

        # print(f"[上行性] 是否达到{above_percent}%：{is_above_given_percent}, 是否回踩: {is_retrace}")
        # print(
        #     f"[稳定性] 过去2小时内乖离率小幅震荡：{is_small_fluctuation},过去二十分钟内乖离率都是正的：{is_all_positive}")
    # 默认严格，如果股票池较小，则宽松
    # 严格条件
    result = df[(
            df_filter['is_above_given_percent']
            # & df_filter['is_retrace']
            & df_filter['is_small_fluctuation']
            & df_filter['is_all_positive']
    )
    ]
    if len(result) <= 3:
        # 宽松条件
        result = df[(
                        df_filter['is_small_fluctuation']
                    ) & (
                            df_filter['is_above_given_percent']
                            | df_filter['is_all_positive']
                    )]
    return result


def filter_ma_volumn_unboost(df, trade_date):
    if len(df) == 0:
        return df
    df_filter = pd.DataFrame(index=df.index)
    for index in df.index:
        symbol = df.loc[index, '代码']
        print(f"{10 * '*'}filter for [{symbol}]")
        row_df, latest_row, is_ma_boost = check_ma_boost(trade_date, symbol)
        is_volumn_boost = check_volumn_boost(row_df)
        df_filter.loc[index, 'is_ma_boost'] = is_ma_boost
        df_filter.loc[index, 'is_volumn_boost'] = is_volumn_boost
        print(f'is_ma_boost: {is_ma_boost}, is_volumn_boost: {is_volumn_boost}')
    result = df[df_filter['is_ma_boost'] & df_filter['is_volumn_boost']]
    return result


def filter_st_stocks(df):
    if len(df) == 0:
        return df
    if '名称' in df.columns:
        result = df[~df['名称'].str.startswith('ST') & ~df['名称'].str.startswith('*ST')]
    else:
        result = df
    return result


# 过滤出当天高开但尾盘回落的股票
# 定义高开：涨跌幅大于昨日收盘价的 7%
# 定义回落：收盘价小于全天最高价的 5%
def filter_not_falling(daily_stocks_df, open_chg_pct=5, close_fall_pct=3):
    df = pd.DataFrame(daily_stocks_df)
    if len(df) == 0:
        return df
    mask = (df['开盘'] > (1 + open_chg_pct / 100) * df['收盘'] / (1 + df['涨跌幅'] / 100)) & (
                (df['收盘'] * (1 + close_fall_pct / 100) <= df['最高']) | (df['涨跌幅'] < 0))
    result = df[mask]
    return result
