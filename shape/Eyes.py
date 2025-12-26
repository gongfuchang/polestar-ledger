import os

import pandas as pd
import numpy as np

from db.price import get_history_prices
from utils.db import get_db_session

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import asyncio
from tqdm.asyncio import tqdm
import traceback

#
# if os.name == 'posix': # 如果系统是mac或者linux
#     plt.rcParams['font.sans-serif'] = ['Songti SC'] #中文字体为宋体,还可以选['Arial Unicode MS']
# else:
#     plt.rcParams['font.sans-serif'] = ['Microsoft YaHei'] # 在windows系统下显示微软雅黑
# plt.rcParams['axes.unicode_minus'] = False # 负号用 ASCII 编码的-显示，而不是unicode的 U+2212
#
# # Verify the font is set correctly
# print("Current font:", plt.rcParams['font.sans-serif'])

'''
1. 均线交叉形成“天眼”
5日代表短期趋势，20日代表中期趋势。  5日均线短暂下穿20日均线后快速回升，形成闭合的“眼睛”状结构，眼睛越大越好。	
2. 成交量萎缩至“地量”
成交量需缩至近期蕞低水平（通常为顶部天量的20%以内），表明抛压衰竭，市场情绪冰点，主力未出货。	
3. 长下影线
日K线常伴随下影线，显示股价跌后快速收回，止跌信号明确。	
4.回调幅度与时间
回调幅度不超过15%，时间不超过20天，避免趋势走坏。	
5.趋势确认
20日均线必须持续上行，若走平或向下，即使出现“天眼地量”也需警惕主力诱多。
优先选择逆势抗跌或横盘整理的个股，强于大盘表现。	
6. 上车时机
形态形成当日即可上车。但需结合量能、分时图确认突破有效性。
'''

from pprint import pprint
import mplfinance as mpf


def plot_tianyan_pattern(stock_data, signal_date, ma_periods=(5, 20), save_path=None):
    """
    绘制天眼地量形态图表
    :param stock_data: 包含技术指标的DataFrame
    :param signal_date: 形态确认日期
    :param ma_periods: 均线周期
    :param save_path: 图片保存路径（可选）
    """
    # 设置日期索引
    plot_data = stock_data.set_index('日期').copy()
    plot_data.rename(columns={
        '开盘': 'Open',
        '最高': 'High',
        '最低': 'Low',
        '收盘': 'Close',
        '成交量': 'Volume'
    }, inplace=True)
    plot_data.index = pd.to_datetime(plot_data.index)

    # 确认 signal_date 存在于数据中
    if signal_date not in plot_data.index:
        print(f"Error: signal_date {signal_date} not found in stock_data")
        return

    # 确定时间范围（形态确认前后各20个交易日）
    date_index = plot_data.index.get_loc(signal_date)
    start_idx = max(0, date_index - 20)
    end_idx = min(len(plot_data), date_index + 20)
    plot_data = plot_data.iloc[start_idx:end_idx]

    # 创建子图布局
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10), sharex=True, gridspec_kw={'height_ratios': [3, 1]})

    # 绘制K线图（蜡烛图）
    mpf.plot(plot_data, type='candle', style='yahoo', mav=[5, 20], ax=ax1, volume=ax2, show_nontrading=False)

    # 添加标注元素
    signal_point = plot_data.loc[signal_date]

    # 标注天眼形态区间
    ax1.annotate('天眼形态区间',
                 xy=(signal_date, signal_point[f'MA{ma_periods[1]}']),
                 xytext=(-60, 30),
                 textcoords='offset points',
                 arrowprops=dict(arrowstyle="->", color='red'),
                 color='red',
                 fontsize=12)

    # 高亮地量柱
    min_vol_idx = plot_data['Volume'].idxmin()
    ax2.annotate('地量',
                 xy=(min_vol_idx, plot_data.loc[min_vol_idx]['Volume']),
                 xytext=(0, 15),
                 textcoords='offset points',
                 arrowprops=dict(arrowstyle="->", color='blue'),
                 color='blue',
                 fontsize=12)

    # 添加均线标签
    ax1.legend(loc='upper left')

    # 设置图表标题
    symbol = plot_data.iloc[0]['代码']
    ax1.set_title(f'{symbol} 天眼地量形态检测 - {signal_date}', fontsize=16)

    # 格式化日期显示
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)

    # 保存或显示图表
    plt.show()
    plt.close()
# 对比的前 N 天成交量最大值
MAX_VOL_PRE_DURATION = 30

# 最小下影线比例阈值，下影线脚长，值越大越好
MIN_LOWER_SHADOW_THRESHOLD = 0.2

# 最长跨度阈值
MAX_EYE_DURATION_THRESHOLD = 30

# 最短跨度阈值
MIN_EYE_DURATION_THRESHOLD = 3

# 最大回调幅度阈值，不能太大，否则说明可能破位
MAX_PULLBACK_RATE_THRESHOLD = 0.6

# 最大成交量缩减比例阈值，越小说明地量越明显
MAX_VOL_SHRINK_RATE_THRESHOLD = 0.5

# 是否输出 debug 信息
DEBUG = False

def calculate_technical_indicators(df):
    """
    计算技术指标
    """
    # 计算下影线比例（下影线长度/K线总长度）
    df['下影线比例'] = (np.minimum(df['收盘'], df['开盘']) - df['最低']) / (df['最高'] - df['最低']).replace(
        0, 0.001)

    # 计算成交量前 N 日最大值
    df['VOL_PRE_MAX'] = df['成交量'].rolling(window=MAX_VOL_PRE_DURATION).max()
    return df


def find_eye_pattern(df):
    """
    寻找均线"天眼"形态
    """
    eye_points = []

    # 参数配置
    max_eye_duration = 10  # 天眼最大形成周期（交易日）
    min_eye_duration = 3  # 天眼最小形成周期

    if len(df) < max_eye_duration:
        print(f"历史数据不足，无法判断天眼形态: {df.iloc[0]['代码']}")
        return eye_points

    for i in range(max_eye_duration, len(df)):
        # 寻找金叉（5日线上穿20日线）
        if df['MA5'].iloc[i] > df['MA20'].iloc[i] and df['MA5'].iloc[i - 1] <= df['MA20'].iloc[i - 1]:
            if DEBUG:
                print(f"发现金叉：{df.iloc[i]['日期']}")
            # 向前寻找最近的死叉
            for j in range(i - 1, max(0, i - max_eye_duration), -1):
                if df['MA5'].iloc[j] < df['MA20'].iloc[j] and df['MA5'].iloc[j - 1] >= df['MA20'].iloc[j - 1]:
                    # TODO：先取消这个条件，后续开启： 死叉找到后，还需要判断这个区间每日最高价是否都小于MA20，否则是”受伤“的眼睛
                    # if (df['最高'].iloc[j:i-1] < df['MA20'].iloc[j:i-1]).all():
                    if (i - j) >= min_eye_duration:
                        eye_points.append((j, i))
                        if DEBUG:
                            print(f"发现天眼形态：{df.iloc[j]['日期']} - {df.iloc[i]['日期']}")
                    # 注意，找到最近的一个死叉后，应该结束内层循环
                    break
    return eye_points


def check_conditions(df, eye_start, eye_end):
    """
    检查各项技术条件
    """
    current_index = eye_end
    current_data = df.iloc[current_index]

    # 1. 成交量条件（地量）
    # 找到这个区间内，收盘价最低的是哪一天
    min_close_iloc_idx = df.index.get_loc(df['收盘'].iloc[eye_start:current_index + 1].idxmin())
    # 这一天的成交量要小于其前30个交易日最高换手的20%
    # 注意，不要去查找 eye_end 后的交易日的成交量，否则会引入未来函数
    vol_shrink_rate = df['成交量'].iloc[min_close_iloc_idx] / df['VOL_PRE_MAX'].iloc[min_close_iloc_idx]
    vol_condition = (vol_shrink_rate <= MAX_VOL_SHRINK_RATE_THRESHOLD)

    # 2. 下影线条件
    # 在最低价，或者最低价之前2个交易日，收了一个长下影线，说明有抛压，但是价格迅速回升
    shadow_condition = (df.iloc[min_close_iloc_idx - 2: min_close_iloc_idx]['下影线比例'] >= MIN_LOWER_SHADOW_THRESHOLD).any()

    # 3. 回调幅度条件
    # 顶点价格定义，既可以是天眼形态的最高点，也可以是死叉日（eye_start）交易日的收盘价
    # peak_price = df['收盘'].iloc[eye_start:current_index + 1].max()
    peak_price = df['收盘'].iloc[eye_start]
    pullback_rate = (peak_price - current_data['收盘']) / peak_price
    pullback_condition = (pullback_rate <= MAX_PULLBACK_RATE_THRESHOLD)

    # 4. 趋势条件（20日线趋势） TODO 这是一个卖出信号，后续走平而已
    # ma20_trend = (df['MA20'].iloc[current_index] > df['MA20'].iloc[current_index - 3])

    fitted = all([vol_condition, shadow_condition, pullback_condition])
    if not fitted:
        return False, 0, 0, 0, False, False, 0, 0

    # 5.计算一些必要的数据
    # 5.1. 眼的面积（大小）：MA20-MA5 差值的累计和
    eye_mansion = abs(df['MA20'].iloc[eye_start:current_index + 1].sum() - df['MA5'].iloc[eye_start:current_index + 1].sum())
    # 金叉位置相对于最低点累计涨幅
    golden_rate = (df['收盘'].iloc[current_index] - df['收盘'].iloc[min_close_iloc_idx]) / df['收盘'].iloc[min_close_iloc_idx]

    # 5.3 是否刺破眼睛
    # 判断是否有最高价高于MA20
    broken_up = (df['最低'].iloc[eye_start:current_index + 1] >= df['MA20'].iloc[eye_start:current_index + 1]).any()
    # 判断是否有最低价低于MA5
    broken_down = (df['最高'].iloc[eye_start:current_index + 1] <= df['MA5'].iloc[eye_start:current_index + 1]).any()

    # 5.4 最大振幅
    max_price = df['最高'].iloc[eye_start:current_index + 1].max()
    min_price = df['最低'].iloc[eye_start:current_index + 1].min()
    max_drawback = (max_price - min_price) / min_price


    return fitted, vol_shrink_rate, pullback_rate, eye_mansion, broken_up, broken_down, golden_rate, max_drawback


def find_tianyan_diliang(stock_data):
    """
    主判断函数
    """
    # 技术指标计算
    df = calculate_technical_indicators(stock_data.copy())

    # 寻找天眼形态
    eye_patterns = find_eye_pattern(df)

    signals = []
    for start, end in eye_patterns:
        (fitted, vol_shrink_rate, pullback_rate, eye_mansion,
         broken_up, broken_down, golden_rate, max_drawback) = check_conditions(df, start, end)
        if fitted:
            signals.append({
                'start_date': df.iloc[start]['日期'],
                'end_date': df.iloc[end]['日期'],
                'code': df.iloc[end]['代码'],
                'close': df.iloc[end]['收盘'],
                'vol_shrink_rate': vol_shrink_rate,
                'pullback_rate': pullback_rate,
                'duration': end - start,
                'eye_mansion': eye_mansion,
                'broken_up': broken_up,
                'broken_down': broken_down,
                'golden_rate': golden_rate,
                'max_drawback': max_drawback
            })
    signals = pd.DataFrame(signals)

    return signals


async def discover_eyes_with_semaphore(semaphore, symbol, prices):
    async with semaphore:
        return dicover_eyes_by_prices(symbol, prices)


async def discover_eyes_batch(prices, max_concurrent_requests=50):
    semaphore = asyncio.Semaphore(max_concurrent_requests)
    tasks = [discover_eyes_with_semaphore(semaphore, symbol, data) for symbol, data in prices.groupby('代码')]
    results = await tqdm.gather(*tasks)
    filtered_results = [result for result in results if not result.empty and not result.isna().all().all()]

    if not filtered_results:
        return None

    return pd.concat(filtered_results, ignore_index=True)


def discover_eyes(conn, given_symbols, start_date, end_date):
    prices = get_history_prices(conn, given_symbols, None, start_date, end_date)
    batch_size = 500
    # 把数据按照代码分组，分批处理
    symbols = prices['代码'].unique()
    df = pd.DataFrame()

    for i in tqdm(range(0, len(symbols), batch_size), desc="Fetching batches"):
        batch_start = i * batch_size
        try:
            batch = symbols[i:i + batch_size]
            batch_data = prices[prices['代码'].isin(batch)]
            profit_df = asyncio.run(discover_eyes_batch(batch_data))
            if profit_df is not None and not profit_df.empty:
                df = pd.concat([profit_df, df])
        except Exception as e:
            print(f'处理分批任务时出错, 批位置：{i}->{batch_start}')
            traceback.print_exc()
            continue

    return df


def dicover_eyes_by_prices(symbol, prices):
    # 计算均线
    prices['MA5'] = prices['收盘'].rolling(window=5).mean()
    prices['MA20'] = prices['收盘'].rolling(window=20).mean()
    # 执行判断
    eyes_data = find_tianyan_diliang(prices)

    if eyes_data.empty:
        return eyes_data

    # # 绘制天眼形态图表
    # if not results.empty:
    #     symbol = results.iloc[0]['代码']
    #     signal_date = pd.to_datetime(results.iloc[0]['结束日期'])
    #     suffix = signal_date.strftime('%Y%m%d')
    #     plot_tianyan_pattern(prices, signal_date, save_path=f'{symbol}_tianyan_{suffix}.png')

    # 统计天眼发生时，往后几个交易日的收益情况：1日、3日、5日、10日
    stock_data = prices.set_index('日期').copy()
    stock_data.index = pd.to_datetime(stock_data.index)
    profits_dict = {}

    for _, row in eyes_data.iterrows():
        signal_date = pd.to_datetime(row['end_date'])
        signal_index = stock_data.index.get_loc(signal_date)
        signal_price = row['close']
        key = row['end_date'].strftime('%Y%m%d')
        profits_dict[key] = {}

        for days in [-5, -3, -1]:
            if signal_index + days >= 0:
                end_price = prices.iloc[signal_index + days]['收盘']
                profit = (end_price - signal_price) / signal_price
            else:
                profit = None
            profits_dict[key][f'BP{days}'] = profit

        for days in [1, 3, 5, 7, 10, 14, 20, 30]:
            if signal_index + days < len(prices):
                end_price = prices.iloc[signal_index + days]['收盘']
                profit = (end_price - signal_price) / signal_price
            else:
                profit = None  # 或者设置为其他默认值

            profits_dict[key][f'AP{days}'] = profit

        # profits_dict[key]['info'] = row.to_dict()
        # 将 row 所有列放进去
        profits_dict[key].update(row.to_dict())

    # 构建 DataFrame
    profits_df = pd.DataFrame.from_dict(profits_dict, orient='index')
    profits_df['code'] = symbol
    return profits_df


# 使用示例
if __name__ == "__main__":
    # 假设通过接口获取的历史数据（示例格式）
    conn = get_db_session()
    now = pd.Timestamp.now().strftime('%Y-%m-%d')
    symbols = ['001277', '301392', '001366', '001872', '300063']
    symbols = None
    # symbols = ['300076']
    # symbols = ['300709']
    # DEBUG = True
    profit_df = discover_eyes(conn, symbols, '2024-01-01', now)
    # profit_df = discover_eyes(conn, symbols, '2024-08-20', '2024-12-31')
    profit_df = pd.DataFrame(profit_df).map(lambda x: round(x*100, 3) if isinstance(x, float) else x)

    # 设置 Pandas 显示选项
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)

    print(f'{"--" * 10}绘制收益表格{"--" * 10}')
    print(profit_df)

    # # 保存到 csv 文件
    profit_df.to_csv('profit_df.csv', index=False)