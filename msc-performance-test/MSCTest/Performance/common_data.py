#!/usr/bin/env python3
# @Time    : 2022/03/31
# @Author  : Cui Maiqin

import re
import json
import os
from constant import *
from util.test_logger import logger
from util.json_helper import dumpJsonToFile, loadJsonFromFile

class commonData():
    """
    测试需要的公用数据以及数据转换的方法
    """
    CASE_DICT = CASE_NAME_DICT

    def write_file(self, data):
        filePath = "./result/fp_fsp_result.json"
        result = loadJsonFromFile(filePath, [])
        result.append(data)
        dumpJsonToFile(result, filePath)
