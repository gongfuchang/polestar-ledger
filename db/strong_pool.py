import pandas as pd
from decimal import Decimal

def get_history_strong_pools(conn, symbol, start_date='', end_date=''):
    with conn.cursor() as cur:
        if isinstance(symbol, list):
            if start_date and end_date:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, limit_up_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, speed_up, is_new_high, volume_ratio, limit_up_statistics, selection_reason, industry
                    FROM strong_pool
                    WHERE trade_date BETWEEN %s AND %s AND code IN %s
                    ORDER BY code
                    """, (start_date, end_date, tuple(symbol)))
            else:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, limit_up_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, speed_up, is_new_high, volume_ratio, limit_up_statistics, selection_reason, industry
                    FROM strong_pool
                    WHERE code IN %s
                    ORDER BY code
                    """, (tuple(symbol),))
        else:
            if start_date and end_date:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, limit_up_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, speed_up, is_new_high, volume_ratio, limit_up_statistics, selection_reason, industry
                    FROM strong_pool
                    WHERE trade_date BETWEEN %s AND %s AND code = %s
                    ORDER BY code
                    """, (start_date, end_date, symbol))
            else:
                cur.execute("""
                    SELECT trade_date, code, name, change_rate, latest_price, limit_up_price, turnover_amount, circulating_market_value, total_market_value, turnover_rate, speed_up, is_new_high, volume_ratio, limit_up_statistics, selection_reason, industry
                    FROM strong_pool
                    WHERE code = %s
                    ORDER BY code
                    """, (symbol,))
        rows = cur.fetchall()

    # Convert decimal to float
    rows = [[float(x) if isinstance(x, Decimal) else x for x in row] for row in rows]

    # Convert column names to Chinese
    columns = ['日期', '代码', '名称', '涨跌幅', '最新价', '涨停价', '成交额', '流通市值', '总市值', '换手率', '涨速', '是否新高', '量比', '涨停统计', '入选理由', '所属行业']

    return pd.DataFrame(rows, columns=columns)