from functools import lru_cache, wraps
from datetime import datetime


def cache_with_expiry(func):
    cache_date = datetime.now().date()

    @wraps(func)
    def wrapper(*args, **kwargs):
        nonlocal cache_date
        current_date = datetime.now().date()
        if current_date != cache_date:
            func.cache_clear()
            cache_date = current_date
        return func(*args, **kwargs)

    return wrapper
