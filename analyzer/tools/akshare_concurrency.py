import asyncio
import time
from datetime import datetime

import pandas as pd
import concurrent.futures

# 假设的utils模块，实际使用需要确保可用性
# from utils.price import get_market_by_symbol
import akshare as ak
from tqdm import tqdm

DEFAULT_CONCURRENCY = 200
pd.options.mode.chained_assignment = None  # 禁用 SettingWithCopyWarning


def get_market_by_symbol(symbol):
    """模拟函数，实际使用时替换为真实实现"""
    return symbol[:2].lower()


def _exec_task(key, params):
    """同步任务执行函数"""
    print(f'{"-" * 10}开始执行任务: {key}, 参数: {params}')
    task_name = params['task_name']
    sleep_interval = params.get('sleep_interval', 0)
    task_params = params.get('task_params', {})
    start_date = params.get('start_date', None)
    end_date = params.get('end_date', None)
    dt_format = params.get('dt_format', '%Y%m%d')

    # 参数替换处理
    processed_params = {
        k: str(v).replace('${key}', str(key))
        .replace('${now}', datetime.now().strftime(dt_format))
        .replace('${start_date}', datetime.strftime(start_date, dt_format) if start_date else '')
        for k, v in task_params.items()
    }

    # 单独处理 end_date 参数
    if end_date:
        processed_params['end_date'] = datetime.strftime(end_date, dt_format)

    # 如果包含market参数则获取市场信息
    if 'market' in processed_params:
        market = get_market_by_symbol(key)
        if not market:
            print(f'获取 {key} 的市场信息失败，跳过')
            return pd.DataFrame()
        processed_params['market'] = market

    df_result = None
    retry_times = 3

    print('准备完毕, 开始执行任务...')
    for attempt in range(retry_times):
        try:
            # 使用动态方法调用
            df_result = getattr(ak, task_name)(**processed_params)
            if df_result.isna().all().all():
                df_result = None
            break  # 成功则退出循环
        except Exception as e:
            if attempt < retry_times - 1:
                print(f'{"-" * 10}尝试 {attempt + 1} 失败，key {key}，正在重试...')
            else:
                print(f'{"*" * 10}尝试 {attempt + 1} 失败，key {key}，不再重试。错误：{e}')
                return pd.DataFrame()

    print(f'{"-" * 10}任务 {key} 执行完成')

    # 使用正确的time.sleep而不是asyncio.sleep（因为在非异步环境）
    if sleep_interval > 0:
        time.sleep(sleep_interval)
        print(f'{"-" * 10}休眠 {sleep_interval} 秒以规避限流...')

    if df_result is not None and not df_result.empty:
        df_result['index'] = key
        df_result.set_index('index', inplace=True)

    return df_result


async def exec_tasks(task_data, batch_size, params, callback=None):
    """异步执行任务主函数"""
    concurrency = min(batch_size, DEFAULT_CONCURRENCY)
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        start_time = time.time()
        await _exec_batches(task_data, batch_size, executor, params, callback)
        print(f"总耗时: {time.time() - start_time:.2f}s")


async def _exec_batches(tasks, batch_size, executor, params, callback=None):
    """分批执行任务"""
    with tqdm(total=len(tasks), desc="批量处理中") as pbar:
        for i in range(0, len(tasks), batch_size):
            batch = tasks[i:i + batch_size]
            start_time = time.time()

            batch_result = await asyncio.gather(*[
                _process_task(task, params, executor)
                for task in batch
            ])

            # 过滤无效结果
            batch_result = [result for result in batch_result
                            if result is not None and not result.empty]

            print(f"[批次 {i}] 耗时: {time.time() - start_time:.2f}s")

            if callback:
                callback(batch_result)

            pbar.update(len(batch))


async def _process_task(task, params, executor, timeout=5, retry_times=3):
    """修复后的任务处理函数，关键修复点"""
    loop = asyncio.get_event_loop()
    for attempt in range(retry_times):
        future = loop.run_in_executor(executor, _exec_task, task, params)
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            future.cancel()
            if attempt < retry_times - 1:
                print(f"任务 {task} 超时，第 {attempt + 1} 次重试...")
            else:
                print(f"任务 {task} 超时，已达到最大重试次数 {retry_times}，放弃任务")
                return None
        except Exception as e:
            print(f"任务 {task} 执行失败，错误: {e}")
            return None


# 测试函数
async def test_executor():
    tasks = [f"sz{i:06d}" for i in range(1, 101)]  # 生成100个测试任务
    params = {
        'task_name': 'stock_zh_a_spot',
        'task_params': {'symbol': '${key}'}
    }

    print("开始执行测试任务...")
    await exec_tasks(tasks, 20, params)
    print("测试任务执行完成!")


if __name__ == '__main__':
    # 直接运行测试
    asyncio.run(test_executor())
