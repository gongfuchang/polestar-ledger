from datetime import datetime
from time import sleep

import pandas as pd
import requests

from analyzer.tools.log import get_notify_candidates_info


def send_wechat_message(message):
    """
    发送微信消息
    :param message: 消息内容
    """
    webhook_url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=7465d872-a3ff-48ce-8dd3-dff7965cc8a5"

    data = {
        "msgtype": "markdown",
        "markdown": {
            "content": message
        }
    }

    response = requests.post(webhook_url, json=data)

    if response.status_code == 200:
        print("消息发送成功！")
    else:
        print(f"消息发送失败，错误码：{response.status_code}")


def send_candidates_to_wechat_message(candidates: pd.DataFrame):
    info = get_notify_candidates_info(candidates, 2048)
    if isinstance(info, str):
        # 直接发送
        send_wechat_message(info)
    else:
        fragments: list[str] = info
        # 分段发送
        for index, fragment in enumerate(fragments):
            # 发送每个片段
            send_wechat_message(fragment)
            # 等待1/2秒钟，避免发送过快
            sleep(0.5)

    # print(f"[{datetime.now()}]有[{len(candidates)}]条备选，{info}")

