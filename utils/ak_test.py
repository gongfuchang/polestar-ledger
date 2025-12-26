import asyncio
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

import akshare as ak

async def fetch_data(symbol, trade_date):
    date_str = trade_date.strftime('%Y%m%d')
    start_time = time.time()
    loop = asyncio.get_event_loop()
    try:
        df = await loop.run_in_executor(None, ak.stock_zh_a_hist, symbol, "daily", date_str, date_str, "qfq")
        status = "success"
    except Exception as e:
        status = f"failed: {e}"
    end_time = time.time()
    return status, end_time - start_time

async def test_concurrent_requests(symbol, trade_date, num_requests):
    tasks = [fetch_data(symbol, trade_date) for _ in range(num_requests)]

    start_time = time.time()
    results = await asyncio.gather(*tasks)
    end_time = time.time()

    total_duration = end_time - start_time
    return results, total_duration

async def compare_concurrent_requests(symbol, trade_date):
    for num_requests in [1, 10, 30, 50, 100, 200]:
        results, total_duration = await test_concurrent_requests(symbol, trade_date, num_requests)
        print(f"\nNumber of concurrent requests: {num_requests}")
        durations = [duration for _, duration in results]
        print(f"Durations: {', '.join(f'{d:.3f}' for d in durations)} seconds")
        average_duration = sum(durations) / len(durations)
        print(f"Average duration: {average_duration:.3f} seconds")

        print(f"Total duration for {num_requests} requests: {total_duration:.3f} seconds")
        print(f"Average duration per request: {total_duration / num_requests:.3f} seconds")

if __name__ == '__main__':
    symbol = '000001'
    trade_date = datetime.strptime('2023-12-31', '%Y-%m-%d')
    asyncio.run(compare_concurrent_requests(symbol, trade_date))