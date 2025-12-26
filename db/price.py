from decimal import Decimal
import pandas as pd

from utils.price import get_trade_date_list


def insert_batch_data(conn, rows_df):
    """Insert batch data into database"""
    with conn.cursor() as cur:
        # 提交 stock_prices 表的插入
        for index, row in rows_df.iterrows():
            record = row.to_dict()
            cur.execute("""
                INSERT INTO stock_prices (trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (trade_date, code) DO UPDATE SET
                    open = EXCLUDED.open,
                    close = EXCLUDED.close,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    volume = EXCLUDED.volume,
                    amount = EXCLUDED.amount,
                    amplitude = EXCLUDED.amplitude,
                    change = EXCLUDED.change,
                    change_pct = EXCLUDED.change_pct,
                    turnover_rate = EXCLUDED.turnover_rate
                """, (record['日期'], record['股票代码'], record['开盘'], record['收盘'], record['最高'],
                      record['最低'], record['成交量'], record['成交额'], record['振幅'], record['涨跌额'],
                      record['涨跌幅'], record['换手率']))
        conn.commit()


def get_history_prices(conn, symbol=None, trade_date=None, start_date=None, end_date=None, count=None):
    """
    Get daily price data for specific symbols or all symbols if symbol is None,
    with optional date range filtering
    :param symbol: A single symbol or a list of symbols
    :param trade_date: Specific trade date
    :param start_date: Start date for the date range
    :param end_date: End date for the date range
    :param count: Number of days to retrieve
    :return: DataFrame with the price data
    """
    if not ((start_date and end_date) or trade_date):
        raise ValueError("Either start_date and end_date must be provided, or trade_date must be provided")

    if count and trade_date:
        trade_dates = get_trade_date_list(trade_date)
        end_index = trade_dates.index(trade_date)
        start_index = max(0, end_index - count + 1)
        start_date = trade_dates[start_index]
        end_date = trade_dates[end_index]

    with conn.cursor() as cur:
        if start_date and end_date:
            if symbol:
                if isinstance(symbol, list):
                    cur.execute("""
                        SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                        FROM stock_prices
                        WHERE trade_date BETWEEN %s AND %s AND code IN %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, tuple(symbol)))
                else:
                    cur.execute("""
                        SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                        FROM stock_prices
                        WHERE trade_date BETWEEN %s AND %s AND code = %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, symbol))
            else:
                cur.execute("""
                    SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                    FROM stock_prices
                    WHERE trade_date BETWEEN %s AND %s
                    ORDER BY trade_date, code
                    """, (start_date, end_date))
        elif trade_date:
            if symbol:
                if isinstance(symbol, list):
                    cur.execute("""
                        SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                        FROM stock_prices
                        WHERE trade_date = %s AND code IN %s
                        ORDER BY code
                        """, (trade_date, tuple(symbol)))
                else:
                    cur.execute("""
                        SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                        FROM stock_prices
                        WHERE trade_date = %s AND code = %s
                        ORDER BY code
                        """, (trade_date, symbol))
            else:
                cur.execute("""
                    SELECT trade_date, code, open, close, high, low, volume, amount, amplitude, change, change_pct, turnover_rate
                    FROM stock_prices
                    WHERE trade_date = %s
                    ORDER BY code
                    """, (trade_date,))
        rows = cur.fetchall()

    # Convert decimal to float
    rows = [[float(x) if isinstance(x, Decimal) else x for x in row] for row in rows]

    return pd.DataFrame(rows, columns=['日期', '代码', '开盘', '收盘', '最高', '最低', '成交量', '成交额', '振幅',
                                       '涨跌额', '涨跌幅', '换手率'])
