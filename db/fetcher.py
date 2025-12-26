def upsert_trade_date(conn, rows_df, status_index):
    """Insert batch data into database"""
    with conn.cursor() as cur:
        trade_date = rows_df['日期'].iloc[0]
        # 插入 trades 表中的记录
        cur.execute(f"""
            INSERT INTO trades (trade_date, fetch_status)
            VALUES (%s, set_bit(B'00000000000000000000000000000000', %s, 1))
            ON CONFLICT (trade_date) DO UPDATE
            SET fetch_status = set_bit(trades.fetch_status, %s, 1)
            """, (trade_date, status_index, status_index))
        conn.commit()


def update_date_batch_completed(conn, trade_date, status_index):
    """Update batch completed status in database"""
    with conn.cursor() as cur:
        cur.execute(f"""
            UPDATE trades
            SET fetch_status = set_bit(fetch_status, %s, 1)
            WHERE trade_date = %s
            """, (status_index, trade_date))
        conn.commit()


def is_date_batch_completed(conn, date, status_index):
    """Check if stock data for a specific date is completed"""
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT COUNT(*)
            FROM trades
            WHERE trade_date = %s
            AND get_bit(fetch_status, %s) = 1
            """, (date, status_index))
        count = cur.fetchone()[0]
    return count > 0
