import unittest

from analyzer.daban_notify import send_wechat_message


class TestSendWeChatMessage(unittest.TestCase):

    def test_send_wechat_message_success(self):
        message = """
## 候选股分析结果

### [09:35] / [000001](https://quote.eastmoney.com/sz000001.html#fullScreenChart) 测试股票1
- **总市值**: 30亿 | **成交**: 无 | **量比**: 2 | **换手**: 无 | **涨跌**: 5 | **涨速**: 3.50
- **形态**: 平台突破: 天眼地量
- **资金流**: 资金流: 100.00亿/-50/50
- **强势板块**: 梯队优势: 医药/4/5+2+1
- **强势个股**: 强势个股榜单: 2025-04-01/1

### [09:30] / [000002](https://quote.eastmoney.com/sz000002.html#fullScreenChart) 测试股票2
- **总市值**: 50亿 | **成交**: 无 | **量比**: 1.80 | **换手**: 无 | **涨跌**: 6 | **涨速**: 4
- **资金流**: 资金流: 20万/-100/100
- **强势板块**: 一字板加速: 科技/3; 身位优势: 科技/3; 高位板（连板数大于4）梯队优势: 算力/5/5+2+1
- **强势个股**: 强势个股榜单: 2025-04-02/2

**注：平台突破目前支持 W底/M肩/天眼地量/超跌突破/中位趋势/高位加速；一字板优势要930涨停个数>=2；身位优势是板块有4板及以上个股；梯队优势是5板+其他2个**   
        """

        # 调用函数
        send_wechat_message(message)
