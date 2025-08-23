#!/usr/bin/env python3
# @Time    : 2022/07/11
# @Author  : Cui Maiqin

from util.json_helper import dumpJsonToFile, loadJsonFromFile

class commonData():
    #顺序依次为操作，滑动方向，距离，次数
    speed_level = [8000, 5000, 2000, 500]
    speed_level_android = [6400, 4000, 1600, 400]
    action_config = []
    timeDic = []

    def write_file(self, data, filePath):
        result = loadJsonFromFile(filePath, [])
        result.append(data)
        dumpJsonToFile(result, filePath)