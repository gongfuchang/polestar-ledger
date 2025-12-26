import random

from jqdatasdk import *
auth('13325714383', '921230Chess')  # 账号是申请时所填写的手机号；密码为聚宽官网登录密码[^16^]

# #获取平安银行按1分钟为周期以“2015-01-30 14:00:00”为基础前4个时间单位的数据
# df = get_price('000001.XSHE', end_date='2024-01-30 14:00:00',count=4, frequency='minute', fields=['open','close','high','low','volume','money'])
# print(df)
#
# get_industry_stocks('A01', date=None) # 获取申万一级行业A01的所有股票

# bars = get_bars('000001.XSHE', 5, unit='1m',fields=['date','open','close','high','low','volume','money'],
#          include_now=False,end_dt='2024-01-30 14:00:00') # 获取平安银行的10个交易日的日线数据
#
# print(bars)

# 获取所有沪深300的股票
# codes= get_index_stocks('000001.XSHG', date="2024-01-30 14:00:00")
# print(codes)
# bars = get_bars(codes, 1, unit='1m',fields=['date','open','close','high','low','volume','money'],
#          include_now=False,end_dt='2024-01-30 14:00:00')
# print(bars)

# codes= get_index_stocks('000001.XSHG')
# print(len(codes))
# prices = get_price(codes, start_date='2024-11-14', end_date='2024-11-14', frequency='daily', fields=['close', 'paused'], fq='pre')
# print(prices)

# df = get_all_securities("index",'2023-12-21')
# print(df)
# arr = {'times': 0, 'druations': 0, 'down_percent': 0}
# print(arr.times)
# get_ticks('002484.XSHE', start_dt='2023-10-18', end_dt='2023-10-18')

day = get_trade_days(end_date='2023-01-15', count=2)[0]
print(day)