import asyncio
from datetime import datetime

import pandas as pd
import talib as ta
from typing import Dict, Union

from sync.query import AkshareQuery


class BreakThroughShapeAnalyzer:
    def __init__(self, params: Dict):
        self.params = params
        self.indicator_cache = None
        self.querier = AkshareQuery()

    def close(self):
        self.querier.close()

    def fetch_stock_data(self, start: str, end: str, symbol: str = None) -> pd.DataFrame:
        """获取股票历史数据"""
        query = {
            "日期": {
                "$gte": datetime.strptime(start, '%Y-%m-%d'),
                "$lte": datetime.strptime(end, '%Y-%m-%d'),
            }
        }
        if symbol:
            query["symbol"] = symbol

        df = self.querier.query("stock_price", query)
        if df.empty:
            return df
        return df[
            ['日期', '开盘', '最高', '最低', '收盘', '振幅', '涨跌幅', '涨跌额', '换手率', '成交量', '成交额', '股票代码']]

    def calculate_indicators(self, df: pd.DataFrame) -> None:
        """计算技术指标并缓存"""
        # RSI
        df['RSI'] = ta.RSI(df['收盘'], timeperiod=self.params['rsi_period'])

        # 均线
        df['MA20'] = ta.MA(df['收盘'], timeperiod=self.params['ma_short'])
        df['MA50'] = ta.MA(df['收盘'], timeperiod=self.params['ma_long'])

        # 布林带
        df['BB_upper'], df['BB_mid'], df['BB_lower'] = ta.BBANDS(
            df['收盘'],
            timeperiod=self.params['bb_period'],
            nbdevup=self.params['bb_dev'],
            nbdevdn=self.params['bb_dev']
        )

        # MACD
        df['MACD'], df['MACD_signal'], df['MACD_hist'] = ta.MACD(
            df['收盘'],
            fastperiod=self.params['macd_fast'],
            slowperiod=self.params['macd_slow'],
            signalperiod=self.params['macd_signal']
        )

        self.indicator_cache = df

    def detect_low_breakout(self) -> pd.Series:
        """低位超跌突破检测"""
        if self.indicator_cache is None:
            raise ValueError("Indicators not calculated. Call calculate_indicators first.")
        df = self.indicator_cache
        return (
                (df['RSI'] < self.params['rsi_oversold']) &
                (df['收盘'] > df['MA20']) &
                (df['收盘'].shift(1) <= df['MA20'].shift(1))
        )

    def detect_mid_breakout(self) -> pd.Series:
        """中位趋势突破检测"""
        if self.indicator_cache is None:
            raise ValueError("Indicators not calculated. Call calculate_indicators first.")
        df = self.indicator_cache
        return (
                (df['收盘'] > df['BB_upper']) &
                (df['收盘'].shift(1) <= df['BB_upper'].shift(1)) &
                (df['收盘'].pct_change().abs().rolling(10).mean() < self.params['volatility_threshold'])
        )

    def detect_high_breakout(self) -> pd.Series:
        """高位加速突破检测"""
        if self.indicator_cache is None:
            raise ValueError("Indicators not calculated. Call calculate_indicators first.")
        df = self.indicator_cache
        new_high = df['收盘'] == df['最高'].rolling(self.params['new_high_window']).max()
        macd_accel = (df['MACD_hist'] > df['MACD_hist'].shift(1)) & (df['MACD_hist'].shift(1) > 0)
        return new_high & macd_accel

    def find_pattern_w(self) -> pd.Series:
        """W底形态检测"""
        if self.indicator_cache is None:
            raise ValueError("Indicators not calculated. Call calculate_indicators first.")
        df = self.indicator_cache
        roll_min = df['最低'].rolling(self.params['w_window'], center=True, min_periods=1).min()
        is_minima = (df['最低'] == roll_min)

        signals = pd.Series(False, index=df.index)
        minima_dates = df.index[is_minima]

        for i in range(2, len(minima_dates)):
            left = minima_dates[i - 2]
            right = minima_dates[i]
            if (right - left) < self.params['w_min_days']:
                continue

            neckline = df.loc[left:right, '最高'].max()
            breakout = df.loc[right:, '收盘'] > neckline * (1 + self.params['breakout_threshold'])
            if breakout.any():
                signals[breakout.idxmax()] = True
        return signals

    def find_pattern_m(self) -> pd.Series:
        """M头形态检测"""
        if self.indicator_cache is None:
            raise ValueError("Indicators not calculated. Call calculate_indicators first.")
        df = self.indicator_cache
        roll_max = df['最高'].rolling(self.params['m_window'], center=True, min_periods=1).max()
        is_maxima = (df['最高'] == roll_max)

        signals = pd.Series(False, index=df.index)
        maxima_dates = df.index[is_maxima]

        for i in range(2, len(maxima_dates)):
            left = maxima_dates[i - 2]
            right = maxima_dates[i]
            if (right - left) < self.params['m_min_days']:
                continue

            neckline = df.loc[left:right, '最低'].min()
            breakdown = df.loc[right:, '收盘'] < neckline * (1 - self.params['breakout_threshold'])
            if breakdown.any():
                signals[breakdown.idxmax()] = True
        return signals

    async def detect_shapes(self, start_date: str, end_date: str) -> pd.DataFrame:
        """异步检测突破形态"""
        all_df = self.querier.fetch_sina_stock_data(start_date, end_date, '002648')
        symbols = all_df['股票代码'].unique()

        semaphore = asyncio.Semaphore(20)  # 限制同时运行的任务数量
        tasks = []

        for symbol in symbols:
            symbol_df = all_df[all_df['股票代码'] == symbol]
            tasks.append(self._process_symbol(symbol, symbol_df, semaphore))

        results = await asyncio.gather(*tasks)

        # 合并结果
        final_result = []
        for result in results:
            final_result.extend(result)

        # 转换为 DataFrame
        df = pd.DataFrame(final_result)
        return df

    async def _process_symbol(self, symbol, df, semaphore: asyncio.Semaphore) -> list:
        """处理单个股票的形态检测"""
        async with semaphore:
            # 计算技术指标
            self.calculate_indicators(df)

            # 检测形态
            low_breakout = self.detect_low_breakout()
            mid_breakout = self.detect_mid_breakout()
            high_breakout = self.detect_high_breakout()
            w_pattern = self.find_pattern_w()
            m_pattern = self.find_pattern_m()

            # 汇总结果
            results = []
            dates = df['日期'].values
            for idx, is_breakout in low_breakout.items():
                if is_breakout:
                    results.append({'股票代码': symbol, '日期': dates[idx], '形态': '低位突破'})

            for idx, is_breakout in mid_breakout.items():
                if is_breakout:
                    results.append({'股票代码': symbol, '日期': dates[idx], '形态': '中位突破'})

            for idx, is_breakout in high_breakout.items():
                if is_breakout:
                    results.append({'股票代码': symbol, '日期': dates[idx], '形态': '高位突破'})

            for idx, is_pattern in w_pattern.items():
                if is_pattern:
                    results.append({'股票代码': symbol, '日期': dates[idx], '形态': 'W底形态'})

            for idx, is_pattern in m_pattern.items():
                if is_pattern:
                    results.append({'股票代码': symbol, '日期': dates[idx], '形态': 'M头形态'})

            return results
