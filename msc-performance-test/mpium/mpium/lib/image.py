# import
import re
from os import mkdir
from time import time

from cv2 import \
    imwrite, imread, cvtColor, threshold, findContours, boundingRect, rectangle, \
    contourArea, inRange, hconcat, putText, matchTemplate, minMaxLoc, line, \
    COLOR_RGB2GRAY, COLOR_BGR2RGB, COLOR_RGB2BGR, COLOR_GRAY2RGB, \
    THRESH_BINARY_INV, THRESH_OTSU, RETR_EXTERNAL, CHAIN_APPROX_SIMPLE, IMWRITE_PNG_COMPRESSION, TM_SQDIFF, FONT_ITALIC
from imageio import mimsave
from numpy import array, zeros, uint8
from skimage.metrics import structural_similarity as ssim


# from skimage.io import imshow, show

# fix cnts 不同的 opencv 版本 cnts 的数据不同
def fixCnts(cnts):
    if len(cnts) == 2:
        return cnts[0]
    elif len(cnts) == 3:
        return cnts[1]
    else:
        raise Exception("Cnts 数据结构不对")


# 获取参数
def get(options, key, value):
    if key in options:
        return options[key]
    else:
        return value


# 计算面积
def enough(c, miniArea):
    if contourArea(c) > miniArea:
        return True
    else:
        return False


# 计算长度
def computeNum(variate, total, rpx, vh):
    if isinstance(variate, str):
        # 处理有单位的字符转
        matchObj = re.match(r'^(\-?)(\d+)(rpx|vh)?$', variate, re.M | re.I)
        if matchObj:
            pn = matchObj.group(1)
            num = matchObj.group(2)
            unit = matchObj.group(3)
            res = int(num);
            # 处理 rpx
            if unit == "rpx":
                res = res * rpx
            # 处理 vh
            elif unit == "vh":
                res = res * vh
            # 处理负号
            if pn == '-':
                res = total - res
        return int(res)
    else:
        # 处理数据
        res = variate
        # 绝对值小于等于 1，按百分比处理
        if variate <= 1 and variate >= -1:
            res = res * total
        # 小于 0，从终点算
        if res < 0:
            res = total + res
        return int(res)


# 转化 Area 位置
def computeArea(area, width, height, rpx, vh):
    x1 = computeNum(area[0][0], width, rpx, vh)
    y1 = computeNum(area[0][1], height, rpx, vh)
    x2 = computeNum(area[1][0], width, rpx, vh)
    y2 = computeNum(area[1][1], height, rpx, vh)
    return ((x1, y1), (x2, y2));


# 比较图片
def compareImages(options):
    source = options["source"]  # 基准图片
    target = options["target"]  # 目标图片
    crop = get(options, "crop", ((0, 0), (1, 1)))  # 剪裁 ((x1, y1), (x2, y2))
    ignoreAreas = get(options, "ignoreAreas", [])  # 忽略的区域 [((x1, y1), (x2, y2))]
    # 位置支持：正数、负数、百分比、rpx 单位、vh 单位
    minArea = get(options, "minArea", 100)  # 最小标注面积，过小差异忽略
    rectColor = get(options, "rectColor", (255, 0, 0))  # 线框颜色
    rectWidth = get(options, "rectWidth", 2)  # 线框宽度
    diffMaskColor = get(options, "diffMaskColor", (0, 255, 0))  # Diff Mask 颜色
    dist = get(options, "dist", "./dist")  # 输出目录

    outputDist = dist + "/" + str(round(time() * 1000)) + "/"
    sourceOut = outputDist + 'source.png'
    targetOut = outputDist + 'target.png'
    sourceMarkOut = outputDist + 'sourceMark.png'
    targetMarkOut = outputDist + 'targetMark.png'
    targetDiffMark = outputDist + 'targetDiffMark.png'
    diffOut = outputDist + 'diff.png'
    resultOut = outputDist + 'result.gif'

    # 加载图片
    # cv2 的 imread 读的是 BGR 颜色，所以转一下，颜色才正常
    imageS = cvtColor(imread(source), COLOR_BGR2RGB)
    imageT = cvtColor(imread(target), COLOR_BGR2RGB)

    # Size 不一致，直接抛错
    if imageS.shape[0] != imageT.shape[0] or imageS.shape[1] != imageT.shape[1]:
        raise Exception("图片 Size 不一致")

    # 常量
    width = imageS.shape[1]  # 图片宽度
    height = imageS.shape[0]  # 图片高度
    rpx = width / 750  # 一单位的 rpx
    vh = height / 100  # 一单位的 vh

    # 裁剪图片
    crop = computeArea(crop, width, height, rpx, vh)
    imageS = imageS[crop[0][1]:crop[1][1], crop[0][0]:crop[1][0]]
    imageT = imageT[crop[0][1]:crop[1][1], crop[0][0]:crop[1][0]]

    # 保存一张原图
    imageSo = imageS.copy()
    imageTo = imageT.copy()

    # 用于涂黑的图
    imageSc = imageS.copy()
    imageTc = imageT.copy()

    # 忽略的区域涂黑
    for area in ignoreAreas:
        (start, end) = computeArea(area, width, height, rpx, vh)
        rectangle(imageSc, start, end, (0, 0, 0), -1)
        rectangle(imageTc, start, end, (0, 0, 0), -1)

    # 将图片灰度
    grayS = cvtColor(imageSc, COLOR_RGB2GRAY)
    grayT = cvtColor(imageTc, COLOR_RGB2GRAY)

    # 计算相似度和差异
    (score, diff) = ssim(grayS, grayT, full=True)

    # 生成差异区域图
    diff = (diff * 255).astype("uint8")

    # 找到差异区域的矩形
    thresh = threshold(diff, 0, 255, THRESH_BINARY_INV | THRESH_OTSU)[1]
    cnts = findContours(thresh.copy(), RETR_EXTERNAL, CHAIN_APPROX_SIMPLE)

    # fix 结果
    cnts = fixCnts(cnts)

    # 找出面积最大足够大的矩形
    if len(cnts) > 0:
        arr_index = array([enough(c, minArea) for c in cnts])
        cnts = array(cnts)[arr_index]

    # 画矩形
    for c in cnts:
        (x, y, w, h) = boundingRect(c)
        rectangle(imageS, (x, y), (x + w, y + h), rectColor, rectWidth)
        rectangle(imageT, (x, y), (x + w, y + h), rectColor, rectWidth)

    # 输出图片
    mkdir(outputDist)
    imwrite(sourceOut, cvtColor(imageSo, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
    imwrite(targetOut, cvtColor(imageTo, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
    imwrite(sourceMarkOut, cvtColor(imageS, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
    imwrite(targetMarkOut, cvtColor(imageT, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
    imwrite(diffOut, cvtColor(diff, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
    imwrite(sourceMarkOut, cvtColor(imageS, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])

    # 制作 Diff Mask
    targetMask = imageTo.copy()
    diffMask = cvtColor(imread(diffOut), COLOR_BGR2RGB)
    black = array([0, 0, 0])
    white = array([200, 200, 200])
    mask = inRange(diffMask, black, white)
    targetMask[mask > 0] = diffMaskColor

    # 输出 Diff Mask
    imwrite(targetDiffMark, cvtColor(targetMask, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])

    # 生成 Gif
    I = cvtColor(zeros((height, 10), dtype=uint8), COLOR_GRAY2RGB)  # 黑色分割线
    iSo = imageSo.copy()
    iTo = imageTo.copy()
    tm = targetMask.copy()
    # putText(iSo, 'Source', (int(width / 2) - 120, 80), FONT_HERSHEY_COMPLEX, 2.0, (200, 100, 200), 5)
    # putText(iTo, 'Target', (int(width / 2) - 120, 80), FONT_HERSHEY_COMPLEX, 2.0, (100, 200, 200), 5)
    # putText(tm, 'Target', (int(width / 2) - 120, 80), FONT_HERSHEY_COMPLEX, 2.0, (100, 200, 200), 5)

    # 制作 Diff
    mimsave(resultOut, [
        hconcat([iTo]),  # 第一帧
        hconcat([tm])  # 第二帧
    ], 'GIF', duration=0.5)

    return {
        "similarity": score,  # 相似度
        "difference": len(cnts),  # 差异点数量
        "size": {  # 图片 Size
            "width": width,
            "height": height
        },
        "images": {  # 输出图片
            "source": sourceOut,  # 原始图片
            "target": targetOut,  # 目标图片
            "sourceMask": sourceMarkOut,  # 已差异标注的原始图片
            "targetMask": targetMarkOut,  # 已差异标注的目标图片
            "targetDiffMark": targetDiffMark,  # 标记差异区域的目标图片
            "diff": diffOut,  # 差异区域图
            "resultOut": resultOut  # 结果对比图
        }
    }


# 查找图片
"""
source: 基准图片
target: 目标图片
area: 指定搜索区域
areaColor: 搜索区域线框颜色
rectColor: 结果区域线框颜色
dist: 执行输出目录
"""


def searchImage(options):
    source = options["source"]  # 基准图片
    target = options["target"]  # 目标图片
    area = get(options, "area", ((0, 0), (1, 1)))  # 指定搜索区域
    areaColor = get(options, "areaColor", (0, 255, 0))  # 搜索区域线框颜色
    rectColor = get(options, "rectColor", (255, 0, 0))  # 结果区域线框颜色
    rectWidth = get(options, "rectWidth", 1)  # 线框宽度
    dist = get(options, "dist", "./dist")  # 输出目录

    outputDist = dist + "/" + str(round(time() * 1000)) + "/"
    sourceOut = outputDist + 'source.png'
    targetOut = outputDist + 'target.png'
    resultOut = outputDist + 'result.png'

    # 加载图片
    # cv2 的 imread 读的是 BGR 颜色，所以转一下，颜色才正常
    imageS = cvtColor(imread(source), COLOR_BGR2RGB)
    imageT = cvtColor(imread(target), COLOR_BGR2RGB)

    # 存一下原图
    imageSo = imageS.copy()

    # 用于涂黑的图
    imageSc = imageS.copy()

    # 常量
    height = imageS.shape[0]  # 图片高度
    width = imageS.shape[1]  # 图片宽度
    rpx = width / 750  # 一单位的 rpx
    vh = height / 100  # 一单位的 vh

    # 把非选择区域涂黑
    area = computeArea(area, width, height, rpx, vh)
    if area[0][0] > 0:
        rectangle(imageSc, (0, 0), (area[0][0], height), (0, 0, 0), -1)
    if area[0][1] > 0:
        rectangle(imageSc, (0, 0), (width, area[0][1]), (0, 0, 0), -1)
    if area[1][0] < width:
        rectangle(imageSc, (area[1][0], 0), (width, height), (0, 0, 0), -1)
    if area[1][1] < height:
        rectangle(imageSc, (0, area[1][1]), (width, height), (0, 0, 0), -1)

    # 搜图
    result = matchTemplate(imageSc, imageT, TM_SQDIFF)
    min_val, max_val, min_loc, max_loc = minMaxLoc(result)
    x, y = min_loc

    # 计算匹配度
    confidence = (9999999999 - min_val) / 100000000
    altconfidence = 100 - ((min_val / max_val) * 100)

    # Magic Number 属 Google 上大神的经验之谈。

    targetImage = imageS[y:(y + imageT.shape[0]), x:(x + imageT.shape[1])]
    (score, diff) = ssim(imageT, targetImage, full=True, multichannel=True)
    if (altconfidence > 99) or ((confidence > 97) and (altconfidence > 93)) or (
            (confidence > 95.7) and (altconfidence > 96.3)):
        rectangle(imageS, area[0], area[1], areaColor, rectWidth)  # 画搜索区域的框
        rectangle(imageS, (x, y), (x + imageT.shape[1], y + imageT.shape[0]), rectColor, rectWidth)  # 画结果的框
        imwrite(sourceOut, cvtColor(imageSo, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
        imwrite(targetOut, cvtColor(imageT, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
        imwrite(resultOut, cvtColor(imageS, COLOR_RGB2BGR), [int(IMWRITE_PNG_COMPRESSION), 9])
        return {
            "match": True,  # 是否找到图片c
            "similarity": score,
            "postion": {  # 结果位置
                "x": x,
                "y": y
            },
            "size": {  # 图片 Size
                "source": {
                    "width": width,
                    "height": height
                },
                "target": {
                    "width": imageT.shape[1],
                    "height": imageT.shape[0]
                }
            },
            "images": {  # 输出图片
                "source": sourceOut,  # 原始图片
                "target": targetOut,  # 目标图片
                "resultOut": resultOut  # 结果图
            }
        }
    else:
        return {
            "match": False
        }


def cropImage(path, output, area=((0, 0), (1, 1))):
    imageS = imread(path)
    # 常量
    width = imageS.shape[1]  # 图片宽度
    height = imageS.shape[0]  # 图片高度
    rpx = width / 750  # 一单位的 rpx
    vh = height / 100  # 一单位的 vh
    area = computeArea(area, width, height, rpx, vh)
    imageS = imageS[area[0][1]:area[1][1], area[0][0]:area[1][0]]
    imwrite(output, imageS)


def gridImage(path, output):
    imageS = imread(path)
    # 常量
    width = imageS.shape[1]  # 图片宽度
    height = imageS.shape[0]  # 图片高度
    xNum = 1
    yNum = 1
    while yNum < height:
        y = yNum * 100
        line(imageS, (0, y), (width, y), (255, 0, 0))
        putText(imageS, str(yNum), (0, y), FONT_ITALIC, 1.0, (200, 100, 200), 5)
        yNum += 1
    while xNum < width:
        x = xNum * 100
        line(imageS, (x, 0), (x, height), (255, 0, 0))
        putText(imageS, str(xNum), (x, 20), FONT_ITALIC, 1.0, (200, 100, 200), 5)
        xNum += 1
    imwrite(output, imageS)


def getImageSize(path):
    """
    @path 图片文件路径
    @return （width,height)
    """
    imageS = imread(path)
    # 常量
    width = imageS.shape[1]  # 图片宽度
    height = imageS.shape[0]  # 图片高度
    return (width, height)
