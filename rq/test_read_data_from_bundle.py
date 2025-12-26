import h5py
import pandas as pd


# 示例：读取股票日线数据
def read_data(file_name) -> pd.DataFrame:
    with h5py.File(f"{file_name}", "r") as f:
        # 获取股票代码列表（如 '000002.XSHE'）
        key_list = list(f.keys())

        # 选择数据集
        for d_key in key_list:
            # d_key = key_list[0]
            print("数据集名称:", d_key)
            dataset = f[d_key]

            if not isinstance(dataset, h5py.Dataset) or dataset.len() == 0:
                continue

            # 关键：解析结构化数据类型
            dtype = dataset.dtype
            print("字段结构:", dtype)  # 输出类似 [('date', '<i8'), ('open', '<f4'), ...]

            # 将数据转为 NumPy 结构化数组
            data_array = dataset[:]  # shape: (4976,)

            # 转换为 Pandas DataFrame
            df = pd.DataFrame(data_array)

            # 解析日期字段（通常为 Unix 时间戳）
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'], unit='s')  # 转换为日期格式

            return df

def read_pk_data(file_name) -> pd.DataFrame:
    with open(file_name, "rb") as f:
        data = pd.read_pickle(f)
        # 假设数据是一个 DataFrame
        if isinstance(data, pd.DataFrame):
            return data
        else:
            return pd.DataFrame(data)


import os

if __name__ == '__main__':

    # 这里可以继续对 df 进行处理或分析
    folder = 'C:/Users/Administrator/.rqalpha/bundle/'
    # 列出目录下所有 h5 文件
    h5_files = [f for f in os.listdir(folder) if f.endswith('.h5')]
    if not h5_files:
        print("No H5 files found in the specified folder.")
    else:
        print("H5 files found:", h5_files)

    # 读取数据
    for file_name in h5_files:
        print(f"{'*'*10}{file_name}{'*'*10}")
        df = read_data(os.path.join(folder, file_name))
        print(df.head())
        print(df.iloc[0])


    pk_files = [f for f in os.listdir(folder) if f.endswith('.pk')]
    if not pk_files:
        print("No PK files found in the specified folder.")
    else:
        print("PK files found:", pk_files)
    # 读取数据
    for file_name in pk_files:
        print(f"{'*'*10}{file_name}{'*'*10}")
        df = read_pk_data(os.path.join(folder, file_name))
        print(df.head())
        print(df.iloc[0])

