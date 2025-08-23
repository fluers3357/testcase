#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import json
import time

from constant import *
from util.test_logger import logger
from util.http_client import HttpClient


class HpxBuilder:
    def __init__(self, os, branch, module_list):
        self.build_url = 'https://hpx.sankuai.com/api/open/build'
        self.package_url = 'https://hpx.sankuai.com/api/open/getAppPackageInfo'
        self.token = '4132FC363C1333C229E0B8FB535C3B9C'  # nano
        self.os = os
        self.branch = branch
        self.module_list = module_list
        self.infos = []
        self.build_numbers = []
        self.headers = {'Content-type': 'application/json', 'Authorization': self.token}
        self.timeout = 60 * 60  # 1 hour
        self.build_timestamp = None
        self.appName = None

    def _pre_build(self):
        if self.os.lower() == DEVICE_TYPE_ANDROID.lower():
            self.appName = ANDROID_MEITUAN_APP_NAME
            build_type = '功能测试包-Release包'
        elif self.os.lower() == DEVICE_TYPE_IOS.lower():
            self.appName = IOS_MEITUAN_APP_NAME
            build_type = 'ReleaseTest打包'
        else:
            raise SystemError
        data = {
            'os': self.os,
            'appName': self.appName,
            'buildTypeName': build_type,
            'branch': self.branch,
            'messageReceivers': ['huohekai', 'xuliya02', 'wuyanyan04'],
            'messageContent': 'nano test',
        }
        self.infos.append(data.copy())
        modules = json.loads(self.module_list)
        if modules:
            for m in modules:
                m['type'] = 'version'
        data['integrationList'] = modules
        self.infos.append(data.copy())
        logger.info(json.dumps(self.infos))

    def get_package_info(self, build_number):
        resp = HttpClient.get(url=self.package_url, headers=self.headers,
                              params={'appName': self.appName, 'buildNumber': build_number})
        if resp['status'] == 1:
            return resp['data']
        return None

    def get_build_status(self):
        status = []
        for bn in self.build_numbers:
            data = self.get_package_info(bn)
            if data:
                status.append(data['status'])
        return status

    def wait_for_package(self):
        if not self.infos:
            return
        while True:
            now = time.time()
            if now - self.build_timestamp > self.timeout:
                logger.error(f'build task timeout')
                raise SystemError
            status = self.get_build_status()
            logger.info(str(status))
            if STATUS_BUILD_FAILED in status or STATUS_BUILD_CANCELED in status:
                logger.error(f'build task error')
                raise SystemError
            if STATUS_PENDING in status:
                self.build_timestamp = time.time()
            if all(s == STATUS_BUILD_SUCCESS for s in status):
                break
            time.sleep(60)

    def get_packages(self):
        packages = []
        for bn in self.build_numbers:
            data = self.get_package_info(bn)
            if data:
                if self.os.lower() == DEVICE_TYPE_ANDROID.lower():
                    apk = data['artifactInfo']['app_download_url']
                    logger.info(apk)
                    packages.append(apk)
                elif self.os.lower() == DEVICE_TYPE_IOS.lower():
                    ipa = data['artifactInfo']['resigned_ipa_path']
                    logger.info(ipa)
                    packages.append(ipa)
        return packages

    def build_package(self):
        self.build_timestamp = time.time()
        for data in self.infos:
            resp_json = HttpClient.post(self.build_url, self.headers, data)
            if resp_json['status'] == 1:
                self.build_numbers.append(resp_json['data']['buildNumber'])
            else:
                logger.error(json.dumps(resp_json))
                raise SystemError

    def build(self):
        self._pre_build()
        self.build_package()
        self.wait_for_package()
        return self.get_packages()


if __name__ == '__main__':
    module_list = '[{"excludes":[],"name":"SAKPlatformBusinessChannel","action":"update","tagNameList":["业务组件"],"version":"11.11.212"}]'
    builder = HpxBuilder('ios', 'release/11.11.200', module_list)
    builder.build()
