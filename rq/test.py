if __name__ == '__main__':
    # import pandas as pd
    #
    # result_dict = pd.read_pickle('../data/golden.pkl')
    #
    # print(result_dict.keys())

    import akshare as ak

    stock_lhb_stock_detail_em_df = ak.stock_lhb_stock_detail_em(symbol="601933", date="20241204")
    print(stock_lhb_stock_detail_em_df)