from datetime import datetime, timedelta
import asyncio


def cal_current_5m_time_pair(query_date: datetime = None) -> tuple[str, str]:
    # 获取当前时间
    if query_date is None:
        query_date = datetime.now()

    # 如果当前时间大于 15:00，返回 ("1500", "1455")
    if query_date.hour >= 15:
        return "1455", "1500"
    elif query_date.hour < 9 or (query_date.hour == 9 and query_date.minute < 30):
        return "0925", "0930"
    else:
        # 当前时间的前 5 分钟
        current_5m_time = query_date - timedelta(minutes=query_date.minute % 5)
        previous_5m_time = current_5m_time - timedelta(minutes=5)

        # 格式化为 HHMM 字符串
        current_5m_time_str = current_5m_time.time().strftime("%H%M")
        previous_5m_time_str = previous_5m_time.time().strftime("%H%M")

        return previous_5m_time_str, current_5m_time_str


async def retry_request(func, max_retries=3, *args, **kwargs):
    """重试机制"""
    for attempt in range(max_retries):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            print(f"尝试第 {attempt + 1} 次失败: {e}")
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(1)
