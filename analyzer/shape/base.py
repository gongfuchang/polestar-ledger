from abc import ABC, abstractmethod

import pandas as pd

pd.options.mode.chained_assignment = None  # default='warn'
from matplotlib import pyplot as plt, dates as mdates
import matplotlib.pyplot as plt

# 设置全局中文字体（推荐黑体或微软雅黑）
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
# 解决负号显示为方块的问题
plt.rcParams['axes.unicode_minus'] = False


class ShapeDetector(ABC):
    def __init__(self, data: pd.DataFrame):
        self._validate_data(data)
        self.data = data
        self.signals = pd.Series(0, index=data.index)  # 存储检测结果

    def _validate_data(self, data):
        pass

    @abstractmethod
    def detect(self):
        """子类必须实现的检测逻辑"""
        pass

    @abstractmethod
    def _get_desc(self):
        """子类必须实现的形态描述"""
        pass

    @abstractmethod
    def _append_indicators(self, sub_axs, plot_data):
        """子类可选实现的附加指标绘制"""
        pass

    @property
    def num_subplots(self):
        """子图数量（主图+副图）"""
        return 2

    def plot(self, figsize=(14, 8), max_days=90, mas=None):
        """可视化结果（蜡烛图+交易量+信号标记）"""
        if self.signals is None:
            self.detect()

        # 创建双面板布局（价格+交易量）
        height_ratios = [3] + [1] * (self.num_subplots - 1)
        # 动态创建子图
        fig, axes = plt.subplots(
            self.num_subplots, 1,
            figsize=figsize,
            gridspec_kw={'height_ratios': height_ratios},
            sharex=True
        )
        plot_data = self.data
        signals = self.signals[self.signals != 0]
        # 按照 plot_data 进行裁剪
        signals = signals[signals.index.isin(plot_data.index)]
        # 如果只有一个买入点，则只展示买入点前后90天的数据
        if len(signals) == 1:
            signal_date = signals.index[0]
            signal_pos = plot_data.index.get_loc(signal_date)
            start_pos = max(0, signal_pos - max_days // 2)
            end_pos = min(len(plot_data), signal_pos + max_days // 2)
            plot_data = plot_data.iloc[start_pos:end_pos]
            signals = signals[signals.index.isin(plot_data.index)]
        # 只展示最近六个月的数据
        # if 0 < max_days < len(plot_data):
        #     plot_data = plot_data.iloc[-max_days:]

        # 绘制实体，实体宽度和数据大小成反比
        data_len = len(plot_data)
        # 计算比例因子：数据量越大，宽度越小（最小0.1，最大1）
        width_factor = max(0.1, min(1.0, 1.0 - (data_len / 1000)))
        body_width = 0.4 * width_factor  # 基础宽度比例

        # 1. 绘制蜡烛图（主图）
        ax1 = axes[0]
        for i in range(len(plot_data)):
            date = plot_data.index[i]
            open_price = plot_data['open'].iloc[i]
            close_price = plot_data['close'].iloc[i]
            high = plot_data['high'].iloc[i]
            low = plot_data['low'].iloc[i]

            # 判断涨跌颜色
            color = 'blue' if close_price < open_price else 'orange'

            # 绘制影线
            ax1.vlines(date, low, high, color=color, linewidth=1)

            ax1.vlines(date,
                       min(open_price, close_price),
                       max(open_price, close_price),
                       color=color,
                       linewidth=body_width * 10)  # 线宽控制实体宽度
        # 加上 MA
        if mas is None:
            mas = [5, 10, 20]
            self._append_mas(ax1, plot_data, mas)

        # 2. 标记信号点
        for date, signal in signals.items():
            price = plot_data.loc[date, 'close']
            if signal > 0:  # 买入信号
                ax1.scatter(date, price, color='lime', marker='^', s=150, zorder=10)
                ax1.text(date, price * 1.02, '买入',
                         ha='center', fontsize=10, color='lime')
            else:  # 卖出信号
                ax1.scatter(date, price, color='magenta', marker='v', s=150, zorder=10)
                ax1.text(date, price * 0.98, '卖出',
                         ha='center', fontsize=10, color='magenta')

        # 3. 绘制交易量（副图）
        ax2 = axes[1]
        for i in range(len(plot_data)):
            date = plot_data.index[i]
            volume = plot_data['volume'].iloc[i]
            # 根据涨跌使用不同颜色
            color = 'blue' if plot_data['close'].iloc[i] < plot_data['open'].iloc[i] else 'orange'
            ax2.bar(date, volume, color=color, width=0.8, alpha=0.7)

        # 4. 设置主图属性
        title = self._get_desc()
        title = title if title else type(self).__name__
        title = f"{plot_data.iloc[0]['symbol']}\n{title}"
        ax1.set_title(title, fontsize=16)
        ax1.set_ylabel('价格', fontsize=12)
        ax1.grid(True, alpha=0.3)

        # 5. 设置交易量图属性
        ax2.set_ylabel('交易量', fontsize=12)
        ax2.grid(True, alpha=0.3)

        # 6. 日期格式化（解决X轴显示问题）
        # ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))  # 格式化为年-月-日
        dates = pd.to_datetime(plot_data['date'])  # 转换为 datetime 类型
        # 在绘图时，设置 x 轴的刻度标签为实际日期
        ax1.set_xticks(plot_data.index)  # 使用数字索引作为位置
        ax1.set_xticklabels(dates.dt.strftime('%Y-%m-%d'), rotation=45)  # 显示日期标签

        # 7. 附加额外的指标
        self._append_indicators(axes[2:], plot_data)

        # 动态调整刻度密度（避免标签重叠）
        data_len = len(plot_data)
        interval = max(1, data_len // 15)  # 每15个数据点显示一个标签
        ax1.xaxis.set_major_locator(mdates.DayLocator(interval=interval))  # 按天间隔

        # 限制X轴范围
        ax1.set_xlim(plot_data.index[0], plot_data.index[-1])  # 仅显示实际数据范围

        # 旋转日期标签
        fig.autofmt_xdate(rotation=45)  # 倾斜45°防重叠

        plt.tight_layout()
        plt.show()

    def _append_mas(self, main_ax, plot_data, mas):
        """添加均线"""
        colors = ['black', 'green', 'red', 'cyan', 'magenta', 'yellow']
        if len(mas) > 6:
            mas = mas[:6]
        for i, ma in enumerate(mas):
            if ma == 5:
                plot_data['MA5'] = plot_data['close'].rolling(window=5).mean()
                main_ax.plot(plot_data.index, plot_data['MA5'], label='MA5', color=colors[i], linewidth=1)
            elif ma == 10:
                plot_data['MA10'] = plot_data['close'].rolling(window=10).mean()
                main_ax.plot(plot_data.index, plot_data['MA10'], label='MA10', color=colors[i], linewidth=1)
            elif ma == 20:
                plot_data['MA20'] = plot_data['close'].rolling(window=20).mean()
                main_ax.plot(plot_data.index, plot_data['MA20'], label='MA20', color=colors[i], linewidth=1)
            elif ma == 30:
                plot_data['MA30'] = plot_data['close'].rolling(window=30).mean()
                main_ax.plot(plot_data.index, plot_data['MA30'], label='MA30', color=colors[i], linewidth=1)
            elif ma == 60:
                plot_data['MA60'] = plot_data['close'].rolling(window=60).mean()
                main_ax.plot(plot_data.index, plot_data['MA60'], label='MA60', color=colors[i], linewidth=1)
            elif ma == 120:
                plot_data['MA120'] = plot_data['close'].rolling(window=120).mean()
                main_ax.plot(plot_data.index, plot_data['MA120'], label='MA120', color=colors[i], linewidth=1)
        main_ax.legend()


class BreakoutDetector(ShapeDetector):
    """突破形态检测器抽象基类"""

    def __init__(self, data: pd.DataFrame):
        super().__init__(data)

    def _validate_data(self, data):
        """数据校验：确保包含OHLCV数据"""
        required_cols = {'open', 'high', 'low', 'close', 'volume'}
        if not required_cols.issubset(data.columns):
            raise ValueError(f"缺失必要字段: {required_cols}")
        if len(data) < 20:
            raise ValueError("至少需要20根K线数据")
