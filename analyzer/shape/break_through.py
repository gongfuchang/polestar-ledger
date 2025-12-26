import akshare as ak
import talib
import pandas as pd

pd.options.mode.chained_assignment = None  # default='warn'
from analyzer.shape.base import BreakoutDetector
from sync.query import AkshareQuery


class LowBreakoutDetector(BreakoutDetector):
    """低位超跌突破检测器（优化版）"""

    def detect(self):
        """检测低位超跌突破形态"""
        close = self.data['close']
        low = self.data['low']
        high = self.data['high']
        volume = self.data['volume']

        # 1. 判断超跌状态：使用RSI(14)识别超卖区域
        rsi = talib.RSI(close, timeperiod=14)
        oversold = rsi < 30  # 超卖阈值设为30

        # 2. 调整突破标准：使用10日高点作为阻力位（更符合反弹初期特征）
        resistance = talib.MAX(high, timeperiod=10)  # 改为10日最高点
        # 基本突破条件：收盘价突破阻力位
        breakout = close > resistance.shift(1)

        # 3. 增加有效突破确认
        # 3.1 突破幅度过滤：要求突破幅度超过阻力位的3%
        breakout_magnitude = close > resistance.shift(1) * 1.03
        # 3.2 持续时间过滤：要求连续2日收盘价站稳在阻力位上方
        breakout_confirmed = breakout.rolling(window=2).apply(lambda x: all(x))

        # 综合突破条件：基本突破 + 幅度确认 + 持续时间确认
        valid_breakout = breakout | (breakout_magnitude & breakout_confirmed)
        # valid_breakout = breakout & breakout_confirmed
        # valid_breakout = breakout_magnitude
        # valid_breakout = breakout & breakout_magnitude & breakout_confirmed

        # 4. 成交量验证：突破日成交量是前5日均量的1.5倍
        vol_ma = talib.MA(volume, timeperiod=5)
        vol_confirmation = volume > vol_ma.shift(1) * 1.5

        # 5. 分阶段检测逻辑：先识别超卖区域，然后在3日内观察突破
        for i in range(20, len(self.data)):
            # 第一步：检测超卖日
            if oversold.iloc[i]:
                # 第二步：在超卖后的5个交易日内，检查是否出现有效突破
                for j in range(i + 1, min(i + 4, len(self.data))):  # 后续3日内
                    if valid_breakout.iloc[j] and vol_confirmation.iloc[j]:
                        self.signals.iloc[j] = 1  # 在突破日产生信号
                        break  # 避免同一超卖信号多次触发

        return self.signals

    @property
    def num_subplots(self):
        """子图数量（主图+RSI）"""
        return 3

    def _append_indicators(self, sub_axs, plot_data):
        """附加RSI指标"""
        append_rsi(sub_axs[0], plot_data)

    def _get_desc(self):
        """获取形态描述"""
        return "优化版低位超跌突破：RSI超卖后5日内出现有效突破（10日高点 || 幅度3%+2日确认）+成交量确认"


class MidBreakoutDetector(BreakoutDetector):
    """中位趋势突破检测器"""

    def detect(self):
        """检测中位趋势突破形态"""
        high = self.data['high']
        low = self.data['low']
        close = self.data['close']

        # 1. 识别震荡区间 (布林带收窄)
        upper, middle, lower = talib.BBANDS(close, timeperiod=20)
        # 计算布林带带宽
        band_width = (upper - lower) / middle
        # 带宽小于10%表明震荡区间
        narrow_band = band_width < 0.1

        # 2. 判断突破信号
        # 突破上轨为向上突破信号
        upper_breakout = close > upper.shift(1)
        # 突破下轨为向下突破信号
        lower_breakout = close < lower.shift(1)

        # 3. MACD确认趋势
        macd, macd_signal, _ = talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
        # MACD在0轴上方为多头市场
        macd_bullish = (macd > 0) & (macd_signal > 0)
        # MACD在0轴下方为空头市场
        macd_bearish = (macd < 0) & (macd_signal < 0)

        for i in range(1, len(self.data)):
            if narrow_band.iloc[i - 1]:
                if upper_breakout.iloc[i] and macd_bullish.iloc[i]:
                    self.signals.iloc[i] = 1  # 买入信号
                elif lower_breakout.iloc[i] and macd_bearish.iloc[i]:
                    self.signals.iloc[i] = -1  # 卖出信号

        return self.signals

    @property
    def num_subplots(self):
        """子图数量（主图+MACD）"""
        return 4

    def _append_indicators(self, sub_axs, plot_data):
        """附加布林带和MACD指标"""
        append_bollinger(sub_axs[0], plot_data)
        append_macd(sub_axs[1], plot_data)

    def _get_desc(self):
        """获取形态描述"""
        return "中位趋势突破：布林带收窄+价格突破上轨/下轨+MACD确认趋势"


class HighBreakoutDetector(BreakoutDetector):
    """高位加速突破检测器"""

    def detect(self):
        """检测高位加速突破形态"""
        close = self.data['close']
        high = self.data['high']

        # 1. 判断高位状态
        # 计算120日新高
        long_high = talib.MAX(high, timeperiod=120)
        near_high = (close / long_high) > 0.95  # 当前价在历史高点的95%以上

        # 2. 判断加速趋势
        # 使用ADX(14)判断趋势强度
        adx = talib.ADX(self.data['high'], self.data['low'], close, timeperiod=14)
        strong_trend = adx > 25  # ADX大于25表示强趋势

        # 3. 判断突破信号
        # 计算短期通道 (10日最高价)
        short_channel = talib.MAX(high, timeperiod=10)
        breakout = close > short_channel.shift(1)

        # 4. 巨量确认 (突破日成交量是前10日均量的2倍)
        vol_ma = talib.MA(self.data['volume'], timeperiod=10)
        huge_volume = self.data['volume'] > vol_ma.shift(1) * 2

        for i in range(20, len(self.data)):
            if near_high.iloc[i] and strong_trend.iloc[i] and breakout.iloc[i] and huge_volume.iloc[i]:
                self.signals.iloc[i] = 1  # 买入信号 (高风险)

        return self.signals

    @property
    def num_subplots(self):
        """子图数量（主图+ADX）"""
        return 3

    def _append_indicators(self, sub_axs, plot_data):
        """附加ADX指标"""
        append_adx(sub_axs[0], plot_data)

    def _get_desc(self):
        """获取形态描述"""
        return "高位加速突破：价格接近120日高点+ADX强趋势+价格突破短期通道+巨量确认"


def append_rsi(ax, plot_data):
    plot_data['RSI'] = pd.Series(0, index=plot_data.index)
    delta = plot_data['close'].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(window=14).mean()
    avg_loss = loss.rolling(window=14).mean()
    rs = avg_gain / avg_loss
    plot_data['RSI'] = 100 - (100 / (1 + rs))
    ax.plot(plot_data.index, plot_data['RSI'], label='RSI(14)', color='brown', linewidth=1)
    ax.axhline(70, color='red', linestyle='--', linewidth=0.8)
    ax.axhline(30, color='green', linestyle='--', linewidth=0.8)
    ax.set_ylabel('RSI', fontsize=12)
    ax.set_ylim(0, 100)
    ax.legend(loc='upper left')
    ax.tick_params(axis='y', colors='brown')
    ax.tick_params(axis='x', which='both', bottom=False, top=False)
    ax.set_yticks([0, 30, 50, 70, 100])
    ax.set_yticklabels(['0', '30', '50', '70', '100'])


def append_macd(ax, plot_data):
    # 计算 MACD 指标
    macd, macd_signal, macd_hist = talib.MACD(plot_data['close'], fastperiod=12, slowperiod=26, signalperiod=9)
    plot_data['MACD'] = macd
    plot_data['MACD_Signal'] = macd_signal
    plot_data['MACD_Hist'] = macd_hist

    # 绘制 MACD 图表
    ax.plot(plot_data.index, plot_data['MACD'], label='MACD', color='blue', linewidth=1)
    ax.plot(plot_data.index, plot_data['MACD_Signal'], label='Signal', color='orange', linewidth=1)
    ax.bar(plot_data.index, plot_data['MACD_Hist'], label='Hist', color='gray', alpha=0.5)

    # 设置 MACD 图表属性
    ax.set_ylabel('MACD', fontsize=12)
    ax.legend(loc='upper left')
    ax.tick_params(axis='y', colors='blue')
    ax.tick_params(axis='x', which='both', bottom=False, top=False)


def append_bollinger(ax, plot_data):
    upper, middle, lower = talib.BBANDS(plot_data['close'], timeperiod=20)
    plot_data['BB_Upper'] = upper
    plot_data['BB_Middle'] = middle
    plot_data['BB_Lower'] = lower
    ax.plot(plot_data.index, plot_data['BB_Upper'], label='BB Upper', color='green', linewidth=1)
    ax.plot(plot_data.index, plot_data['BB_Middle'], label='BB Middle', color='red', linewidth=1)
    ax.plot(plot_data.index, plot_data['BB_Lower'], label='BB Lower', color='green', linewidth=1)
    ax.legend(loc='upper left')


def append_adx(ax, plot_data):
    adx = talib.ADX(plot_data['high'], plot_data['low'], plot_data['close'], timeperiod=14)
    plot_data['ADX'] = adx
    ax.plot(plot_data.index, plot_data['ADX'], label='ADX(14)', color='purple', linewidth=1)
    ax.axhline(25, color='red', linestyle='--', linewidth=0.8)
    ax.set_ylabel('ADX', fontsize=12)
    ax.legend(loc='upper left')
    ax.tick_params(axis='y', colors='purple')
    ax.tick_params(axis='x', which='both', bottom=False, top=False)
    ax.set_yticks([0, 25, 50])
    ax.set_yticklabels(['0', '25', '50'])


def get_a_stock_data(stock_code="sh600000", start_date="20240101", end_date="20231231"):
    """获取A股历史数据"""
    df = ak.stock_zh_a_hist(
        symbol=stock_code,
        period="daily",
        start_date=start_date,
        end_date=end_date,
        adjust="qfq"  # 前复权
    )
    df = df[["日期", "开盘", "收盘", "最高", "最低", "成交量"]]
    df.columns = ["date", "open", "close", "high", "low", "volume"]
    df["date"] = pd.to_datetime(df["date"])
    df.set_index("date", inplace=True)
    return df
