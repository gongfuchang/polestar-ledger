from datetime import datetime

import pandas as pd
from colorama import Fore, Style
from tabulate import tabulate

from utils.price import get_market_rate_by_symbol


class BanLogEntry():
    def __init__(self, df: pd.DataFrame = None, desc: str = None, out_put_field: list[str] = None):
        super().__init__()
        self.data = df
        self.desc = desc
        self.out_put_field = out_put_field

    def to_str(self):
        """将日志条目转换为字符串，如果指定了输出字段，则仅输出这些字段"""
        if self.data is None or self.data.empty:
            return f"{self.desc}: 无数据"
        # 调用 get_print_value 函数格式化输出
        formatted_data = self.data.apply(lambda col: col.map(get_print_value))
        if self.out_put_field:
            return f"{self.desc}: {formatted_data[self.out_put_field].to_dict()}"
        else:
            return f"{self.desc}: {formatted_data.to_dict(orient='records')}"

    def to_simple_str(self):
        """只输出值，列之间用 / 分隔，多行用 ; 分隔"""
        if self.data is None or self.data.empty:
            return ""
        # 调用 get_print_value 函数格式化输出
        formatted_data = self.data.apply(lambda col: col.map(get_print_value))
        return "; ".join(["/".join(map(str, row)) for row in formatted_data.values])


def get_tabulate_candidates_info(candidates: pd.DataFrame):
    """
    格式化打印 _analyze_candidates 的返回值
    :param candidates: DataFrame，包含分析结果
    """
    # 排列顺序
    candidates = candidates[
        ['时间', '代码', '名称', '涨速', '涨跌幅', '量比', '形态', '资金流', '区间资金流', '强势板块', '强势个股']]
    formatted_rows = []

    def wrap_text(text, width):
        if not isinstance(text, str):
            text = str(text)
        return '\n'.join([text[i:i + width] for i in range(0, len(text), width)])

    # 指定列宽
    column_widths = {
        '形态': 20,
        '资金流': 100,
        '强势板块': 500,
        '强势个股': 1500,
    }

    for index, row in candidates.iterrows():
        formatted_row = {}
        for col, value in row.items():
            if isinstance(value, tuple):
                # 处理 (bool, list[BanLogEntry]) 类型
                is_valid = value[0]
                if not is_valid:
                    formatted_row[col] = '无'
                else:
                    logs: list[BanLogEntry] = value[1]
                    contents = []
                    for log in logs:
                        contents.append(
                            Fore.WHITE + log.desc + ': ' + Fore.GREEN + log.to_simple_str() + Style.RESET_ALL)
                        # Fore.GREEN + log.to_simple_str() + Style.RESET_ALL)
                    formatted_content = '; '.join(contents)
                    # 如果列在指定宽度中，进行换行处理
                    if col in column_widths:
                        formatted_content = wrap_text(formatted_content, column_widths[col])
                    formatted_row[col] = formatted_content
            else:
                # 其他类型
                formatted_value = get_print_value(value)
                # 如果列在指定宽度中，进行换行处理
                if col in column_widths:
                    formatted_value = wrap_text(formatted_value, column_widths[col])
                formatted_row[col] = formatted_value
        formatted_rows.append(formatted_row)

    # 使用 tabulate 格式化输出
    return tabulate(formatted_rows, headers="keys", tablefmt="grid", showindex=True)


def get_notify_candidates_info(candidates: pd.DataFrame, fragment_length: int = 0) -> list[str] or str:
    """
    生成可以发送给企业微信机器人的 Markdown 格式的候选股信息
    :param fragment_length: 消息体长度限制，超过该长度会分段发送
    :param candidates: DataFrame，包含分析结果
    :return: str，Markdown 格式的候选股信息
    """
    cands_info_rows = []
    header = "## 候选股分析结果\n\n"
    # footer = (
    #     "\n\n*注：平台突破目前支持 W底/M肩/天眼地量/超跌突破/中位趋势/高位加速；"
    #     "一字板优势要930涨停个数>=2；身位优势是板块有4板及以上个股；梯队优势是5板+其他2个*"
    # )

    for _, row in candidates.iterrows():
        # Extract fields
        time = get_print_value(row['时间'])
        symbol = row['代码']
        name = row['名称']
        one_min_change = get_print_value(row.get('涨速', '-'))
        change = get_print_value(row['涨跌幅'])

        amount = get_print_value(row.get('成交', '-'))
        total_value = get_print_value(row.get('总市值', '-'))
        # 如果没有总市值，则用 成交/换手率 计算
        if total_value == '-':
            turnover = row.get('换手率', 1)
            if turnover != '-':
                total_value = get_print_value(row.get('成交', 0) / turnover * 100)
            else:
                total_value = '-'
        turnover = get_print_value(row.get('换手率', '-'))
        turnover_actual = get_print_value(row.get('实际换手率', '-'))
        volume_ratio = get_print_value(row.get('量比', '-'))
        form = get_shapes_info(row['形态'][1]) if row['形态'] else None
        capital_flow = row['资金流']
        duration_capital_flow = row['区间资金流']
        strong_sector = row['强势板块']
        strong_stock = row['强势个股']

        # Create hyperlink for the stock
        market_code, _ = get_market_rate_by_symbol(symbol)
        link = f"[{symbol}](https://quote.eastmoney.com/{market_code}{symbol}.html#fullScreenChart)"
        if market_code == 'bj':
            link = f"[{symbol}](https://quote.eastmoney.com/{market_code}/{symbol}.html#fullScreenChart)"

        # 如果不是当天数据，则展现历史分时
        if row['时间'].date() != datetime.now().date():
            date_str = row['时间'].date().strftime('%Y-%m-%d')
            sina_link = f"[{symbol}](https://finance.sina.com.cn/h5charts/tchart.html?symbol={market_code}{symbol}&date={date_str}&rangeselector=true&indicator=tvol)"
            link = f"{sina_link} [[K线]{link}"

        # Format fields
        summary = f"- **涨跌**: {change}% | **涨速**: {one_min_change}% | **量比**: {volume_ratio} | **换手**: {turnover}% | **实际换手**: {turnover_actual}% | **总市值**: {total_value} | **成交**: {amount}"
        form_info = f"\n- **形态**: {form}" if form else "--"
        capital_info = f"\n- **资金流**: {get_log_entry_info(capital_flow[1], False)}" if capital_flow and capital_flow[
            0] else ""
        duration_capital_info = f"\n- **区间资金流**: {get_log_entry_info(duration_capital_flow[1], False)}" if duration_capital_flow and duration_capital_flow[
            0] else ""
        sector_info = f"\n- **强势板块**: \n{get_log_entry_info(strong_sector[1])}" if strong_sector and strong_sector[
            0] else ""
        strong_stocks = get_log_entry_info(strong_stock[1], False, '\n')
        stock_info = f"\n- **强势个股**: \n{strong_stocks}" if strong_stock and strong_stock[
            0] else ""

        # Combine into a Markdown block
        row_md = f"### [{time}] / {link} {name}\n{summary}{form_info}{capital_info}{duration_capital_info}{sector_info}{stock_info}"
        cands_info_rows.append(row_md)

    # Check if the content exceeds the fragment length
    seperator_str = "\n\n" + "-" * 100 + "\n\n"
    if fragment_length > 0:
        # 如果长度连一个消息体都发不出去，那不用再分段了
        if fragment_length < len(header) + len(cands_info_rows[0]):
            raise ValueError(f"消息体长度[{fragment_length}]限制过小，无法发送任何内容")

        total_length = sum(len(row) for row in cands_info_rows) + len(header)
        # 如果超出长度，则需要把内容分段，保证每一段都是小于 fragment_length 的
        fragments = []  # fragments 是有多个 trunks 组成
        if total_length > fragment_length:
            # for outer_index in range(len(cands_info_rows)):
            trunks = []
            for index in range(0, len(cands_info_rows)):
                current_row = cands_info_rows[index]
                if index == 0:
                    current_row = f"{header}{current_row}"
                # 计算当前行的长度，如果长度超过，弹出当前行
                curr_length = len(seperator_str.join(trunks + [current_row]))
                if curr_length > fragment_length:
                    fragments.append(trunks.copy())
                    trunks.clear()
                trunks.append(current_row)

            # 如果还有剩余的 trunks，添加到 fragments
            if trunks:
                fragments.append(trunks)

            # 都添加完了，开始拼接
            for i in range(len(fragments)):
                fragments[i] = seperator_str.join(fragments[i])

            return fragments

    # Combine all rows and add footer
    content = f"\n\n{'-' * 20}\n\n".join(cands_info_rows)

    return f"{header}{content}"


def get_shapes_info(logs: list[BanLogEntry]) -> str:
    if not logs or len(logs) == 0:
        return ""
    contents = []
    for log in logs:
        shape_data = log.data['形态'].values
        # 形态数据由 [key, name, chinese_name, 趋势: int]
        name = shape_data[1]
        chinese_name = shape_data[2]
        trend = shape_data[3]
        if trend == -100:
            contents.append(f'<font color="green">{chinese_name}</font>')
        elif trend == 100:
            contents.append(f'<font color="red">{chinese_name}</font>')
        else:
            contents.append(chinese_name)
    formatted_content = '; '.join(contents)
    return formatted_content


def get_log_entry_info(logs: list[BanLogEntry], show_desc: bool = True, entry_seperator: str = '; ') -> str:
    contents = []
    for log in logs:
        contents.append(
            (
                f'<font color="comment">{log.desc}</font>: ' if show_desc else '') + log.to_simple_str())
    formatted_content = entry_seperator.join(contents)
    return formatted_content


def get_print_value(val):
    """获取 tabulate 格式化输出的值"""
    if isinstance(val, float) or isinstance(val, int):
        # 如果特别大，返回亿/万单位
        if abs(val) >= 1e8:
            return f"{val / 1e8:.2f}亿"
        elif abs(val) >= 1e4:
            return f"{val / 1e4:.2f}万" if isinstance(val, float) and val % 1 != 0 else f"{int(val / 1e4)}万"
        else:
            return f"{val:.2f}" if isinstance(val, float) and val % 1 != 0 else f"{int(val)}"
    elif isinstance(val, datetime):
        # 如果时间都是0，返回日期
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%m-%d")
        return val.strftime("%H:%M")
    else:
        return str(val)
