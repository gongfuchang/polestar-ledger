import requests
import pandas as pd
import time

# Reverse mapping: construct fxx keys and map them to field names
data_mapping = {f"f{value}": key for key, value in {
    '今开': 17,
    '代码': 12,
    '名称': 14,
    '市盈率': 9,  # 市盈率(动态)
    '成交量': 5,  # 成交量(手)
    '成交额': 6,
    '振幅': 7,
    '换手率': 8,
    '昨收': 18,
    '最低': 16,
    '最新价': 2,
    '最高': 15,
    '涨跌幅': 3,
    '涨跌额': 4,
    '涨速': 22,
    '量比': 10
}.items()}


class EmDataFetcher:
    @staticmethod
    def request():
        # Hardcoded URL
        current_timestamp = int(time.time() * 1000)
        url = f"https://push2.eastmoney.com/api/qt/clist/get?np=1&fltt=1&invt=2&cb=jQuery371001929325502099244_{current_timestamp}&fs=m%3A0%2Bt%3A6%2Cm%3A0%2Bt%3A80%2Cm%3A1%2Bt%3A2%2Cm%3A1%2Bt%3A23%2Cm%3A0%2Bt%3A81%2Bs%3A2048&fields=f12%2Cf13%2Cf14%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152%2Cf5%2Cf6%2Cf7%2Cf15%2Cf18%2Cf16%2Cf17%2Cf10%2Cf8%2Cf9%2Cf22&fid=f22&pn=1&pz=500&po=1&dect=1"

        # Send the GET request
        response = requests.get(url)
        if response.status_code != 200:
            raise Exception(f"Failed to fetch data. HTTP Status Code: {response.status_code}")

        # Parse the JSON response
        json_data = response.text
        start_index = json_data.find("(") + 1
        end_index = json_data.rfind(")")
        try:
            parsed_data = eval(json_data[start_index:end_index])  # Extract JSON object
        except Exception as e:
            raise Exception(f"Failed to parse response data: {e}")

        # Validate the response format
        if "data" not in parsed_data or "diff" not in parsed_data["data"]:
            raise Exception("Unexpected response format: 'diff' key not found in 'data'")

        # Extract the `diff` data
        diff_data = parsed_data["data"]["diff"]

        # Convert the data into a DataFrame
        formatted_data = []
        for item in diff_data:
            row = {data_mapping[key]: item.get(key, None) for key in data_mapping.keys()}
            formatted_data.append(row)

        df = pd.DataFrame(formatted_data)

        # Divide specified columns by 100
        columns_to_divide = [col for col in df.columns if col not in ['成交量(手)', '成交额', '代码', '名称']]
        # df 中可能有 ‘-’，需要处理成 0
        df[columns_to_divide] = df[columns_to_divide].replace('-', 0).astype(float)
        df[columns_to_divide] = df[columns_to_divide].apply(lambda x: x / 100)
        # print(f"Data fetched successfully from EastMoney API. {df.iloc[0]}")

        return df


# Example usage
if __name__ == "__main__":
    fetcher = EmDataFetcher()
    try:
        df = fetcher.request()
        print(df)
    except Exception as e:
        print(f"Error: {e}")
