import numpy as np
import pandas as pd
import talib
import backtrader as bt
import akshare as ak
import matplotlib.pyplot as plt
import sys

from sync.query import AkshareQuery


class GoldenPhoenixStrategy(bt.Strategy):
    params = (
        ('verbose', True),  # 控制日志输出
        ('debug_mode', False),  # 调试模式开关
        ('debug_date', None),  # 设置断点日期
        ('adjust_period_min', 5),
        ('adjust_period_max', 10),
        ('volume_ratio', 0.8),
        ('stop_profit', 0.20),
        ('use_ma', True)
    )

    def __init__(self):
        self.up_limits = self._detect_up_limits()
        self.ma10 = bt.indicators.SMA(self.data.close, period=10)
        self.order = None
        self.trade_count = 0
        self.debug_log = []  # 存储调试日志
        self.debug_position = None

        # 添加调试指标
        self.add_debug_indicators()

    def add_debug_indicators(self):
        """添加额外的指标用于调试"""
        # 成交量指标
        self.vol_ma5 = bt.indicators.SMA(self.data.volume, period=5)
        self.vol_ma10 = bt.indicators.SMA(self.data.volume, period=10)

        # 价格通道
        self.high_20 = bt.indicators.Highest(self.data.high, period=20)
        self.low_20 = bt.indicators.Lowest(self.data.low, period=20)

    def _detect_up_limits(self):
        """检测涨停板"""
        up_limits = ((self.data.close / self.data.close(-1) - 1) >= 0.095)
        # print("检测到涨停板:", up_limits.sum(), "次")
        # up_limits = up_limits and (self.data.close == self.data.high)
        return up_limits

    def log(self, txt, dt=None):
        """策略日志输出方法"""
        if self.params.verbose:
            dt = dt or self.data.datetime.date(0)
            full_txt = f'{dt.isoformat()}: {txt}'
            self.debug_log.append(full_txt)
            print(full_txt)  # 同时在控制台输出

    def next(self):
        current_date = self.data.datetime.date(0)

        # 断点调试功能
        if self.params.debug_mode and self.params.debug_date:
            if current_date == pd.Timestamp(self.params.debug_date).date():
                self.log("***** DEBUG BREAKPOINT HIT *****")
                self.debug_position = {
                    'date': current_date,
                    'price': self.data.close[0],
                    'volume': self.data.volume[0],
                    'position': self.position.size,
                    'cash': self.broker.get_cash(),
                    'value': self.broker.get_value(),
                    'indicators': {
                        'ma10': self.ma10[0],
                        'vol_ma5': self.vol_ma5[0],
                        'vol_ma10': self.vol_ma10[0]
                    }
                }
                # 手动暂停（需要用户输入确认继续）
                input("断点触发! 按Enter继续...")

        # 输出每日状态
        self.log(f"当前价格: {self.data.close[0]:.2f}, MA10: {self.ma10[0]:.2f}, 持仓: {self.position.size}")

        # 每日指标报告
        self.log(f"成交量: {self.data.volume[0]}, 5日均量: {self.vol_ma5[0]:.0f}, 10日均量: {self.vol_ma10[0]:.0f}")

        if self.order:
            return  # 有未处理订单则跳过

        # 持仓时止盈/止损逻辑
        if self.position:
            self.check_stop_conditions()
            return

        # 信号检测逻辑
        self.detect_trading_signals()

    def detect_trading_signals(self):
        """检测交易信号"""
        # 遍历近10日寻找首板
        for i in range(1, 11):
            if not self.up_limits[-i]:
                continue

            # 条件检查...
            # 详细的信号检测逻辑...
            # ...

            # 信号被触发时记录
            self.log(f"信号触发! 首板日期: {self.data.datetime.date(-i - 1)}")
            self.execute_buy()
            break

    def check_stop_conditions(self):
        """检查止盈止损条件"""
        current_return = self.data.close[0] / self.entry_price - 1

        if current_return >= self.p.stop_profit:
            self.log(f"止盈触发! 收益率: {current_return * 100:.2f}%")
            self.close()
        elif self.data.low[0] < self.stop_loss_price:
            self.log(f"止损触发! 价格跌破: {self.stop_loss_price:.2f}")
            self.close()
        else:
            self.log(f"持仓中, 当前收益: {current_return * 100:.2f}%")

    def execute_buy(self):
        """执行买入操作"""
        self.entry_price = self.data.close[0]
        self.stop_loss_price = min(self.data.low[-i - 1], self.data.open[0])

        self.log(f"执行买入! 价格: {self.entry_price:.2f}, 止损位: {self.stop_loss_price:.2f}")
        self.buy()

    def notify_order(self, order):
        """订单状态通知"""
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f"买入执行 {order.executed.size}股 @ {order.executed.price:.2f}")
            elif order.issell():
                self.log(f"卖出执行 {order.executed.size}股 @ {order.executed.price:.2f}")

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"订单取消/拒绝: {order.status}")

        self.order = None


def get_stock_data(symbol, start_date, end_date):
    """从akshare获取股票数据"""
    querier = AkshareQuery()
    print(f"获取[{symbol}]数据...")
    stock_data = querier.fetch_stock_data(start=start_date, end=end_date, symbol=symbol)
    stock_data.columns = ["date", "open", "high", "low", "close", "change", "chg_rate", "chg_amount", "turn_over", "volume", "amount", "symbol"]
    stock_data.set_index("date", inplace=True)

    return stock_data


# 主函数
if __name__ == '__main__':
    # 1. 创建回测引擎
    cerebro = bt.Cerebro(stdstats=False)

    # 2. 添加数据
    symbol = '600519'  # 贵州茅台
    start_date = '20220101'
    end_date = '20250601'

    # 参数设置示例
    # 普通模式：verbose=True, debug_mode=False
    # 断点模式：debug_mode=True, debug_date='2023-03-15'

    df = get_stock_data(symbol, start_date, end_date)
    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data)

    # 3. 添加策略（带调试参数）
    strategy_params = dict(
        verbose=True,  # 开启详细日志
        debug_mode=True,  # 开启调试模式
        debug_date='2023-03-15'  # 设置断点日期
    )
    cerebro.addstrategy(GoldenPhoenixStrategy, **strategy_params)

    # 4. 设置初始资金
    cerebro.broker.set_cash(1000000)
    cerebro.broker.setcommission(commission=0.001)  # 0.1%佣金

    # 5. 添加分析器
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    # 6. 执行回测
    print('初始资金: %.2f' % cerebro.broker.getvalue())
    results = cerebro.run()
    strat = results[0]
    print('最终资金: %.2f' % cerebro.broker.getvalue())

    # 7. 输出分析结果
    print("\n===== 性能分析 =====")
    print("夏普比率:", strat.analyzers.sharpe.get_analysis()['sharperatio'])
    print("最大回撤: %.2f%%" % strat.analyzers.drawdown.get_analysis()['max']['drawdown'])

    trade_analysis = strat.analyzers.trades.get_analysis()
    print("\n===== 交易统计 =====")
    print("总交易次数:", trade_analysis.total.total)
    print("盈利交易次数:", trade_analysis.won.total)
    print("亏损交易次数:", trade_analysis.lost.total)
    print("胜率: %.2f%%" % (trade_analysis.won.total / trade_analysis.total.total * 100))
    print("平均盈利: %.2f" % trade_analysis.won.pnl.average)
    print("平均亏损: %.2f" % trade_analysis.lost.pnl.average)

    # 8. 输出调试日志
    print("\n===== 调试日志 =====")
    for entry in strat.debug_log[:50]:  # 仅输出前50条日志
        print(entry)

    # 9. 可视化回测结果
    cerebro.plot(style='candlestick', volume=True)
