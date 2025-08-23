#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os

from util.helper import shell


def find_adb():
    if 'ANDROID_HOME' not in os.environ.keys():
        raise FileNotFoundError('请安装 Android SDK 并设置 ANDROID_HOME 环境变量')
    return os.path.join(os.environ['ANDROID_HOME'], 'platform-tools', 'adb')


def get_android_sys_info(device_id, name):
    return shell([find_adb(), '-s', device_id, 'shell', 'getprop', name])


def get_android_build_version(device_id):
    version = get_android_sys_info(device_id, 'ro.build.version.release')
    if not version:
        return 0
    return version


def get_android_marketing_name(device_id):
    name = None
    brand = get_android_sys_info(device_id, 'ro.product.brand')
    if 'xiaomi' == brand.lower():
        name = get_android_sys_info(device_id, 'ro.product.model')
    elif 'huawei' == brand.lower():
        name = get_android_sys_info(device_id, 'ro.config.marketing_name')
    if not name:
        return 'Unknown'
    return name
