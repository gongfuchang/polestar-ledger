import akshare as ak
import pandas as pd
import matplotlib.pyplot as plt

# 设置中文显示和图表样式
plt.rcParams['font.sans-serif'] = ['SimHei']  # 显示中文
plt.rcParams['axes.unicode_minus'] = False  # 显示负号


# ===================== 1. 获取指数数据 =====================
def get_index_data(symbol="sh000001", start_date="20230101"):
    """
    获取指数日线数据（含成交额和收盘价）
    :param symbol: 指数代码，默认为上证指数（sh000001）
                  可选：沪深300（sh000300）、创业板指（sz399006）
    :param start_date: 数据开始日期，格式YYYYMMDD
    :return: DataFrame
    """
    # 调用akshare接口获取数据
    df = ak.stock_zh_index_daily(symbol=symbol)
    df['date'] = pd.to_datetime(df['date'])  # 转换日期格式
    df.set_index('date', inplace=True)  # 设置日期为索引
    df = df[df.index >= pd.to_datetime(start_date)]  # 筛选起始日期
    return df[['close', 'volume']]  # 保留收盘价和成交额


# ===================== 2. 计算TAPI指标 =====================
def calculate_tapi(data):
    """
    计算TAPI（成交额 / 指数收盘价）
    :param data: 包含 'close' 和 'amount' 列的DataFrame
    :return: 添加 'TAPI' 列的DataFrame
    """
    data['TAPI'] = data['volume'] / data['close']
    return data


# ===================== 3. 主程序 =====================
if __name__ == "__main__":
    # 获取数据（示例：上证指数2023年数据）
    index_data = get_index_data(symbol="sh000001", start_date="20230101")

    # 计算TAPI
    index_data = calculate_tapi(index_data)

    # 打印前5行数据
    print("TAPI计算结果示例：")
    print(index_data.head())

    # ===================== 4. 可视化 =====================
    plt.figure(figsize=(12, 8))

    # 绘制指数收盘价
    plt.subplot(3, 1, 1)
    plt.plot(index_data['close'], label='上证指数收盘价', color='blue')
    plt.ylabel('指数点位')
    plt.legend()

    # 绘制成交额
    plt.subplot(3, 1, 2)
    plt.bar(index_data.index, index_data['amount'] / 1e8, label='成交额（亿元）', color='green')
    plt.ylabel('成交额（亿）')
    plt.legend()

    # 绘制TAPI
    plt.subplot(3, 1, 3)
    plt.plot(index_data['TAPI'] / 1e8, label='TAPI（亿元/点）', color='red')
    plt.ylabel('TAPI（亿/点）')
    plt.xlabel('日期')
    plt.legend()

    plt.suptitle('上证指数TAPI分析（2023年至今）')
    plt.tight_layout()
    plt.show()

    # 可选：保存结果到Excel
    # index_data.to_excel("TAPI_analysis.xlsx")