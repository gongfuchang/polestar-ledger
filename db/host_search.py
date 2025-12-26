import pandas as pd
from decimal import Decimal


def insert_batch_data(conn, data):
    """
    Insert batch data into hot_search table
    :param conn: Database connection
    :param data: List of tuples containing the data to be inserted
    """
    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO hot_search (trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, data)
        conn.commit()


def get_history_data(conn, start_date=None, end_date=None, code=None):
    """
    Get historical data for specific codes or all codes if code is None,
    with optional date range filtering
    :param conn: Database connection
    :param start_date: Start date for the date range
    :param end_date: End date for the date range
    :param code: A single code or a list of codes
    :return: DataFrame with the historical data
    """
    with conn.cursor() as cur:
        if start_date and end_date:
            if code:
                if isinstance(code, list):
                    cur.execute("""
                        SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                        FROM hot_search
                        WHERE trade_date BETWEEN %s AND %s AND code IN %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, tuple(code)))
                else:
                    cur.execute("""
                        SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                        FROM hot_search
                        WHERE trade_date BETWEEN %s AND %s AND code = %s
                        ORDER BY trade_date, code
                        """, (start_date, end_date, code))
            else:
                cur.execute("""
                    SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                    FROM hot_search
                    WHERE trade_date BETWEEN %s AND %s
                    ORDER BY trade_date, code
                    """, (start_date, end_date))
        elif code:
            if isinstance(code, list):
                cur.execute("""
                    SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                    FROM hot_search
                    WHERE code IN %s
                    ORDER BY trade_date, code
                    """, (tuple(code),))
            else:
                cur.execute("""
                    SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                    FROM hot_search
                    WHERE code = %s
                    ORDER BY trade_date, code
                    """, (code,))
        else:
            cur.execute("""
                SELECT trade_date, code, stock_name, change_rate, sector_name, market_code, current_price, market_abbr, rank_change, market
                FROM hot_search
                ORDER BY trade_date, code
                """)
        rows = cur.fetchall()

    # Convert decimal to float
    rows = [[float(x) if isinstance(x, Decimal) else x for x in row] for row in rows]

    # Convert column names to Chinese
    columns = ['交易日期', '代码', '股票名称', '涨跌幅', '所属板块名称', '市场代码', '现价', '市场缩写', '排名变化',
               '市场']

    return pd.DataFrame(rows, columns=columns)
