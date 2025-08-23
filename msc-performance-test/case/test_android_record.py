#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/28 4:35 下午
# @Author  : siyue
# @Site    : 
# @File    : test_android_record.py
# @Software: PyCharm

import os
import signal
import subprocess
import time

import pytest
from appium import webdriver

from case.android_record import androidRecord, start_scheme
from case.base_startup import BaseStartup

from util.test_logger import logger

from env_config import *


class TestAndroidRecord(BaseStartup):

    @pytest.fixture(scope='session')
    def driver(self, connect, device_id, appPackage, appActivity):
        _, port = connect
        caps = {'platformName': 'Android', 'platformVersion': '10', 'deviceName': 'Android', 'udid': device_id,
                'appPackage': appPackage, 'appActivity': appActivity, 'noReset': True,
                'androidInstallTimeout': DEFAULT_LONG_TIMEOUT, 'adbExecTimeout': DEFAULT_SHORT_TIMEOUT,
                'newCommandTimeout': DEFAULT_SHORT_TIMEOUT, 'autoLaunch': False,
                'optionalIntentArguments': ANDROID_MEITUAN_ENV}
        server_url = f'http://localhost:{port}/wd/hub'
        driver = webdriver.Remote(command_executor=server_url, desired_capabilities=caps)
        set_webdriver_2_json(server_url, driver.session_id, appPackage)
        driver.implicitly_wait(5)
        logger.debug('setup driver')
        yield driver
        driver.quit()
        logger.debug('quite driver')

    def grant_permission(self, device_id, adb, appPackage):
        for p in ANDROID_PERMISSIONS:
            cmd = [adb, '-s', device_id, 'shell', 'pm', 'grant', appPackage, p]
            subprocess.check_call(cmd)
            logger.info(cmd)

    @pytest.fixture(scope='module', autouse=True)
    def handle_package(self, driver, local_package, appPackage):
        driver.unlock()
        self.force_install(driver, local_package, appPackage)
        yield
        driver.remove_app(appPackage)
        logger.info(f'uninstall {appPackage}')

    @pytest.fixture(scope='module', autouse=True)
    def pre_test(self, handle_package, package, device_id, adb, driver, appPackage, is_test_demo_app):
        if is_test_demo_app:
            self.grant_permission(device_id, adb, appPackage)
            return
        for i in range(-3, 0):
            self.grant_permission(device_id, adb, appPackage)
            self.run(package, driver, i, device_id, 5, 20, '')
            subprocess.check_call([adb, '-s', device_id, 'shell', 'am', 'force-stop', appPackage])
            logger.info(f'pre test round: {i}')

    def test_msc_record_time(self, pre_test, package, driver, test_count, sleep_time, msc_bundle_url, device_id):
        logger.info("测试前先启动一次测试页面")
        start_scheme(device_id, msc_bundle_url)
        time.sleep(30)
        driver.close_app()
        time.sleep(2)
        logger.info("正式开始测试")
        for i in range(test_count):
            driver.launch_app()
            time.sleep(15)
            logger.info("开始录制")
            record_helper = androidRecord(device_id)
            record_helper.start_record(package)
            time.sleep(2)
            logger.info("打开scheme")
            start_scheme(device_id, msc_bundle_url)
            time.sleep(10)
            logger.info("停止录制")
            record_helper.stop_record()
            driver.close_app()
