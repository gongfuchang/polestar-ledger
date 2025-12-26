import akshare as ak
import pandas as pd


def analyze_loss_effect(date):
    """
    分析亏钱效应，找出昨日涨停股池中今日回撤最大的股票。

    参数:
    date (str): 指定的日期，格式为 'YYYYMMDD'。

    返回:
    top_loss_df (pd.DataFrame): 包含最大回撤前三名股票的DataFrame。
    """
    try:
        # 获取昨日涨停股池数据
        stock_zt_pool_previous_em_df = ak.stock_zt_pool_previous_em(date=date)
        # 获取今日的涨跌幅数据
        stock_zt_pool_em_df = ak.stock_zt_pool_em(date=date)

        # 合并数据，找出最大回撤的股票
        # 假设代码和名称是匹配的
        combined_df = pd.merge(stock_zt_pool_previous_em_df, stock_zt_pool_em_df,
                               on=['代码', '名称'], suffixes=('_previous', '_em'))
        combined_df['回撤'] = combined_df['涨跌幅_previous'] - combined_df['涨跌幅_em']

        # 找出回撤最大的前三只股票
        top_loss_df = combined_df.nlargest(3, '回撤')
        return top_loss_df[['代码', '名称', '回撤']]
    except Exception as e:
        print(f"An error occurred: {e}")
        return None


if __name__ == '__main__':
    # 使用示例
    date = '20241128'  # 指定日期
    top_loss_df = analyze_loss_effect(date)
    if top_loss_df is not None:
        print("最大回撤前三名：")
        print(top_loss_df)