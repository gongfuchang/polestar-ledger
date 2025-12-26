import time

from utils.price import get_tu_entry


def get_daily(pro, ts_code='', trade_date='', start_date='', end_date=''):
    for _ in range(3):
        try:
            if trade_date:
                df = pro.daily(ts_code=ts_code, trade_date=trade_date)
            else:
                df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        except:
            time.sleep(1)
        else:
            return df


if __name__ == '__main__':
    pro = get_tu_entry()
    cals = pro.trade_cal(exchange='SSE', is_open='1',
                       start_date='20200101',
                       end_date='20241125',
                       fields='cal_date')
    for date in cals['cal_date'].values:
        df = get_daily(pro=pro, trade_date=date)
        print(df.head)

