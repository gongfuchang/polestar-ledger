import asyncio
import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
from analyzer.daban_shape import BreakThroughShapeAnalyzer


class TestKShapeAnalyzer(unittest.TestCase):
    def setUp(self):
        self.params = {
            'rsi_period': 14,
            'ma_short': 20,
            'ma_long': 50,
            'bb_period': 20,
            'bb_dev': 2,
            'macd_fast': 12,
            'macd_slow': 26,
            'macd_signal': 9,
            'rsi_oversold': 30,
            'volatility_threshold': 0.02,
            'new_high_window': 50,
            'w_window': 20,
            'w_min_days': 10,
            'breakout_threshold': 0.05,
            'm_window': 20,
            'm_min_days': 10
        }
        self.analyzer = BreakThroughShapeAnalyzer(self.params)

    def test_shape_detect(self):
        # kdata_df = self.analyzer.fetch_stock_data('2025-03-31', '2025-04-18', '002648')
        kdata_df = self.analyzer.querier.fetch_sina_stock_data('2025-03-31', '2025-04-18', '430017')
        self.analyzer.calculate_indicators(kdata_df)
        is_low_breakout = self.analyzer.detect_low_breakout()
        self.assertTrue(is_low_breakout.any(), "Low breakout detection failed")


    def test_detect_shapes(self):
        kdata_df = asyncio.run(self.analyzer.detect_shapes('2025-01-01', '2025-04-25'))
        print(kdata_df)


if __name__ == '__main__':
    unittest.main()