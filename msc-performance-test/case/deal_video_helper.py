#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/28 4:52 下午
# @Author  : siyue
# @Site    : 
# @File    : deal_video_helper.py
# @Software: PyCharm
import os
import subprocess
from shutil import copyfile

import sys

sys.path.append(os.path.dirname(sys.path[0]))


class DealVideoHelper(object):
    def __init__(self):
        pass

    @staticmethod
    def split_video(video_path, frame_limit=30):
        split_file_path = video_path.split(".")[0]
        os.system("mkdir " + split_file_path)
        split_sh = "ffmpeg -i " + video_path + " -r " + str(frame_limit) + " " + split_file_path + "/%04d.png"
        os.system(split_sh)
        return split_file_path

    @staticmethod
    def combination_video(video_path1, video_path2, direction="vertical"):
        combination_file = video_path1.split(".")[0] + "_" + video_path2.split("/")[-1].split(".")[0] + ".mp4"
        if direction == "vertical":
            direction_sh = " -lavfi vstack -vsync 2 "
        else:
            direction_sh = " -lavfi hstack -vsync 2 "
        combination_sh = "ffmpeg -i " + video_path1 + " -i " + video_path2 + direction_sh + combination_file
        os.system(combination_sh)
        return combination_file

    @staticmethod
    def slow_video(video_path, slow_rate=5.0):
        slow_path = video_path.split(".")[0] + "slow.mp4"
        slow_sh = "ffmpeg -i " + video_path + " -filter:v 'setpts=" + str(slow_rate) + "*PTS' -vsync 2 " + slow_path
        os.system(slow_sh)
        return slow_path

    @staticmethod
    def cut_video(video_path, cut_time=2):
        """
        ffmpeg -ss [start] -t [duration] -i [in].mp4  -c:v libx264 -c:a aac -strict experimental -b:a 98k [out].mp4
        :param cut_time:
        :param video_path:
        :return:
        """

        copyfile(video_path, video_path.split(".")[0] + "temp.mp4")
        os.remove(video_path)
        cut_sh = "ffmpeg  -i " + video_path.split(".")[
            0] + "temp.mp4" + " -ss 00:00:0" + str(
            cut_time) + " -c:v libx264 -c:a aac -strict experimental -b:a 98k " + video_path
        os.system(cut_sh)
        os.remove(video_path.split(".")[0] + "temp.mp4")

    @staticmethod
    def image_2_video(video_path, frame_limit=30):
        """ffmpeg -loop 1 -f image2 -i /Users/%04d.jpeg -vcodec libx264 -r 20 -t 10 test.mp4"""
        # 重新生成视频，按照点击的节点开始
        os.system("rm " + video_path + ".mp4")
        cmd = "ffmpeg -loop 1 -f image2 " + " -i " + video_path + "/%04d.png -r " + str(
            frame_limit) + " -t 10 " + video_path + ".mp4"
        os.system(cmd)


if __name__ == '__main__':
    DealVideoHelper.image_2_video("/Users/siyue/Downloads/321/meituan_case1_warm_start_android_2022-06-05-15-25-32-1",
                                  60)
