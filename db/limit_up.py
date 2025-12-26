from decimal import Decimal

import pandas as pd

from utils.price import get_trade_date_list


def insert_batch_data(conn, rows_df):
    """Insert batch data into database"""
    with conn.cursor() as cur:
        # 提交 limit_ups 表的插入
        for index, row in rows_df.iterrows():
            record = row.to_dict()
            cur.execute("""
                INSERT INTO limit_ups (trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (trade_date, code) DO UPDATE SET
                    name = EXCLUDED.name,
                    change_rate = EXCLUDED.change_rate,
                    latest_price = EXCLUDED.latest_price,
                    turnover_amount = EXCLUDED.turnover_amount,
                    circulating_market_value = EXCLUDED.circulating_market_value,
                    total_market_value = EXCLUDED.total_market_value,
                    turnover_rate = EXCLUDED.turnover_rate,
                    sealing_funds = EXCLUDED.sealing_funds,
                    first_sealing_time = EXCLUDED.first_sealing_time,
                    last_sealing_time = EXCLUDED.last_sealing_time,
                    breaking_times = EXCLUDED.breaking_times,
                    limit_up_statistics = EXCLUDED.limit_up_statistics,
                    consecutive_limit_up = EXCLUDED.consecutive_limit_up,
                    industry = EXCLUDED.industry
                """, (record['日期'], record['代码'], record['名称'], record['涨跌幅'], record['最新价'],
                      record['成交额'], record['流通市值'], record['总市值'], record['换手率'],
                      record['封板资金'], record['首次封板时间'], record['最后封板时间'], record['炸板次数'],
                      record['涨停统计'], record['连板数'], record['所属行业']))
        conn.commit()


def get_history_limit_ups(conn, symbol=None, trade_date=None, start_date=None, end_date=None, count=None):
    """
    Get limit up data for specific symbols or all symbols if symbol is None,
    with optional date range filtering
    :param symbol: A single symbol or a list of symbols
    :param trade_date: Specific trade date
    :param start_date: Start date for the date range
    :param end_date: End date for the date range
    :param count: Number of days to retrieve
    :return: DataFrame with the limit up data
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
                        SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                        FROM limit_ups
                        WHERE trade_date BETWEEN %s AND %s AND code IN %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, tuple(symbol)))
                else:
                    cur.execute("""
                        SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                        FROM limit_ups
                        WHERE trade_date BETWEEN %s AND %s AND code = %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, symbol))
            else:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                    FROM limit_ups
                    WHERE trade_date BETWEEN %s AND %s
                    ORDER BY trade_date, code
                    """, (start_date, end_date))
        elif trade_date:
            if symbol:
                if isinstance(symbol, list):
                    cur.execute("""
                        SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                        FROM limit_ups
                        WHERE trade_date = %s AND code IN %s
                        ORDER BY code
                        """, (trade_date, tuple(symbol)))
                else:
                    cur.execute("""
                        SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                        FROM limit_ups
                        WHERE trade_date = %s AND code = %s
                        ORDER BY code
                        """, (trade_date, symbol))
            else:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, sealing_funds, first_sealing_time, last_sealing_time, breaking_times, limit_up_statistics, consecutive_limit_up, industry
                    FROM limit_ups
                    WHERE trade_date = %s
                    ORDER BY code
                    """, (trade_date,))
        rows = cur.fetchall()

    # Convert decimal to float
    rows = [[float(x) if isinstance(x, Decimal) else x for x in row] for row in rows]

    # Convert column names to Chinese
    columns = ['日期', '代码', '名称', '涨跌幅', '最新价', '成交额', '流通市值', '总市值', '换手率', '封板资金',
               '首次封板时间', '最后封板时间', '炸板次数', '涨停统计', '连板数', '所属行业']

    return pd.DataFrame(rows, columns=columns)
