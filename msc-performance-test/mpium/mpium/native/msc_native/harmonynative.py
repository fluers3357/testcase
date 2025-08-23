#!/usr/bin/env python3

import time

from .basenative import BaseNative, NativeError
from .mixin import Mixin
import subprocess
from logging import getLogger
from ...framework.exception import *
from ..lib.hdc.hdcwrap import HdcWrap
import hypium
import hypium.model.basic_data_type


class MSCHarmonyNative(BaseNative, Mixin):
    def __init__(self, json_conf: dict, full_conf: dict):
        super(MSCHarmonyNative, self).__init__(json_conf, full_conf)
        # 显式调用 Mixin 的 __init__ 方法来初始化
        Mixin.__init__(self)
        self.logger = getLogger("minium")
        if json_conf is None:
            json_conf = {}
        self.serial = json_conf.get("serial")
        self.bundle_name = json_conf.get("device_info", {}).get("bundle_name", "com.meituan.msc")
        self.ability_name = json_conf.get("device_info", {}).get("ability_name", "EntryAbility")
        self.device_environment = json_conf.get("environment", {})
        self.lang = json_conf.get("lang")
        self.pre_launch_url = self.full_conf.get("pre_launch_url", None)
        if self.pre_launch_url is not None and not isinstance(self.pre_launch_url, list):
            self.pre_launch_url = [self.pre_launch_url]
        self.pre_launch_wait_time = self.full_conf.get("pre_launch_wait_time", 10)

        self.qr_code = ""
        self.logs_dict = {}
        self.logs_file_dict = {}

        self.hdc = HdcWrap.apply_hdc(self.serial)

        self.hypium = hypium
        self.hypium_connection = hypium.UiDriver.connect(connector="hdc", device_sn=self.serial)
        self.hypium_model = hypium.model.basic_data_type

    def pre_launch(self):
        """
        预启动
        """
        if self.pre_launch_url is None or len(self.pre_launch_url) == 0:
            return
        for launch_url in self.pre_launch_url:
            self.hdc.stop_app(self.bundle_name)
            self.logger.info(f"close: {self.bundle_name}")
            time.sleep(2)
            self.hdc.start_app(self.bundle_name, self.ability_name, launch_url)
            self.logger.info(f"preluanch: {launch_url} in {self.pre_launch_wait_time}s")
            time.sleep(self.pre_launch_wait_time)

    def connect_weapp(self, path: str) -> None:
        """
        连接小程序
        :param appid: 小程序的appid
        :param path: 小程序的路径
        :param query: 小程序的query参数
        :return: None
        """
        self.logger.info(" connect to %s" % path)
        self.qr_code = path
        self.connection.send("MSCNative.openUrl", {"url": path})

    def start_wechat(self):
        """
        启动微信
        :return:
        """
        self.init_connection_info()
        self.connect_automator_server()
        time.sleep(5)
        self.hdc.start_app(self.bundle_name, self.ability_name)
        time.sleep(5)
        self.init_client_websocket()
        time.sleep(2)
        self.sendInjectJsMessage()
        time.sleep(2)
        self.hdc.start_app(self.bundle_name, self.ability_name, self.client_url)
        time.sleep(1)

    def sendInjectJsMessage(self):
        self.connection.send("MSCNative.injectJs", {"automatorUrl": self.automator_url}, "msc")

    def stop_wechat(self):
        """
        关闭微信
        :return:
        """
        self.logger.info("stop native app")
        self.hdc.stop_app(self.bundle_name)

    def mt_restart(self, mini):
        """
        重启MT
        """
        self.stop_wechat()
        time.sleep(5)
        self.start_wechat()
        mini._init_minium(self.qr_code)

    def screen_shot(self, filename, return_format="file"):
        """
        截图
        :param filename: 文件存放的路径
        :param return_format: 除了将截图保存在本地之外, 需要返回的图片内容格式: raw(default) or pillow
        :return: raw data or PIL.Image
        """
        return self.hdc.screenshot(filename, return_format)

    def deactivate(self, duration):
        """
        使微信进入后台一段时间, 再切回前台
        :param duration: float
        :return: NULL
        """
        self.hdc.press_home()
        time.sleep(duration)
        self.activate()

    # 被 mt_login依赖
    def mt_input_login(self):
        """
        在登录界面输入相关信息进行登录
        用户请先加白，避免被要求输入验证码
        """
        raise NotImplementedError()

    def home(self):
        """
        回到首页
        """
        self.hdc.press_home()

    def activate(self):
        """
        回到app
        """
        raise NotImplementedError()

    def get_page_stack(self):
        """
        获取 native 页面栈信息
        """
        raise NotImplementedError()

    def logcat(self, mini, log_name, filter):
        subprocess.call("hdc -t {} shell hilog -r".format(self.serial), shell=True)
        self.log_cat(mini, "hdc -t {} hilog".format(self.serial), log_name, filter)

    def init_client_websocket(self):
        # 定义新的前缀
        automator_prefix = "imeituan://www.meituan.com/container/automator"
        # 将 imeituan://www.meituan.com/msc?automatorServer.... 前缀替换
        query_string = self.client_url.split("?", 1)
        self.hdc.start_app(self.bundle_name, self.ability_name, f"{automator_prefix}?{query_string[1]}")

    def release(self):
        return super().release()


if __name__ == "__main__":
    json_conf = {
        "serial": "23E0223B10000163",
        "device_info": {"bundle_name": "com.sankuai.hmeituan_beta", "ability_name": "EntryAbility"},
        "environment": {},
        "lang": "en",
        "project_path": "imeituan://www.meituan.com/msc?appId=testappid&mscVersion=1.35.1.157&ideVersion=1.14.0&checkUpdateUrl=https%3A%2F%2Fs3plus.meituan.net%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-studio%2FcheckUpdate.c991e8d487fc8bd03ac7d16be347275b.json&reload=true",
        "debug_session_id": "debug-for-harmony",
    }

    native = MSCHarmonyNative(json_conf, json_conf)

    native.start_wechat()
