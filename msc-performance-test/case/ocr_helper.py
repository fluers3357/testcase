#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/29 2:05 下午
# @Author  : siyue
# @Site    : 
# @File    : ocr_helper.py
# @Software: PyCharm
import os
import time

import cv2
import logging
from paddleocr import PaddleOCR
from paddleocr import paddleocr
from util.test_logger import logger


class OCRHelper(object):
    def __init__(self):
        self.paddle_ocr = PaddleOCR(use_angle_cls=True, lang="ch")
        paddleocr.logging.disable(logging.DEBUG)

    def find_text(self, find_text, screenshot_path, is_rectangle=False):
        """
        通过OCR方式在图片中寻找文字坐标
        :param is_rectangle:
        :param find_text:
        :param screenshot_path:
        :return:找到了返回文字所在的矩形区域中间点坐标  没找到返回None
        """
        if not os.path.exists(screenshot_path):
            logger.info(screenshot_path)
            logger.info("截图不存在")
            exit(0)
        image = cv2.imread(screenshot_path)
        result = self.paddle_ocr.ocr(screenshot_path, cls=True)
        for line in result:
            if line[1][0] == find_text and float(line[1][1]) > 0.75:
                left_top = line[0][0]
                right_top = line[0][1]
                right_down = line[0][2]
                left_down = line[0][3]
                get_x = (left_top[0] + right_top[0]) / 2
                get_y = (left_top[1] + left_down[1]) / 2
                # 在把获取到的位置转换为比例
                hh, ww = image.shape[:2]
                if is_rectangle:
                    return int(left_top[0]), int(left_top[1]), int(right_down[0]), int(right_down[1])
                else:
                    return get_x / ww, get_y / hh
            else:
                continue
        return None, None

    def find_text_position_by_ocr(self, find_text, screenshot_path):
        """
        :param find_text:
        :param screenshot_path:
        :return: 找到了返回文字所在的矩形区域
        """
        return self.find_text(find_text, screenshot_path, is_rectangle=True)

    def find_text_similarity_by_ocr(self, find_text, screenshot_path):
        result = self.paddle_ocr.ocr(screenshot_path, cls=True)
        for line in result:
            if line[1][0] == find_text:
                return line[0], float(line[1][1])
        return None, 0

    def find_text_coordinate_by_ocr(self, find_text, screenshot_path):
        """
        :param find_text:
        :param screenshot_path:
        :return: 找到了返回文字所在的矩形区域中间位置坐标
        """
        return self.find_text(find_text, screenshot_path)

    def is_have_text(self, screenshot_path):
        result = self.paddle_ocr.ocr(screenshot_path, cls=True)
        if len(result) > 0:
            return True
        else:
            return False

    def find_text_in_pic_ocr(self, find_text, screenshot_path):
        result = self.paddle_ocr.ocr(screenshot_path, cls=True)
        for line in result:
            if find_text in line[1][0]:
                return True
        return False


if __name__ == '__main__':
    print(time.time())
    OC = OCRHelper()
    OC.find_text_coordinate_by_ocr("321", "/Users/siyue/2.15ios/name/good_case/00137.jpeg")
    print(time.time())
    pass
