#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/28 4:35 下午
# @Author  : siyue
# @Site    : 
# @File    : test_ios_record.py
# @Software: PyCharm

import re
import subprocess

import pexpect
import pytest
import wda

import tidevice
from case.base_startup import BaseStartup
from case.ios_record import make_screenrecord
from constant import *
from util.helper import get_available_port, result_path
from util.test_logger import logger

import time


class TestIOSRecord(BaseStartup):

    def uninstall(self, device_id, ios_bundle):
        uninstall = pexpect.spawn(f'ideviceinstaller -u {device_id} -U {ios_bundle}', timeout=300)
        uninstall.expect('Complete')
        logger.info(f'uninstall {ios_bundle}')

    def install(self, device_id, local_package):
        install = pexpect.spawn(f'ideviceinstaller -u {device_id} -i {local_package}', timeout=300)
        install.expect('Complete')
        logger.info(f'{local_package} installed successfully.')

    @pytest.fixture(scope='module', autouse=True)
    def port(self, device_id, ios_bundle):
        port = get_available_port(DEFAULT_PORT)
        logger.info(f'find available port: {port}')
        start_wda = subprocess.Popen(
            ['tidevice', '-u', device_id, 'wdaproxy', '-B', self.get_wda_bundle_id(device_id), '--port', str(port)],
            stdout=subprocess.PIPE)
        yield port
        if start_wda:
            start_wda.terminate()

    @pytest.fixture(scope='module', autouse=True)
    def handle_package(self, local_package, device_id, ios_bundle):
        self.uninstall(device_id, ios_bundle)
        self.install(device_id, local_package)
        yield
        self.uninstall(device_id, ios_bundle)

    def _screenshot(self, client, test_round, device_id):
        if test_round < 0:
            file_name = f'screenshot_{device_id}_PRE_TEST_round_{test_round}.png'
        elif test_round % 10 == 0:
            file_name = f'screenshot_{device_id}_test_round_{test_round}.png'
        else:
            return
        try:
            client.screenshot(f'{result_path()}/{file_name}')
        except Exception as e:
            logger.error(e, exc_info=True)

    def _run(self, device_id, ios_bundle, wait_for_start, wait_for_close, test_round):
        client = None
        for i in range(0, 3):
            try:
                client = wda.USBClient(device_id, wda_bundle_id=self.get_wda_bundle_id(device_id))
                break
            except Exception as e:
                logger.error(e, exc_info=True)
                logger.info("wda启动失败" + str(i) + ",等待一会重试")
                time.sleep(wait_for_start)
        if client is None:
            # 重启设备
            os.system(f"idevicediagnostics -u {device_id} restart")
            time.sleep(30)
        time.sleep(wait_for_start)
        client.app_launch(ios_bundle, environment=IOS_MEITUAN_ENV)
        client.alert.DEFAULT_ACCEPT_BUTTONS.extend(['允许跟踪', '更改为始终允许', '始终允许', '稍后提醒我'])
        with client.alert.watch_and_click(interval=2.0):
            if test_round < 0:
                client(text='同意').click_exists(timeout=5.0)  # wait for 5s
                client(text='快速开启定位').click_exists(timeout=5.0)  # wait for 5s
            time.sleep(wait_for_close)
        self._screenshot(client, test_round, device_id)
        time.sleep(1)
        client.app_stop(ios_bundle)
        client.close()

    @pytest.fixture(scope='module')
    def pre_test(self, handle_package, package, ios_bundle, device_id):
        for i in range(-3, 0):
            self._run(device_id, ios_bundle, 5, 10, i)
            logger.info(f'pre test round: {i}')

    @staticmethod
    def get_wda_bundle_id(device_id):
        """
        如果没有传入wda_bundle, 可以通过applist识别可能的bundle id
        """
        cmd = "tidevice"
        if device_id:
            cmd += " -u %s" % device_id
        cmd += " applist"
        output = os.popen(cmd).read()
        lines = output.split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                continue
            re_match = re.match("(\S+)\s(.*)", line)
            if not re_match:
                continue
            bundle, name = re_match.groups()
            if bundle == WDA:
                return WDA
            if re.match("com\..*\.xctrunner", bundle):  # com.*.xctrunner
                return bundle
            if name.find("WebDriverAgentRunner") >= 0:
                return bundle
        return WDA

    def create_client(self, device_id):
        client = None
        for i in range(0, 3):
            try:
                client = wda.USBClient(device_id, wda_bundle_id=self.get_wda_bundle_id(device_id))
                break
            except Exception as e:
                logger.error(e, exc_info=True)
                logger.info("wda启动失败" + str(i) + ",等待一会重试")
                time.sleep(3)
        if client is None:
            # 重启设备
            os.system(f"idevicediagnostics -u {device_id} restart")
            time.sleep(30)
        return client

    def test_msc_record_time(self, pre_test, package, test_count, sleep_time, msc_bundle_url, device_id):
        ENV = {"env_urlScheme": msc_bundle_url, 'skipAd': 'YES'}
        meituan_bundle_id = "com.meituan.imeituan-beta"
        local_client = self.create_client(device_id)
        device = tidevice.Device(udid=device_id)
        record_path = os.path.join(os.path.abspath(os.path.dirname(os.path.dirname(__file__))), 'recordPath')
        if os.path.exists(record_path):
            logger.info("recordPath ok")
        else:
            os.makedirs(record_path)
        arr = re.findall(r"\d*", package['name'])
        l2 = sorted(set(arr), key=arr.index)
        logger.info("测试前先启动一次测试页面、、、")
        local_client.app_launch(meituan_bundle_id, environment=ENV)
        time.sleep(30)
        local_client.app_stop(meituan_bundle_id)
        time.sleep(2)
        logger.info("正式开始测试")
        for i in range(test_count):
            video_name = "ios" + "_".join(l2) + "_" + str(int(time.time() * 1000)) + ".mp4"
            logger.info(video_name)
            logger.info("开始录制")
            with make_screenrecord(local_client, device, record_path + "/" + video_name):
                time.sleep(3)
                local_client.app_launch(meituan_bundle_id, environment=ENV)
                time.sleep(20)
                logger.info("stop record time ")
            local_client.app_stop(meituan_bundle_id)
            time.sleep(sleep_time)
