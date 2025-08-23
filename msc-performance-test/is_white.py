#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/6/27 3:21 下午
# @Author  : siyue
# @Site    : 
# @File    : is_white.py
# @Software: PyCharm
import os

import cv2
import numpy as np
from constant import *

from case.common_func import get_project_path


def find_rect_color(cropped, index):
    """ 判断一个图片是否是纯色图 """
    # 将图片转换为HSV颜色空间
    hsv = cv2.cvtColor(cropped, cv2.COLOR_BGR2HSV)

    # 计算图片的标准差色调、饱和度和亮度
    std_hue = np.std(hsv[:, :, 0])
    std_sat = np.std(hsv[:, :, 1])
    std_val = np.std(hsv[:, :, 2])

    # 如果标准差小于某个阈值（例如5），则认为该图片是纯色图
    if std_hue < 5 and std_sat < 5 and std_val < 5:
        print("The {}th rect is pure color".format(index))
        return True
    else:
        return False

def is_white_img(file_path):
    """
    返回是否白屏
    """
    img = cv2.imread(file_path)
    image_height = img.shape[0]
    image_width = img.shape[1]
    rect_height = int(image_height / 3)
    rect_width = int(image_width / 3)
    index = 0
    for i in range(2, -1, -1):
        for j in range(2, -1, -1):
            cropped = img[i * rect_height:(i + 1) * rect_height, j * rect_width: (j + 1) * rect_width]
            if find_rect_color(cropped, i*3+j):
                index += 1
    if index >= 3:
        return True
    else:
        return False


def find_all_round(style):
    local_data_path = get_project_path() + "/result/"
    dict_img_test = {}
    if os.path.isdir(local_data_path + style):
        test_data_path = local_data_path + style + "/"
        rounds = os.listdir(test_data_path)
        rounds.sort()
        for round_name in rounds:
            if os.path.exists(test_data_path + round_name + "/teardown.png"):
                dict_img_test[round_name] = is_white_img(test_data_path + round_name + "/teardown.png")
            else:
                dict_img_test[round_name] = None
    return dict_img_test


def get_image_type():
    folder = [TEST_GROUP, BASE_GROUP]
    arr = {}
    for name in folder:
        arr[name] = find_all_round(name)
    return arr


if __name__ == '__main__':
    pass
