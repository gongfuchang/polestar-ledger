import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from analyzer.shape.base import ShapeDetector
from sync.query import AkshareQuery


class CupHandleDetector(ShapeDetector):
    """杯柄形态检测（U形底+小幅回调突破）"""

    def __init__(self, data, cup_depth_ratio=0.3, handle_depth_ratio=0.15, min_cup_duration=20):
        """
        cup_depth_ratio: U形最小深度(价格跌幅比例)
        handle_depth_ratio: 柄部回调最大比例
        min_cup_duration: U形形成最短时间(K线数量)
        """
        super().__init__(data)
        self.cup_depth_ratio = cup_depth_ratio
        self.handle_depth_ratio = handle_depth_ratio
        self.min_cup_duration = min_cup_duration

    def detect(self):
        low = self.data.low
        high = self.data.high
        signals = self.signals

        for i in range(len(self.data) - self.min_cup_duration - 10):
            # 寻找U形杯底
            cup_left = i
            cup_right = i + self.min_cup_duration

            # 验证U形对称性
            left_depth = (high.iloc[cup_left] - low.min()) / high.iloc[cup_left]
            right_depth = (high.iloc[cup_right] - low.min()) / high.iloc[cup_right]
            if not (abs(left_depth - right_depth) < 0.1 and
                    left_depth > self.cup_depth_ratio):
                continue

            # 寻找杯柄区
            handle_start = cup_right
            handle_end = cup_right + 10
            handle_low = low.iloc[handle_start:handle_end].min()
            handle_high = high.iloc[handle_start:handle_end].max()

            # 验证柄部回调深度
            if ((handle_high - handle_low) / (high.iloc[cup_left] - low.min()) >
                    self.handle_depth_ratio):
                continue

            # 突破信号
            for j in range(handle_end, min(handle_end + 10, len(self.data))):
                if high.iloc[j] > handle_high:
                    signals.iloc[j] = 1
                    break

        return signals

    def _get_desc(self):
        return f"杯柄形态(深度≥{self.cup_depth_ratio * 100:.0f}%, 回调≤{self.handle_depth_ratio * 100:.0f}%)"


class WBottomDetector(ShapeDetector):
    """W底形态检测（双底+颈线突破）"""

    def __init__(self, data, max_distance=30, min_depth_ratio=0.15, min_ratio=0.9, valley_window=5):
        """
        max_distance: 两底最大距离(K线根数)
        min_depth_ratio: 底部最小深度(比例)
        min_ratio: 两底价格最低比例
        valley_window: 底部检测窗口
        """
        super().__init__(data)
        self.max_distance = max_distance
        self.min_depth_ratio = min_depth_ratio
        self.min_ratio = min_ratio
        self.valley_window = valley_window

    def detect(self):
        # 寻找局部低点
        valleys = self._find_valley_points()
        low = self.data.low
        high = self.data.high
        signals = self.signals

        for i in range(len(valleys) - 2):
            left = valleys[i]
            mid = valleys[i + 1]
            right = valleys[i + 2]

            # 验证价格比例
            if (low.iloc[right] / low.iloc[left] < self.min_ratio or
                    low.iloc[right] / low.iloc[left] > 1 / self.min_ratio):
                continue

            # 验证距离和时间结构
            time_cond = ((mid - left < self.max_distance) and
                         (right - mid < self.max_distance))
            if not time_cond:
                continue

            # 验证深度比例
            left_depth = (high.iloc[left] - low.iloc[left]) / high.iloc[left]
            right_depth = (high.iloc[right] - low.iloc[right]) / high.iloc[right]
            if (left_depth < self.min_depth_ratio or
                    right_depth < self.min_depth_ratio):
                continue

            # 确认颈线突破
            neckline = high.iloc[mid]
            for j in range(right, min(right + 20, len(self.data))):
                if high.iloc[j] > neckline:
                    signals[j] = 1
                    break

        return signals

    def _find_valley_points(self):
        """识别局部低点"""
        low = self.data.low
        valleys = []

        for i in range(self.valley_window, len(low) - self.valley_window):
            left_range = low.iloc[i - self.valley_window:i]
            right_range = low.iloc[i + 1:i + self.valley_window + 1]

            if (low.iloc[i] < min(left_range) and
                    low.iloc[i] < min(right_range)):
                valleys.append(i)

        return valleys

    def _get_desc(self):
        return f"W底形态(距离≤{self.max_distance}根, 深度≥{self.min_depth_ratio * 100:.0f}%)"


class HeadShouldersDetector(ShapeDetector):
    """头肩顶形态检测（左肩-头-右肩）"""

    def __init__(self, data, shoulder_window=7, head_shoulder_ratio=1.1, neckline_break_threshold=0.98):
        """
        shoulder_window: 肩部检测窗口
        head_shoulder_ratio: 头肩高度最小比例
        neckline_break_threshold: 颈线突破阈值
        """
        super().__init__(data)
        self.shoulder_window = shoulder_window
        self.head_shoulder_ratio = head_shoulder_ratio
        self.neckline_break_threshold = neckline_break_threshold

    def detect(self):
        high = self.data.high
        low = self.data.low
        close = self.data.close
        signals = self.signals

        peaks = self._find_peaks()

        for i in range(len(peaks) - 3):
            # 识别三个峰：左肩、头、右肩
            left_shoulder = peaks[i]
            head = peaks[i + 1]
            right_shoulder = peaks[i + 2]

            # 验证高度关系
            if (high.iloc[head] < high.iloc[left_shoulder] * self.head_shoulder_ratio or
                    high.iloc[right_shoulder] > high.iloc[head] * 0.95 or
                    high.iloc[right_shoulder] > high.iloc[left_shoulder] * 1.05):
                continue

            # 寻找颈线
            left_valley = self._find_valley(left_shoulder, head)
            right_valley = self._find_valley(head, right_shoulder)

            # 计算颈线斜率
            neckline = self._calculate_neckline(left_valley, right_valley)

            # 检测颈线突破
            for j in range(right_shoulder, min(right_shoulder + 20, len(self.data))):
                if close.iloc[j] < neckline.iloc[j] * self.neckline_break_threshold:
                    signals.iloc[j] = 1
                    break

        return signals

    def _find_peaks(self):
        """寻找局部高点"""
        high = self.data.high
        peaks = []

        for i in range(self.shoulder_window, len(high) - self.shoulder_window):
            if (high.iloc[i] > max(high.iloc[i - self.shoulder_window:i]) and
                    high.iloc[i] > max(high.iloc[i + 1:i + self.shoulder_window + 1])):
                peaks.append(i)

        return peaks

    def _find_valley(self, start, end):
        """寻找两个高点之间的低点"""
        return self.data.low[start:end].idxmin()

    def _calculate_neckline(self, valley1_idx, valley2_idx):
        """计算颈线斜率"""
        valley1 = self.data.low[valley1_idx]
        valley2 = self.data.low[valley2_idx]

        # Convert indices to integers using .get_loc()
        valley1_idx = self.data.index.get_loc(valley1_idx)
        valley2_idx = self.data.index.get_loc(valley2_idx)

        # 计算斜率
        slope = (valley2 - valley1) / (valley2_idx - valley1_idx)

        # 创建颈线
        neckline = pd.Series(index=self.data.index)
        for i in range(valley1_idx, len(self.data)):
            x = i - valley1_idx
            neckline.iloc[i] = valley1 + slope * x

        return neckline

    def _get_desc(self):
        return f"头肩顶形态(头肩差≥{self.head_shoulder_ratio * 100 - 100:.0f}%)"


def detect_all(symbol, querier, should_plot) -> (int, int, int):
    # print(f"获取[{symbol}]数据...")
    stock_data = querier.fetch_sina_stock_data(start="20250301", symbol=symbol)
    stock_data.columns = ["date", "open", "high", "low", "close", "turn_over", "volume", "amount", "symbol"]
    stock_data.set_index("date", inplace=True)
    # 形态检测测试
    # print("杯柄形态检测中...")
    cup_detector = CupHandleDetector(stock_data)
    cup_signals = cup_detector.detect()
    print(f"检测到{cup_signals.sum()}个杯柄信号")
    if should_plot and cup_signals.sum() > 0:
        cup_detector.plot(max_days=-1)
        plt.show()

    # print("\nW底形态检测中...")
    w_detector = WBottomDetector(stock_data)
    w_signals = w_detector.detect()
    print(f"检测到{w_signals.sum()}个W底信号")
    if should_plot and w_signals.sum() > 0:
        w_detector.plot()
        plt.show()

    # print("\n头肩顶形态检测中...")
    hs_detector = HeadShouldersDetector(stock_data)
    hs_signals = hs_detector.detect()
    print(f"检测到{hs_signals.sum()}个头肩顶信号")
    if should_plot and hs_signals.sum() > 0:
        hs_detector.plot()
        plt.show()

    return cup_signals.sum(), w_signals.sum(), hs_signals.sum()

if __name__ == "__main__":
    # 测试数据生成（100根K线）
    # 获取测试数据
    querier = AkshareQuery()
    df = querier.fetch_sina_stock_data(start="20220101", end="20250718")
    stock_counts = df.groupby('股票代码').size()
    symbols = stock_counts[stock_counts > 1].index.tolist()
    symbols = symbols[:100]
    # symbols = ['002171', '002162', '002163', '002164', '002165', '002218']
    # symbols = ['000525']
    shape_df = pd.DataFrame(columns=["Symbol", "CupHandles", "WBottoms", "HeadShoulders"])
    for symbol in symbols:
        print(f'{"*" * 10}开始检测形态: {symbol}')
        c1, c2, c3 = detect_all(symbol, querier=querier, should_plot=False)
        new_row = pd.DataFrame({
            "Symbol": [symbol],
            "CupHandles": [c1],
            "WBottoms": [c2],
            "HeadShoulders": [c3]
        })
        shape_df = pd.concat([shape_df, new_row], ignore_index=True)

    print(shape_df)





