from datetime import datetime, timedelta
from functools import lru_cache

import akshare as ak


# 具备争夺趋上形态
@lru_cache(maxsize=None)
def check_upper_dilemma(symbol):
    # 获取近三天的历史行情数据
    df = ak.stock_zh_a_hist(symbol=symbol, start_date="20241107", end_date="20241111", adjust="qfq")
    if len(df) < 3:
        print(f'没有获取到三天数据：{len(df)}')
        return False

    # 获取第三天的筹码分布数据
    cyq_df = ak.stock_cyq_em(symbol=symbol, adjust="qfq")
    third_day_date = df.iloc[2]['日期']
    third_day_cyq = cyq_df[cyq_df['日期'] == third_day_date]

    # 判断是否符合特定形态
    # 第一天涨6个点以上
    first_day_condition = df.iloc[0]['涨跌幅'] >= 6
    print(f'第一天涨6个点+: {first_day_condition}')

    # 第二天缩量跌5个点到9个点
    second_day_condition = (df.iloc[1]['涨跌幅'] > -9 and df.iloc[1]['涨跌幅'] < -5) and df.iloc[1]['成交量'] < \
                           df.iloc[0]['成交量']
    print(f'第二天缩量大跌: {second_day_condition}')

    # 第三天进一步缩量且涨跌幅为-1%到+1%
    third_day_volume_condition = df.iloc[2]['成交量'] < df.iloc[1]['成交量']
    third_day_pct_change_condition = df.iloc[2]['涨跌幅'] > -1 and df.iloc[2]['涨跌幅'] < 1
    print(f'第三天进一步缩量: {third_day_volume_condition}')
    print(f'第三天涨跌幅为-1%到+1%: {third_day_pct_change_condition}')

    # 长腿十字
    third_day_long_leg = df.iloc[2]['振幅'] > 6 and (
            df.iloc[2]['最高'] - df.iloc[2]['开盘'] < df.iloc[2]['收盘'] - df.iloc[2]['最低'])
    print(f'长腿十字: {third_day_long_leg}')

    # 第三天筹码的获利盘小于75%
    third_day_cyq_condition = third_day_cyq['获利比例'].iloc[0] < 0.75
    print(f'小获取盘: {third_day_cyq_condition}')

    # 判断是否符合所有条件
    if first_day_condition and second_day_condition and third_day_volume_condition and third_day_pct_change_condition and third_day_long_leg and third_day_cyq_condition:
        print("股票符合特定形态")
        return True
    else:
        print("股票不符合特定形态")
        return False


def check_strong_average_perf(df, above_percent):
    if len(df) == 0:
        return False, False

    above_sma_count = (df['收盘'] >= df['均价']).sum()

    # 计算高于均线的价格比例
    above_sma_ratio = above_sma_count / len(df)

    # 判断比例是否达到80%
    is_above_given_percent = above_sma_ratio * 100 >= above_percent

    print(f"高于均线的价格比例：{above_sma_ratio:.2%}")

    # 判断最新价是否回踩均价
    average_price = df['均价'].iloc[-1]
    latest_price = df['收盘'].iloc[-1]  # 最新成交价
    is_retrace = latest_price < average_price  # 如果最新价小于均价，则认为是回踩

    print(f"最新价: {latest_price}, 均价: {average_price}")
    return is_above_given_percent, is_retrace


@lru_cache(maxsize=None)
def check_ma_boost(trade_date, symbol):
    # 将日期字符串转换为datetime对象
    date_obj = datetime.strptime(trade_date, '%Y-%m-%d')

    # 计算60天前的日期
    date_60_days_ago = date_obj - timedelta(days=120)

    # 将结果转换回字符串
    date_60_days_ago_str = date_60_days_ago.strftime('%Y%m%d')

    df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=date_60_days_ago_str,
                            end_date=date_obj.strftime('%Y%m%d'))
    if len(df) == 0:
        return None, None, False

    df['ma5'] = df['收盘'].rolling(window=5).mean()
    df['ma10'] = df['收盘'].rolling(window=10).mean()
    df['ma20'] = df['收盘'].rolling(window=20).mean()
    df['ma60'] = df['收盘'].rolling(window=60).mean()
    latest_row = df.iloc[::-1].iloc[0]
    is_ma_boost = latest_row['ma5'] > latest_row['ma10'] and latest_row['ma10'] > latest_row['ma60']
    return df.iloc[::-1], latest_row, is_ma_boost


def check_volumn_boost(df):
    return df.iloc[0]['成交量'] > df.iloc[1]['成交量'] and df.iloc[1]['成交量'] >= df.iloc[2]['成交量']
    # return df.iloc[2]['成交量'] > df.iloc[3]['成交量'] and df.iloc[1]['成交量'] >= df.iloc[2]['成交量']
    # return df.iloc[3]['成交量'] > df.iloc[4]['成交量'] and df.iloc[2]['成交量'] > df.iloc[3]['成交量'] and df.iloc[1]['成交量'] >= df.iloc[2]['成交量']


def check_stable_bias_perf(df):
    if len(df) == 0:
        return False, False
    # 计算乖离率，这里我们使用成交均价作为参考
    df['乖离'] = (df['收盘'] - df['均价']) / df['均价'] * 100

    # 判断过去2小时内乖离率是否小幅震荡
    # 假设2小时有120分钟数据
    df_last_2_hours = df.tail(120)
    bias_diff = df_last_2_hours['乖离'].diff().abs()
    is_small_fluctuation = bias_diff.max() < 1  # 设置阈值为1%

    # 判断过去二十分钟内乖离率是否都是正的
    df_last_20_minutes = df.tail(20)
    is_all_positive = (df_last_20_minutes['乖离'] > 0).all()

    # 返回结果
    return is_small_fluctuation, is_all_positive


# 四日内逐步提升放量
# 检查过去四天的交易量和价格变化，是否满足：
# 1、头三天交易量和价格在均拉升
def check_four_day_boost(daily_df):
    if len(daily_df) < 4:
        return False
    last_four_days = daily_df.tail(4)
    # 检查头三天交易量和价格是否都在上升
    if (last_four_days['成交量'].diff().tail(2) > 0).all() and (last_four_days['收盘'].diff().tail(2) > 0).all():
        return True
    return False


def check_new_highest(daily_df, compare_date):
    if len(daily_df) == 0 or compare_date is None:
        return False
    previous_high = daily_df[daily_df['日期'] == compare_date]['最高'].max()
    return daily_df['最高'].max() <= previous_high
