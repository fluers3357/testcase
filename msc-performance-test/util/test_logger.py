#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""


import logging

from constant import DEBUG

logger = logging.getLogger(__name__)
format_str = '%(asctime)s - %(filename)s - line:%(lineno)d - %(funcName)s - %(levelname)s: %(message)s'
level = logging.DEBUG

if DEBUG:
    logging.basicConfig(level=level, format=format_str)
else:
    formatter = logging.Formatter(format_str)

    fileHandler = logging.FileHandler('test_log.log', mode='a')
    fileHandler.setLevel(level)
    fileHandler.setFormatter(formatter)
    # 强制刷新缓冲区，确保日志及时写入
    fileHandler.flush()

    consoleHandler = logging.StreamHandler()
    consoleHandler.setLevel(level)
    consoleHandler.setFormatter(formatter)

    logger.setLevel(level)
    logger.addHandler(fileHandler)
    logger.addHandler(consoleHandler)

