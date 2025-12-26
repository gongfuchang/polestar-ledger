import unittest
import pandas as pd
from analyzer.shape.break_through import LowBreakoutDetector, MidBreakoutDetector, HighBreakoutDetector
from sync.query import AkshareQuery
import random


class TestBreakoutDetectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """在所有测试运行前执行一次，获取测试数据"""
        querier = AkshareQuery()
        symbol = '002171'
        start_date = "20250103"
        cls.stock_data = querier.fetch_sina_stock_data(start=start_date, symbol=symbol)
        cls.stock_data.columns = ["date", "open", "high", "low", "close", "turn_over", "volume", "amount", "symbol"]
        cls.stock_data.set_index("date", inplace=True)

        data = querier.fetch_sina_stock_data(start=start_date, end="20250104")
        symbols = data['股票代码'].unique().tolist()
        # 随机取出 100 只股票
        symbols = random.sample(symbols, min(100, len(symbols)))

        all_stock_data = querier.fetch_sina_stock_data(start=start_date, symbol=symbols)
        all_stock_data.columns = ["date", "open", "high", "low", "close", "turn_over", "volume", "amount", "symbol"]
        # 按 symbol 分组
        grouped = all_stock_data.groupby("symbol")
        # 将每个分组的数据存储到列表中
        cls.stock_list = [group for _, group in grouped]

        querier.close()

    def _plot_signals(self, detector):
        """辅助函数：绘制信号图"""
        # 如果多于1个以上信号，则只保留最后一个信号
        signals = detector.signals
        signal_count = (signals == 1).sum()
        data = detector.data
        if signal_count > 1:
            print(f"[{data.iloc[0]['symbol']}] 检测到{signal_count}个低位突破信号, 仅保留最后一个")
            last_signal_date = signals[signals == 1].index[-1]
            detector.signals = pd.Series(0, index=data.index)
            detector.signals[last_signal_date] = 1
        if signal_count > 0:
            print(f"[{data.iloc[0]['symbol']}] 检测到{signal_count}个低位突破信号")
            detector.plot()

    def test_low_breakout_detector(self):
        """测试低位超跌突破检测器"""
        for data in self.stock_list:
            if not data.empty:
                low_detector = LowBreakoutDetector(data)
                low_signals = low_detector.detect()
                low_count = (low_signals == 1).sum()
                self.assertGreaterEqual(low_count, 0)  # 确保信号数量非负
                self._plot_signals(low_detector)

    def test_mid_breakout_detector(self):
        """测试中位趋势突破检测器"""
        for data in self.stock_list:
            if not data.empty:
                mid_detector = MidBreakoutDetector(data)
                mid_signals = mid_detector.detect()
                mid_buy_count = (mid_signals == 1).sum()
                mid_sell_count = (mid_signals == -1).sum()
                self.assertGreaterEqual(mid_buy_count, 0)  # 确保买入信号数量非负
                self.assertGreaterEqual(mid_sell_count, 0)  # 确保卖出信号数量非负
                self._plot_signals(mid_detector)

    def test_high_breakout_detector(self):
        """测试高位加速突破检测器"""
        for data in self.stock_list:
            if not data.empty:
                high_detector = HighBreakoutDetector(data)
                high_signals = high_detector.detect()
                high_count = (high_signals == 1).sum()
                self.assertGreaterEqual(high_count, 0)  # 确保信号数量非负
                self._plot_signals(high_detector)

    def test_insufficient_data(self):
        """测试边界情况：数据不足"""
        small_data = self.stock_data.head(15)
        with self.assertRaises(ValueError):
            LowBreakoutDetector(small_data)


if __name__ == "__main__":
    unittest.main()
