#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/27 11:49 上午
# @Author  : siyue
# @Site    :
# @File    : find_fsp_helper.py
# @Software: PyCharm
import glob
import time

import cv2
import numpy as np

from case.deal_video_helper import DealVideoHelper
from case.ocr_helper import OCRHelper
from util.test_logger import logger

RESOLUTION = (750, 1334)


class findFSPHelper:

    def __init__(self):
        self.OCR = OCRHelper()
        self.split_time = 30

    def find_rect_color(self, find_image):
        img = find_image
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # cv2.threshold (源图片, 阈值, 填充色, 阈值类型)
        # 取230是因为美团的占位图的颜色为230
        ret, binary = cv2.threshold(gray, 230, 255, 0)

        black_count_np = np.sum(binary == 0)
        white_count_np = np.sum(binary == 255)
        # cv2.imwrite("test.png", binary)
        # 如果黑色占比>0.03  那就认为是有元素填充
        # print("黑色占比比例：", end=" ")
        # print(float(black_count_np / (white_count_np + black_count_np)))
        # 黑色占比大于0.99认为是黑屏
        if float(black_count_np / (white_count_np + black_count_np)) > 0.999:
            return False
        if float(black_count_np / (white_count_np + black_count_np)) > 0.04:
            return True
        else:
            if self.OCR.is_have_text(find_image):
                logger.info("ocr")
                return True
            else:
                return False

    def find_white_img(self, file_path):
        img = cv2.imread(file_path)
        image_height = img.shape[0]
        image_width = img.shape[1]
        rect_height = int(image_height / 3)
        rect_width = int(image_width / 3)

        for i in range(2, -1, -1):
            for j in range(2, -1, -1):
                cropped = img[i * rect_height:(i + 1) * rect_height, j * rect_width: (j + 1) * rect_width]
                # cv2.imwrite("save_" + str(i) + str(j) + ".png", cropped)
                if self.find_rect_color(cropped) is False:
                    return True
        return False

    def split_pic_find_fsp(self, file_path):
        img = cv2.imread(file_path)
        image_height = img.shape[0]
        image_width = img.shape[1]
        rect_height = int(image_height / 6)
        rect_width = int(image_width / 3)
        # print(rect_height)
        # print(rect_width)
        false_count = 0
        for i in range(5, -1, -1):
            for j in range(2, -1, -1):
                cropped = img[i * rect_height:(i + 1) * rect_height, j * rect_width: (j + 1) * rect_width]
                # cv2.imwrite("save_" + str(i) + str(j) + ".png", cropped)
                if self.find_rect_color(cropped) is False:
                    false_count += 1
                if false_count >= 2:
                    logger.info(file_path)
                    logger.info("未达到FSP")
                    return False
        if false_count >= 2:
            logger.info(file_path)
            logger.info("未达到FSP")
            return False
        else:
            logger.info(file_path)
            logger.info("达到FSP")
            return True

    def find_ios_start_image(self, find_path):
        # 如果当前屏幕有美团，那就是第一次不一致的点
        # 如果当前屏幕没有美团，识别到第一次不一致的点之后向后跳10张图
        first_pic_have_meituan = self.OCR.find_text_in_pic_ocr("美团", find_path[0])
        skip_image = 10
        need_skip = False
        for i in range(0, len(find_path)):
            if need_skip:
                skip_image -= 1
                if skip_image == 0:
                    logger.info("首张有美团，跳过")
                    need_skip = False
                continue
            img = cv2.imread(find_path[i])
            image_height = img.shape[0]
            image_width = img.shape[1]
            gray_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            ret, binary = cv2.threshold(gray_image, 230, 255, 0)
            left_point = binary[0][1]
            right_point = binary[0][image_width - 1]
            if left_point != right_point:
                if first_pic_have_meituan:
                    return find_path[i - 1]
                else:
                    need_skip = True
                    first_pic_have_meituan = True
        logger.info("没找到FSP起点图，返回首张")
        return find_path[0]

    def find_ios_start_image_test_package(self, find_path):
        # 默认从80张开始,跳过美团首页阶段
        for i in range(80, len(find_path) - 1):
            logger.info("find_start_image")
            logger.info(find_path[i])
            result = self.OCR.find_text_in_pic_ocr("Connect to", find_path[i])
            if result:
                return find_path[i]
            else:
                continue
        return find_path[0]

    def find_android_start_image(self, find_path):
        for i in range(0, len(find_path) - 1):
            img_head = cv2.imread(find_path[i])
            img_find = cv2.imread(find_path[i + 1])
            result = cv2.absdiff(img_head, img_find)
            gray = cv2.cvtColor(result, cv2.COLOR_BGR2GRAY)
            ret, binary = cv2.threshold(gray, 150, 255, cv2.THRESH_TOZERO)
            black_count = np.sum(binary <= 50)
            white_count = np.sum(binary >= 245)
            gray_count = np.sum(binary >= 0) - black_count - white_count
            if float((white_count + gray_count) / (white_count + black_count + gray_count)) > 0.03:
                return find_path[i]
        return find_path[0]

    def find_start_image(self, find_path, is_ios=False):
        """
        :param find_path:
        :param is_ios
        :return:  找到的开始图片，如果没找到认为是第一张是开始
        """
        if is_ios:
            return self.find_ios_start_image(find_path)
        else:
            return self.find_android_start_image(find_path)

    def FlannMatchPic(self, small_img, big_img):
        img1 = cv2.resize(cv2.imread(small_img, cv2.IMREAD_GRAYSCALE), RESOLUTION,
                          interpolation=cv2.INTER_LANCZOS4)
        img2 = cv2.imread(big_img, cv2.IMREAD_GRAYSCALE)  # 读取第二个图像（大图像）

        sift = cv2.SIFT_create()  # 创建sift检测器
        kp1, des1 = sift.detectAndCompute(img1, None)
        kp2, des2 = sift.detectAndCompute(img2, None)
        # 创建设置FLAAN匹配
        FLANN_INDEX_KDTREE = 0
        index_params = dict(algorithm=FLANN_INDEX_KDTREE, trees=5)
        search_params = dict(checks=50)
        flann = cv2.FlannBasedMatcher(index_params, search_params)
        mathces = flann.knnMatch(des1, des2, k=2)
        good = []
        # 过滤不合格的匹配结果，大于0.5的都舍弃
        for m, n in mathces:
            if m.distance < 0.5 * n.distance:
                good.append(m)
        if len(good) > 500:
            return False
        else:
            return True

    def binarySearch(self, arr, l, r):
        # 基本判断
        if r >= l:
            mid = int(l + (r - l) / 2)
            # 刚好为第一个true
            search_result = self.split_pic_find_fsp(arr[mid])
            if search_result and not self.split_pic_find_fsp(arr[mid - 1]):
                return mid
                # 为true,找左边
            elif search_result:
                return self.binarySearch(arr, l, mid - 1)
                # 为false,找右边
            elif not search_result:
                return self.binarySearch(arr, mid + 1, r)
        else:
            # 不存在
            return -1

    def find_fsp(self, video_path, is_ios=False):
        DealVideoHelper.split_video(video_path)
        test_pic_path = video_path.split(".")[0]
        start_time = time.time()
        files = [f for f in glob.glob(test_pic_path + "/*.png")]
        files.sort()
        start_image_path = self.find_start_image(files, is_ios)
        logger.info(start_image_path)
        index = (files.index(start_image_path))
        del files[0:index + 5]
        fsp_image_path = files[0]
        find_fsp = False
        # 改为递归查找，优化速度
        index = self.binarySearch(files, 0, len(files)-1)
        if index != -1:
            fsp_image_path = files[index]
        if fsp_image_path != files[0]:
            find_fsp = True
        logger.info("开始图:%s" % start_image_path)
        logger.info("FSP图:%s" % fsp_image_path)

        if not find_fsp:
            fsp_time = -1
            fsp_image_path = None
        else:
            fsp_time = (float(fsp_image_path.split("/")[-1].split(".")[0]) - float(
                start_image_path.split("/")[-1].split(".")[0])) * float(1 / self.split_time)
            logger.info(fsp_time)

        return {"start_image": start_image_path, "fsp_image": fsp_image_path, "fsp_time": fsp_time}

    def find_ios_fsp(self, video_path):
        return self.find_fsp(video_path, is_ios=True)

    def find_android_fsp(self, video_path):
        return self.find_fsp(video_path)


if __name__ == '__main__':
    findHelper = findFSPHelper()
    findHelper.find_fsp("/Users/siyue/Downloads/recordPath/android_12_3_200_201890_64_1661411842062.mp4")
    # files = [f for f in
    #          glob.glob("/Users/siyue/msc-performance-test/recordPath/ios_12_2_201_144540_1659945816403" + "/*.png")]
    # files.sort()
    # findHelper.find_start_image(files, is_ios=True)
    # findHelper.split_pic_find_fsp("/Users/siyue/msc-performance-test/case/recordPath/android_1659497804473/0067.png")
    # findHelper.find_fsp("/Users/siyue/msc-performance-test/recordPath/ios_1659613072251/", True)
    # img = cv2.imread("./save_40.png")
    # print(findHelper.find_rect_color(img))
    # print(findHelper.split_pic_find_fsp("/Users/siyue/msc-performance-test/recordPath/ios_1659612885652/0157.png"))
