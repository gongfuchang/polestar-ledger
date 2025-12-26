import json
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import datetime

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from matplotlib.dates import MONDAY, DateFormatter, DayLocator, WeekdayLocator
from datetime import timedelta
from mplfinance.original_flavor import candlestick_ohlc
import talib as ta


def plot_pattern(quotes, title, pattern_name, index):
    # quotes : pandas dataframe
    # index : annotation index in
    # sample : plot_candle2(AP_df,title='Test',pattern_name='Hanging Man',selected_date='2005-04-29',date1='2005-04-07',date2='2005-05-25')
    mondays = WeekdayLocator(MONDAY)  # major ticks on the mondays
    alldays = DayLocator()  # minor ticks on the days
    weekFormatter = DateFormatter('%b %d')  # e.g., Jan 12
    dayFormatter = DateFormatter('%d')  # e.g., 12

    l = quotes.shape[0]
    d1 = index + 16 if index + 8 < l else l - 1  # 7 day after
    d2 = index - 15 if index - 7 >= 0 else 0  # 7 days before

    # select desired range of dates
    quotes2 = quotes.iloc[range(d2, d1)]
    # print(quotes2.shape)

    fig, ax = plt.subplots()
    fig.subplots_adjust(bottom=0.2)
    ax.xaxis.set_major_locator(mondays)
    ax.xaxis.set_minor_locator(alldays)
    ax.xaxis.set_major_formatter(weekFormatter)
    # ax.xaxis.set_minor_formatter(dayFormatter)

    # plot_day_summary(ax, quotes, ticksize=3)
    candlestick_ohlc(ax, zip(mdates.date2num(quotes2.index.to_pydatetime()),
                             quotes2['open'], quotes2['high'],
                             quotes2['low'], quotes2['close']),
                     width=0.6, colordown='red', colorup='green')

    ax.xaxis_date()
    ax.autoscale_view()
    fig.set_size_inches(10, 5)
    plt.setp(plt.gca().get_xticklabels(), rotation=45, horizontalalignment='right')
    ax.set_title(title)
    ymin, ymax = ax.get_ylim()
    selected_date = quotes.iloc[[index]].index.to_pydatetime()

    ax.annotate(pattern_name,
                xy=(selected_date, quotes.loc[selected_date].high.iloc[0]),
                xytext=(selected_date, quotes.loc[selected_date].high.iloc[0] + (ymax - ymin) / 4),
                arrowprops=dict(facecolor='black', width=0.5, shrink=0.25))
    plt.show()


if __name__ == "__main__":
    # 读取数据
    df = pd.read_csv(
        'daily_MSFT.csv',
        index_col=0,
        parse_dates=True)

    open_prices = df['open'].values  # Renamed variable
    high = df['high'].values
    low = df['low'].values
    close = df['close'].values
    with open('basic_ta_shape.json', 'r') as f:
        configs: list[dict] = json.load(f)['data']
        configs = [conf for conf in configs if conf['key'] in ['CDLCLOSINGMARUBOZU']]
        for conf in configs:
            fun_name = conf['key']
            result = getattr(ta, fun_name)(open_prices, high, low, close)

            # result = ta.CDLCLOSINGMARUBOZU(open_prices, high, low, close)
            hammer_days = np.where(result != 0)[0]
            # conf['name'] 包含中文，去掉中文
            name = re.sub(r'[^\x00-\x7F]+', '', conf['name'])
            chinese_name = re.sub(r'[\x00-\x7F]+', '', conf['name'])
            for i in hammer_days:
                plot_pattern(df, f'{name} day-' + str(i), name, i)
