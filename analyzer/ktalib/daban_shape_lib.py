def CDL2CROWS(open, high, low, close):
    # 三日 K 线模式，第一天长阳，第二天高开收阴，第三天再次高开继续收阴，收盘比前一日收盘价低，预示股价下跌。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and open[1] > close[0] and close[1] < open[1] and open[2] > close[1] and close[2] < open[2]:
        return -100
    return 0


def CDL3BLACKCROWS(open, high, low, close):
    # 三日 K 线模式，连续三根阴线，每日收盘价都下跌且接近最低价， 每日开盘价都在上根 K 线实体内，预示股价下跌。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and close[1] < open[1] and close[2] < open[2] and open[1] < close[0] and open[2] < close[1]:
        return -100
    return 0


def CDL3INSIDE(open, high, low, close):
    # 三日 K 线模式，母子信号 + 长 K 线，以三内部上涨为例，K 线为阴阳阳， 第三天收盘价高于第一天开盘价，第二天 K 线在第一天 K 线内部，预示着股价上涨。
    if len(open) < 3:
        return 0
    if open[1] > close[0] and close[1] < open[0] and close[2] > open[0]:
        return 100
    return 0


def CDL3LINESTRIKE(open, high, low, close):
    # 四日 K 线模式，前三根阳线，每日收盘价都比前一日高， 开盘价在前一日实体内，第四日市场高开，收盘价低于第一日开盘价，预示股价下跌。
    if len(open) < 4:
        return 0
    if close[0] > open[0] and close[1] > close[0] and close[2] > close[1] and open[3] > close[2] and close[3] < open[0]:
        return -100
    return 0


def CDL3OUTSIDE(open, high, low, close):
    # 三日 K 线模式，与三内部上涨和下跌类似，K 线为阴阳阳，但第一日与第二日的 K 线形态相反， 以三外部上涨为例，第一日 K 线在第二日 K 线内部，预示着股价上涨。
    if len(open) < 3:
        return 0
    if open[1] < close[0] and close[1] > open[0] and close[2] > close[1]:
        return 100
    return 0


def CDL3STARSINSOUTH(open, high, low, close):
    # 三日 K 线模式，与大敌当前相反，三日 K 线皆阴，第一日有长下影线， 第二日与第一日类似，K 线整体小于第一日，第三日无下影线实体信号， 成交价格都在第一日振幅之内，预示下跌趋势反转，股价上升。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and close[1] < open[1] and close[2] < open[2] and low[0] < close[0] and low[1] < close[1] and \
            high[2] < open[2]:
        return 100
    return 0


def CDL3WHITESOLDIERS(open, high, low, close):
    # 三日 K 线模式，三日 K 线皆阳， 每日收盘价变高且接近最高价，开盘价在前一日实体上半部，预示股价上升。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] > open[1] and close[2] > open[2] and open[1] > (open[0] + close[0]) / 2 and open[
        2] > (open[1] + close[1]) / 2:
        return 100
    return 0


def CDLABANDONEDBABY(open, high, low, close, penetration=0):
    # 三日 K 线模式，第二日价格跳空且收十字星（开盘价与收盘价接近， 最高价最低价相差不大），预示趋势反转，发生在顶部下跌，底部上涨。
    if len(open) < 3:
        return 0
    if (close[1] - open[1]) / (high[1] - low[1]) < 0.1 and open[1] > close[0] and close[1] < open[0] and open[2] > \
            close[1] and close[2] > open[2]:
        return 100
    return 0


def CDLADVANCEBLOCK(open, high, low, close):
    # 三日 K 线模式，三日都收阳，每日收盘价都比前一日高， 开盘价都在前一日实体以内，实体变短，上影线变长。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] > close[0] and close[2] > close[1] and open[1] < close[0] and open[2] < close[
        1] and (close[1] - open[1]) < (close[0] - open[0]) and (close[2] - open[2]) < (close[1] - open[1]):
        return -100
    return 0


def CDLBELTHOLD(open, high, low, close):
    # 两日 K 线模式，下跌趋势中，第一日阴线， 第二日开盘价为最低价，阳线，收盘价接近最高价，预示价格上涨。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] == low[1] and close[1] == high[1]:
        return 100
    return 0


def CDLBREAKAWAY(open, high, low, close):
    # 五日 K 线模式，以看涨脱离为例，下跌趋势中，第一日长阴线，第二日跳空阴线，延续趋势开始震荡， 第五日长阳线，收盘价在第一天收盘价与第二天开盘价之间，预示价格上涨。
    if len(open) < 5:
        return 0
    if close[0] < open[0] and open[1] < close[0] and close[1] < open[1] and close[4] > open[0] and close[4] < open[1]:
        return 100
    return 0


def CDLCLOSINGMARUBOZU(open, high, low, close):
    # 一日 K 线模式，以阳线为例，最低价低于开盘价，收盘价等于最高价， 预示着趋势持续。
    if len(open) < 1:
        return 0
    if close[0] == high[0] and low[0] < open[0]:
        return 1
    return 0


def CDLCONCEALBABYSWALL(open, high, low, close):
    # 四日 K 线模式，下跌趋势中，前两日阴线无影线 ，第二日开盘、收盘价皆低于第二日，第三日倒锤头， 第四日开盘价高于前一日最高价，收盘价低于前一日最低价，预示着底部反转。
    if len(open) < 4:
        return 0
    if close[0] < open[0] and close[1] < open[1] and high[1] == close[1] and low[1] == open[1] and high[2] > close[
        2] and low[2] < open[2] and open[3] > high[2] and close[3] < low[2]:
        return 100
    return 0


def CDLCOUNTERATTACK(open, high, low, close):
    # 二日 K 线模式，与分离线类似。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] < close[0] and close[1] < open[1]:
        return 100
    return 0


def CDLDARKCLOUDCOVER(open, high, low, close, penetration=0):
    # 二日 K 线模式，第一日长阳，第二日开盘价高于前一日最高价， 收盘价处于前一日实体中部以下，预示着股价下跌。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] > high[0] and close[1] < (open[0] + close[0]) / 2:
        return -100
    return 0


def CDLDOJI(open, high, low, close):
    # 一日 K 线模式，开盘价与收盘价基本相同。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) / (high[0] - low[0]) < 0.1:
        return 1
    return 0


def CDLDOJISTAR(open, high, low, close):
    # 一日 K 线模式，开盘价与收盘价基本相同，上下影线不会很长，预示着当前趋势反转。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) / (high[0] - low[0]) < 0.1 and high[0] - max(open[0], close[0]) < 0.2 * (
            high[0] - low[0]) and min(open[0], close[0]) - low[0] < 0.2 * (high[0] - low[0]):
        return 1
    return 0


def CDLDRAGONFLYDOJI(open, high, low, close):
    # 一日 K 线模式，开盘后价格一路走低， 之后收复，收盘价与开盘价相同，预示趋势反转。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) < 0.01 * (high[0] - low[0]) and low[0] < open[0] and high[0] == close[0]:
        return 1
    return 0


def CDLENGULFING(open, high, low, close):
    # 两日 K 线模式，分多头吞噬和空头吞噬，以多头吞噬为例，第一日为阴线， 第二日阳线，第一日的开盘价和收盘价在第二日开盘价收盘价之内，但不能完全相同。
    if len(open) < 2:
        return 0
    # 多头吞噬
    if close[0] < open[0] and open[1] < close[0] and close[1] > open[0] and close[1] > open[1]:
        return 100
    # 空头吞噬
    if close[0] > open[0] and open[1] > close[0] and close[1] < open[0] and close[1] < open[1]:
        return -100
    return 0


def CDLEVENINGDOJISTAR(open, high, low, close, penetration=0):
    # 三日 K 线模式，基本模式为暮星，第二日收盘价和开盘价相同，预示顶部反转。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] == open[1] and close[2] < open[2]:
        return -100
    return 0


def CDLEVENINGSTAR(open, high, low, close, penetration=0):
    # 三日 K 线模式，与晨星相反，上升趋势中， 第一日阳线，第二日价格振幅较小，第三日阴线，预示顶部反转。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] > open[1] and close[1] < close[0] and close[2] < open[2]:
        return -100
    return 0


def CDLGAPSIDESIDEWHITE(open, high, low, close):
    # 二日 K 线模式，上升趋势向上跳空，下跌趋势向下跳空， 第一日与第二日有相同开盘价，实体长度差不多，则趋势持续。
    if len(open) < 2:
        return 0
    if open[0] < close[0] and open[1] > close[0] and open[1] == open[0] and close[1] > open[1]:
        return 1
    return 0


def CDLGRAVESTONEDOJI(open, high, low, close):
    # 一日 K 线模式，开盘价与收盘价相同，上影线长，无下影线，预示底部反转。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) < 0.01 * (high[0] - low[0]) and high[0] - close[0] > 2 * (close[0] - low[0]) and low[
        0] == close[0]:
        return 100
    return 0


def CDLHAMMER(open, high, low, close):
    # 一日 K 线模式，实体较短，无上影线， 下影线大于实体长度两倍，处于下跌趋势底部，预示反转。
    if len(open) < 1:
        return 0
    if close[0] > open[0] and high[0] == close[0] and low[0] < open[0] and (open[0] - low[0]) > 2 * (
            close[0] - open[0]):
        return 100
    return 0


def CDLHANGINGMAN(open, high, low, close):
    # 一日 K 线模式，形状与锤子类似，处于上升趋势的顶部，预示着趋势反转。
    if len(open) < 1:
        return 0
    if close[0] < open[0] and high[0] == open[0] and low[0] < close[0] and (open[0] - low[0]) > 2 * (
            open[0] - close[0]):
        return -100
    return 0


def CDLHARAMI(open, high, low, close):
    # 二日 K 线模式，分多头母子与空头母子，两者相反，以多头母子为例，在下跌趋势中，第一日 K 线长阴， 第二日开盘价收盘价在第一日价格振幅之内，为阳线，预示趋势反转，股价上升。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] > close[0] and close[1] > open[1] and close[1] < open[0]:
        return 100
    return 0


def CDLHARAMICROSS(open, high, low, close):
    # 二日 K 线模式，与母子县类似，若第二日 K 线是十字线， 便称为十字孕线，预示着趋势反转。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and abs(close[1] - open[1]) < 0.1 * (high[1] - low[1]) and open[1] > close[0] and close[1] < \
            open[0]:
        return 1
    return 0


def CDLHIGHWAVE(open, high, low, close):
    # 三日 K 线模式，具有极长的上 / 下影线与短的实体，预示着趋势反转。
    if len(open) < 3:
        return 0
    if (high[0] - max(open[0], close[0])) > 2 * (max(open[0], close[0]) - min(open[0], close[0])) and (
            min(open[0], close[0]) - low[0]) > 2 * (max(open[0], close[0]) - min(open[0], close[0])):
        return 1
    return 0


def CDLHIKKAKE(open, high, low, close):
    # 三日 K 线模式，与母子类似，第二日价格在前一日实体范围内，第三日收盘价高于前两日，反转失败，趋势继续。
    if len(open) < 3:
        return 0
    if open[1] > close[0] and close[1] < open[0] and close[2] > max(open[0], close[0]):
        return 1
    return 0


def CDLHIKKAKEMOD(open, high, low, close):
    # 三日 K 线模式，与陷阱类似，上升趋势中，第三日跳空高开； 下跌趋势中，第三日跳空低开，反转失败，趋势继续。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and open[1] > close[0] and close[1] < open[0] and open[2] > close[1] and close[2] > open[2]:
        return 1
    return 0


def CDLHOMINGPIGEON(open, high, low, close):
    # 二日 K 线模式，与母子线类似，不同的的是二日 K 线颜色相同， 第二日最高价、最低价都在第一日实体之内，预示着趋势反转。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] > close[0] and close[1] > open[1] and high[1] < high[0] and low[1] > low[0]:
        return 1
    return 0


def CDLIDENTICAL3CROWS(open, high, low, close):
    # 三日 K 线模式，上涨趋势中，三日都为阴线，长度大致相等， 每日开盘价等于前一日收盘价，收盘价接近当日最低价，预示价格下跌。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and close[1] < open[1] and close[2] < open[2] and open[1] == close[0] and open[2] == close[
        1] and close[0] - open[0] == close[1] - open[1] == close[2] - open[2]:
        return -100
    return 0


def CDLINNECK(open, high, low, close):
    # 二日 K 线模式，下跌趋势中，第一日长阴线， 第二日开盘价较低，收盘价略高于第一日收盘价，阳线，实体较短，预示着下跌继续。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] < close[0] and close[1] > close[0] and close[1] < open[0]:
        return -100
    return 0


def CDLINVERTEDHAMMER(open, high, low, close):
    # 一日 K 线模式，上影线较长，长度为实体 2 倍以上， 无下影线，在下跌趋势底部，预示着趋势反转。
    if len(open) < 1:
        return 0
    if close[0] > open[0] and high[0] - close[0] > 2 * (close[0] - open[0]) and low[0] == open[0]:
        return 100
    return 0


def CDLKICKING(open, high, low, close):
    # 二日 K 线模式，与分离线类似，两日 K 线为秃线，颜色相反，存在跳空缺口。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] < close[0] and close[1] < open[1] and high[1] == close[1] and low[1] == open[1]:
        return 1
    return 0


def CDLKICKINGBYLENGTH(open, high, low, close):
    # 二日 K 线模式，与反冲形态类似，较长缺影线决定价格的涨跌。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] < close[0] and close[1] < open[1] and (close[0] - open[0]) > (open[1] - close[1]):
        return 1
    return 0


def CDLLADDERBOTTOM(open, high, low, close):
    # 五日 K 线模式，下跌趋势中，前三日阴线， 开盘价与收盘价皆低于前一日开盘、收盘价，第四日倒锤头，第五日开盘价高于前一日开盘价， 阳线，收盘价高于前几日价格振幅，预示着底部反转。
    if len(open) < 5:
        return 0
    if close[0] < open[0] and close[1] < open[1] and close[2] < open[2] and open[3] > close[2] and close[3] > open[
        3] and open[4] > open[3] and close[4] > max(open[0], close[0], open[1], close[1], open[2], close[2], open[3],
                                                    close[3]):
        return 100
    return 0


def CDLLONGLEGGEDDOJI(open, high, low, close):
    # 一日 K 线模式，开盘价与收盘价相同居当日价格中部，上下影线长， 表达市场不确定性。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) < 0.1 * (high[0] - low[0]) and (high[0] - max(open[0], close[0])) > 0.5 * (
            high[0] - low[0]) and (min(open[0], close[0]) - low[0]) > 0.5 * (high[0] - low[0]):
        return 1
    return 0


def CDLLONGLINE(open, high, low, close):
    # 一日 K 线模式，K 线实体长，无上下影线。
    if len(open) < 1:
        return 0
    if (close[0] - open[0]) > 0.7 * (high[0] - low[0]) and high[0] == close[0] and low[0] == open[0]:
        return 1
    return 0


def CDLMARUBOZU(open, high, low, close):
    # 一日 K 线模式，上下两头都没有影线的实体， 阴线预示着熊市持续或者牛市反转，阳线相反。
    if len(open) < 1:
        return 0
    if close[0] > open[0] and high[0] == close[0] and low[0] == open[0]:
        return 100
    elif close[0] < open[0] and high[0] == open[0] and low[0] == close[0]:
        return -100
    return 0


def CDLMATCHINGLOW(open, high, low, close):
    # 二日 K 线模式，下跌趋势中，第一日长阴线， 第二日阴线，收盘价与前一日相同，预示底部确认，该价格为支撑位。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and close[1] < open[1] and close[1] == close[0]:
        return 100
    return 0


def CDLMATHOLD(open, high, low, close, penetration=0):
    # 五日 K 线模式，上涨趋势中，第一日阳线，第二日跳空高开影线， 第三、四日短实体影线，第五日阳线，收盘价高于前四日，预示趋势持续。
    if len(open) < 5:
        return 0
    if close[0] > open[0] and open[1] > close[0] and close[1] > open[1] and close[2] > open[2] and close[3] > open[
        3] and close[4] > max(close[0], close[1], close[2], close[3]):
        return 100
    return 0


def CDLMORNINGDOJISTAR(open, high, low, close, penetration=0):
    # 三日 K 线模式， 基本模式为晨星，第二日 K 线为十字星，预示底部反转。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and abs(close[1] - open[1]) < 0.1 * (high[1] - low[1]) and close[2] > open[2]:
        return 100
    return 0


def CDLMORNINGSTAR(open, high, low, close, penetration=0):
    # 三日 K 线模式，下跌趋势，第一日阴线， 第二日价格振幅较小，第三天阳线，预示底部反转。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and close[1] > open[1] and close[1] < close[0] and close[2] > open[2]:
        return 100
    return 0


def CDLONNECK(open, high, low, close):
    # 二日 K 线模式，下跌趋势中，第一日长阴线，第二日开盘价较低， 收盘价与前一日最低价相同，阳线，实体较短，预示着延续下跌趋势。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] < close[0] and close[1] == low[0] and close[1] > open[1]:
        return -100
    return 0


def CDLPIERCING(open, high, low, close):
    # 两日 K 线模式，下跌趋势中，第一日阴线，第二日收盘价低于前一日最低价， 收盘价处在第一日实体上部，预示着底部反转。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] < close[0] and close[1] < low[0] and close[1] > (open[0] + close[0]) / 2:
        return 100
    return 0


def CDLRICKSHAWMAN(open, high, low, close):
    # 一日 K 线模式，与长腿十字线类似， 若实体正好处于价格振幅中点，称为黄包车夫。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) < 0.1 * (high[0] - low[0]) and (high[0] - max(open[0], close[0])) == (
            min(open[0], close[0]) - low[0]):
        return 100
    return 0


def CDLRISEFALL3METHODS(open, high, low, close):
    # 五日 K 线模式，以上升三法为例，上涨趋势中， 第一日长阳线，中间三日价格在第一日范围内小幅震荡， 第五日长阳线，收盘价高于第一日收盘价，预示股价上升。
    if len(open) < 5:
        return 0
    if close[0] > open[0] and close[1] > open[1] and close[1] < close[0] and close[2] > open[2] and close[2] < close[
        0] and close[3] > open[3] and close[3] < close[0] and close[4] > open[4] and close[4] > close[0]:
        return 100
    return 0


def CDLSEPARATINGLINES(open, high, low, close):
    # 二日 K 线模式，上涨趋势中，第一日阴线，第二日阳线， 第二日开盘价与第一日相同且为最低价，预示着趋势继续。
    if len(open) < 2:
        return 0
    if close[0] > open[0] and open[1] == close[0] and close[1] > open[1]:
        return 100
    return 0


def CDLSHOOTINGSTAR(open, high, low, close):
    # 一日 K 线模式，上影线至少为实体长度两倍， 没有下影线，预示着股价下跌。
    if len(open) < 1:
        return 0
    if close[0] < open[0] and high[0] - close[0] > 2 * (open[0] - close[0]) and low[0] == close[0]:
        return -100
    return 0


def CDLSHORTLINE(open, high, low, close):
    # 一日 K 线模式，实体短，无上下影线。
    if len(open) < 1:
        return 0
    if (close[0] - open[0]) < 0.3 * (high[0] - low[0]) and high[0] == close[0] and low[0] == open[0]:
        return 100
    return 0


def CDLSPINNINGTOP(open, high, low, close):
    # 一日 K 线，实体小。
    if len(open) < 1:
        return 0
    if (close[0] - open[0]) < 0.3 * (high[0] - low[0]):
        return 100
    return 0


def CDLSTALLEDPATTERN(open, high, low, close):
    # 三日 K 线模式，上涨趋势中，第二日长阳线， 第三日开盘于前一日收盘价附近，短阳线，预示着上涨结束。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] > open[1] and close[1] > close[0] and open[2] > close[1] and close[2] > open[
        2] and close[2] < close[1]:
        return -100
    return 0


def CDLSTICKSANDWICH(open, high, low, close):
    # 三日 K 线模式，第一日长阴线，第二日阳线，开盘价高于前一日收盘价， 第三日开盘价高于前两日最高价，收盘价于第一日收盘价相同。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and open[1] > close[0] and close[1] > open[1] and open[2] > max(open[1], close[1]) and close[
        2] == close[0]:
        return 100
    return 0


def CDLTAKURI(open, high, low, close):
    # 一日 K 线模式，大致与蜻蜓十字相同，下影线长度长。
    if len(open) < 1:
        return 0
    if abs(close[0] - open[0]) < 0.1 * (high[0] - low[0]) and low[0] < open[0] and high[0] == close[0]:
        return 100
    return 0


def CDLTASUKIGAP(open, high, low, close):
    # 三日 K 线模式，分上涨和下跌，以上升为例， 前两日阳线，第二日跳空，第三日阴线，收盘价于缺口中，上升趋势持续。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and close[1] > open[1] and open[1] > close[0] and close[2] < open[2] and close[2] > close[0]:
        return 100
    return 0


def CDLTHRUSTING(open, high, low, close):
    # 二日 K 线模式，与颈上线类似，下跌趋势中，第一日长阴线，第二日开盘价跳空， 收盘价略低于前一日实体中部，与颈上线相比实体较长，预示着趋势持续。
    if len(open) < 2:
        return 0
    if close[0] < open[0] and open[1] < close[0] and close[1] < (open[0] + close[0]) / 2 and close[1] > close[0]:
        return -100
    return 0


def CDLTRISTAR(open, high, low, close):
    # 三日 K 线模式，由三个十字组成， 第二日十字必须高于或者低于第一日和第三日，预示着反转。
    if len(open) < 3:
        return 0
    if abs(close[0] - open[0]) < 0.1 * (high[0] - low[0]) and abs(close[1] - open[1]) < 0.1 * (
            high[1] - low[1]) and abs(close[2] - open[2]) < 0.1 * (high[2] - low[2]) and (
            high[1] > high[0] and high[1] > high[2]) or (low[1] < low[0] and low[1] < low[2]):
        return 1
    return 0


def CDLUNIQUE3RIVER(open, high, low, close):
    # 三日 K 线模式，下跌趋势中，第一日长阴线，第二日为锤头，最低价创新低，第三日开盘价低于第二日收盘价，收阳线， 收盘价不高于第二日收盘价，预示着反转，第二日下影线越长可能性越大。
    if len(open) < 3:
        return 0
    if close[0] < open[0] and close[1] > open[1] and low[1] < low[0] and open[2] < close[1] and close[2] > open[2] and \
            close[2] < close[1]:
        return 100
    return 0


def CDLUPSIDEGAP2CROWS(open, high, low, close):
    # 三日 K 线模式，第一日阳线，第二日跳空以高于第一日最高价开盘， 收阴线，第三日开盘价高于第二日，收阴线，与第一日比仍有缺口。
    if len(open) < 3:
        return 0
    if close[0] > open[0] and open[1] > high[0] and close[1] < open[1] and open[2] > close[1] and close[2] < open[2] and \
            open[2] > high[0]:
        return -100
    return 0


def CDLXSIDEGAP3METHODS(open, high, low, close):
    # 五日 K 线模式，以上升跳空三法为例，上涨趋势中，第一日长阳线，第二日短阳线，第三日跳空阳线，第四日阴线，开盘价与收盘价于前两日实体内， 第五日长阳线，收盘价高于第一日收盘价，预示股价上升。
    if len(open) < 5:
        return 0
    if close[0] > open[0] and close[1] > open[1] and close[1] < close[0] and open[2] > close[1] and close[2] > open[
        2] and close[3] < open[3] and open[3] < close[1] and close[3] < close[1] and close[4] > open[4] and close[4] > \
            close[0]:
        return 100
    return 0
