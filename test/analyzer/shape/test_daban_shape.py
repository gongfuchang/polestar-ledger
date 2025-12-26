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

    @patch('analyzer.daban_shape.ta.RSI')
    @patch('analyzer.daban_shape.ta.MA')
    @patch('analyzer.daban_shape.ta.BBANDS')
    @patch('analyzer.daban_shape.ta.MACD')
    def test_calculate_indicators(self, mock_macd, mock_bbands, mock_ma, mock_rsi):
        # Mock data
        df = pd.DataFrame({
            '收盘': [10, 11, 12, 13, 14]
        })

        # Mock TA-Lib functions
        mock_rsi.return_value = [30, 40, 50, 60, 70]
        mock_ma.side_effect = lambda x, timeperiod: [10, 11, 12, 13, 14]
        mock_bbands.return_value = ([15, 16, 17, 18, 19], [10, 11, 12, 13, 14], [5, 6, 7, 8, 9])
        mock_macd.return_value = ([1, 2, 3, 4, 5], [0.5, 1, 1.5, 2, 2.5], [0.1, 0.2, 0.3, 0.4, 0.5])

        # Call the method
        self.analyzer.calculate_indicators(df)

        # Assertions
        self.assertIn('RSI', df.columns)
        self.assertIn('MA20', df.columns)
        self.assertIn('BB_upper', df.columns)
        self.assertIn('MACD', df.columns)

    def test_detect_low_breakout(self):
        # Mock indicator cache
        df = pd.DataFrame({
            'RSI': [20, 25, 35],
            '收盘': [10, 12, 15],
            'MA20': [11, 11, 11]
        })
        self.analyzer.indicator_cache = df

        # Call the method
        result = self.analyzer.detect_low_breakout()

        # Assertions
        self.assertTrue(result.iloc[1])
        self.assertFalse(result.iloc[0])
        self.assertFalse(result.iloc[2])

    def test_detect_mid_breakout(self):
        # Mock indicator cache
        df = pd.DataFrame({
            '收盘': [10, 12, 15],
            'BB_upper': [11, 11, 11],
            '收盘_pct_change': [0.01, 0.01, 0.01]
        })
        df['收盘'].pct_change = MagicMock(return_value=df['收盘_pct_change'])
        self.analyzer.indicator_cache = df

        # Call the method
        result = self.analyzer.detect_mid_breakout()

        # Assertions
        self.assertTrue(result.iloc[2])
        self.assertFalse(result.iloc[0])
        self.assertFalse(result.iloc[1])

    def test_detect_high_breakout(self):
        # Mock indicator cache
        df = pd.DataFrame({
            '收盘': [10, 12, 15],
            'high': [10, 12, 15],
            'MACD_hist': [0.1, 0.2, 0.3]
        })
        self.analyzer.indicator_cache = df

        # Call the method
        result = self.analyzer.detect_high_breakout()

        # Assertions
        self.assertTrue(result.iloc[2])
        self.assertFalse(result.iloc[0])
        self.assertFalse(result.iloc[1])

    def test_find_pattern_w(self):
        # Mock indicator cache
        df = pd.DataFrame({
            'low': [10, 8, 10, 8, 10],
            'high': [12, 11, 12, 11, 12],
            '收盘': [10, 9, 11, 12, 13]
        })
        df.index = pd.date_range('2023-01-01', periods=5)
        self.analyzer.indicator_cache = df

        # Call the method
        result = self.analyzer.find_pattern_w()

        # Assertions
        self.assertTrue(result.any())

    def test_find_pattern_m(self):
        # Mock indicator cache
        df = pd.DataFrame({
            'high': [12, 14, 12, 14, 12],
            'low': [10, 11, 10, 11, 10],
            '收盘': [12, 13, 11, 10, 9]
        })
        df.index = pd.date_range('2023-01-01', periods=5)
        self.analyzer.indicator_cache = df

        # Call the method
        result = self.analyzer.find_pattern_m()

        # Assertions
        self.assertTrue(result.any())


if __name__ == '__main__':
    unittest.main()