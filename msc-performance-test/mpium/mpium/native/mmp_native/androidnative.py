#!/usr/bin/env python3

import os.path
from re import S, findall
import re
from subprocess import check_call
import at
from ..lib.atx_driver import ATXDriver
import time
from .basenative import BaseNative, NativeError
from logging import getLogger
import threading
import shutil
import json
import requests
from urllib import parse
from ...lib import url_util
from .mixin import Mixin
class UiDefine:
    def __init__(self, _at: at.At):
        self.at = _at

DRIVER_TYPE_APPIUM = 'appium'
DRIVER_TYPE_AT = 'at'
DRIVER_TYPE_ATX = 'atx'

SCREEN_SHOT_DRIVER_TYPE_MINICAP = 'minicap'

def getADBWrap(serial):
    from ..lib.at.core.adbwrap import AdbWrap
    return AdbWrap.apply_adb(serial)
    
class MMPAndroidNative(BaseNative, Mixin):
    def __init__(self, json_conf, full_conf):
        super(MMPAndroidNative, self).__init__(json_conf)
        self.full_conf = full_conf
        self.logger = getLogger("minium") 
        if json_conf is None:
            json_conf = {}
        self.serial = json_conf.get("serial")
        self.driver_type = json_conf.get("android_native_driver", "atx") # appium
        self.logger.info(f"android native driver: {self.driver_type}")

        # 根据需要初始化 minicap
        self.screen_shot_driver_type = json_conf.get("screen_shot_driver", None) # minicap
        self.minicap = None
        if self.screen_shot_driver_type == SCREEN_SHOT_DRIVER_TYPE_MINICAP:
            from mpium.native.lib.at.core.stf.mincap import MiniCap
            self.minicap = MiniCap(self.serial)

        self.qr_code = ""
        self.package_name = json_conf.get("device_info", {}).get("package_name", "com.meituan.android.mmp.sample")
        self.activity = json_conf.get("device_info", {}).get("activity", "com.meituan.mmp.lib.hera.sample.SampleActivity")
        self.device_environment = json_conf.get("environment", {})
        self.adb = getADBWrap(self.serial)

        if self.driver_type == DRIVER_TYPE_APPIUM:
            self.appium_server_url = json_conf.get("appium_server_url", None) # appium only
            self.appium_session_id = json_conf.get("appium_session_id", None) # appium only
            from mpium.native.lib.appiumdriver import create_appium_driver
            self.appium_driver = create_appium_driver(self.serial, server_url=self.appium_server_url, session_id=self.appium_session_id)
        elif self.driver_type == DRIVER_TYPE_ATX:
            # 杀掉新的 at 的进程
            pid_mapping = self.adb.get_all_android_pids(re.compile(r'.*com.tencent.weautomator.*', re.I))
            pids = pid_mapping.values()
            if len(pids) > 0:
                for pid in pids:
                    self.adb.run_shell("kill %s" % pid)
                time.sleep(2)
            # 杀掉老的 at 的进程
            pid_mapping = self.adb.get_all_android_pids(re.compile(r'.*com.tencent.mm.atstub.atserver.*', re.I))
            pids = pid_mapping.values()
            if len(pids) > 0:
                for pid in pids:
                    self.adb.run_shell("kill %s" % pid)
                time.sleep(2)
            self.atx = ATXDriver(self.serial)
            if self.atx.device.window_size():
                self.logger.info("atx alive")
        elif self.driver_type == DRIVER_TYPE_AT:
            # 默认使用 at
            if self.adb.file_exists("/data/local/tmp/atx-agent"):
                self.adb.run_shell("/data/local/tmp/atx-agent server --stop")
            uiautomator_version = int(json_conf.get("uiautomator_version", "2"))
            at.uiautomator_version = uiautomator_version
            self.at = at.At(self.serial)
            self.at.java_driver.set_capture_op(False)
            # 重连, 如果先用一次 at，然后用一次 atx，再使用 at，at会存在一个半活状态，能 ping 通但是不能用，所以 reconnect 一下
            self.at.java_driver.reconnect()
            # 这个只能看连接是否通畅，无法确定 at 可用
            if self.at.java_driver.ping():
                self.logger.info(f"at alive")
            
        self.lang = json_conf.get("lang")
        self.perf_thread = None
        self.perf_flag = False
        self.ef_able_flag = False
        self.pref_data = []
        self.fps_data_dict = {}  # fps dict
        self.jank_count_dict = {}  # 卡顿次数
        self.fps_thread = None
        self.outputs_screen = None
        # self.outputs_screen = os.path.join(json_conf.get("outputs") or os.path.dirname(os.path.realpath(__file__)), "image")
        # 同时执行多个任务时会出问题
        # self._empty_base_screen_dir(self.outputs_screen)
        self.pre_launch_url = self.full_conf.get('pre_launch_url', None)
        # 转为list
        if self.pre_launch_url is not None and not isinstance(self.pre_launch_url, list):
            self.pre_launch_url = [self.pre_launch_url]
        self.pre_launch_wait_time = self.full_conf.get('pre_launch_wait_time', 10)

    def _empty_base_screen_dir(self, dirname):
        if os.path.exists(dirname):
            if os.path.isdir(dirname):
                shutil.rmtree(dirname)
                time.sleep(1)
            else:
                os.remove(dirname)
        if not os.path.exists(dirname):
            os.makedirs(dirname)

    def connect_weapp(self, path):
        self.qr_code = path
        self.adb.stop_app(self.package_name)
        time.sleep(2)
        command = "am start -p %s -d '%s'" % (self.package_name, path)
        self.adb.run_shell(command)
        time.sleep(5)
        self.__try_click_private_approve_btn()

    def __try_click_private_approve_btn(self):
        try:
            self.logger.info('尝试点击授权按钮')
            self.atx.device(text="同意").click_exists(timeout=3)
        except Exception as e:
            self.logger.error(f'尝试点击隐私合规弹窗失败')
            self.logger.error(e)
    
    def pre_launch(self):
        if self.pre_launch_url is None or len(self.pre_launch_url) == 0:
            return
        for launch_url in self.pre_launch_url:
            self.adb.stop_app(self.package_name)
            self.logger.info(f"close app: {self.package_name}")
            time.sleep(2)
            command = "am start -p %s -d '%s'" % (self.package_name, launch_url)
            self.adb.run_shell(command)
            self.logger.info(f"preluanch: {launch_url} in {self.pre_launch_wait_time}s")
            time.sleep(self.pre_launch_wait_time)
        
    def start_wechat(self):
        pass
    
    def stop_wechat(self):
        self.adb.stop_app(self.package_name)
    
    def mt_restart(self, mini):
        self.stop_wechat()
        time.sleep(5)
        mini._init_minium(self.qr_code)

    def screen_shot(self, filename, quality=30):
        if self.screen_shot_driver_type == SCREEN_SHOT_DRIVER_TYPE_MINICAP and self.minicap is not None:
            try:
                self.logger.debug(f"sceenshot to {filename} by minicap")
                file = open(filename, "wb")
            except Exception as e:
                self.logger.error(f'create image file {filename} failed')
            else:
                with file:
                    file.write(self.minicap.get_frame())
            return
        if self.driver_type == DRIVER_TYPE_APPIUM:
            return self.appium_driver.get_screenshot_as_file(filename)
        elif self.driver_type == DRIVER_TYPE_AT:
            return self.at.device.screen_shot(filename, quality=quality)
        elif self.driver_type == DRIVER_TYPE_ATX:
            return self.atx.device.screenshot(filename)

    def mt_input_login(self, account, password, timeout=3):
        if self.driver_type == DRIVER_TYPE_AT:
            self.__mt_input_login_by_at( account, password, timeout)
            return
        if self.driver_type == DRIVER_TYPE_ATX:
            self.__mt_input_login_by_atx( account, password, timeout)
            return
        raise Exception(f"not implements mt_input_login on type: {self.driver_type}.")

    def __mt_input_login_by_atx(self, account, password, timeout=3):
        self.atx.device(text="密码登录").click_exists(timeout=timeout)
        account_input = self.atx.device(className="android.widget.EditText",instance=0)
        password_input = self.atx.device(className="android.widget.EditText",instance=1)
        if account_input.exists:
            account_input.set_text(account)
        if password_input.exists:
            password_input.set_text(password)
        self.atx.device(className="android.widget.CheckBox").click_exists(timeout=timeout)
        self.atx.device(text="欢迎登录美团").click_exists(timeout=timeout)
        self.atx.device(text="登录").click_exists(timeout=timeout)

    def __mt_input_login_by_at(self, account, password, timeout=3):
        self.at.e.text("密码登录").click_if_exists(timeout=timeout)
        if self.at.e.edit_text().instance(0).exists:
            self.at.e.edit_text().instance(0).enter(account, is_click=False)
        if self.at.e.edit_text().instance(1).exists:
            self.at.e.edit_text().instance(1).enter(password, is_click=False)
        self.at.e.cls_name("android.widget.CheckBox").click_if_exists(timeout=timeout)
        self.at.e.text("欢迎登录美团").click_if_exists(timeout=timeout)
        self.at.e.text("登录").click_if_exists(timeout=timeout)

    def home(self):
        self.adb.press_home()
    def activate(self):
        if self.package_name == "com.dianping.v1":
            command = "am start -p %s -d 'dianping://mmp'" % (self.package_name)
        elif self.package_name == "com.sankuai.meituan.takeoutnew":
            command = "am start -p %s -d 'meituanwaimai://waimai.meituan.com/mmp'" % (self.package_name)
        else:
            command = "am start -p %s -d 'imeituan://www.meituan.com/mmp'" % (self.package_name)
        self.adb.run_shell(command)

    def _get_page_stack_infos(self):
        stack = self.adb.run_shell("dumpsys activity activities")
        stack_array = stack.split("\n")
        result = []
        for i in range(len(stack_array)):
            if "Activities=[" in stack_array[i]:
                findList = findall(r'({.*?})', stack_array[i])
                for j in range(len(findList)):
                    item = findList[j][1:-1].split(" ")
                    result.append(item)
        reversed_list = list(reversed(stack_array))
        for i in range(len(stack_array)):
            if "* ActivityRecord{" in reversed_list[i]:
                findList = findall(r'({.*?})', reversed_list[i])
                for j in range(len(findList)):
                    item = findList[j][1:-1].split(" ")
                    exists_stack = [k for k in result if k[0] == item[0]]
                    if len(exists_stack) > 0:
                        continue
                    result.append(item)
        return result, stack_array

    # 获取native页面栈信息
    def get_page_stack(self):
        result = []
        page_stack, stack_array = self._get_page_stack_infos()
        for item in page_stack:
            if item[2].find("com.sankuai.meituan") != -1:
                result.append({
                    "id": item[0],
                    "name": item[2]
                })
        for i in range(len(stack_array)):
            if "Intent { dat=" in stack_array[i] and len(result) > 0:
                for k in range(len(result)):
                    if stack_array[i].find(result[k].get("name")) != -1:
                        stack_names = findall(r'({.*?})', stack_array[i])[0][2:-2].split(" ")
                        result[k]["name"] = stack_names[0].replace("dat=", "") + " " + stack_names[2].replace("cmp=", "")
        return result
    
    # 切换前后台
    def deactivate(self, duration):
        self.adb.press_home()
        time.sleep(duration)
        self.activate()
    
    def pick_media_file(
        self,
        cap_type="camera",
        media_type="photo",
        original=False,
        duration=5.0,
        index_list=None,
    ):
        pass

    def back_to_miniprogram(self):
        pass
    
    def input_text(self, text):
        pass

    def _allow_authorize(self, answer):
        pass

    def allow_login(self, answer=True):
        self._allow_authorize(answer)

    def allow_get_user_info(self, answer=True):
        self._allow_authorize(answer)

    def allow_get_location(self, answer=True):
        pass

    def handle_modal(self, btn_text="确定", title=None, index=-1, force_title=False):
        pass

    def handle_action_sheet(self, item):
        pass

    def forward_miniprogram(self, name, text=None, create_new_chat=True):
        pass

    def forward_miniprogram_inside(self, name, text=None, create_new_chat=True):
        pass

    def send_custom_message(self, message=None):
        pass

    def call_phone(self):
        pass

    def handle_picker(self, *items):
        pass

    def get_authorize_settings(self):
        pass

    def back_from_authorize_setting(self):
        pass

    def authorize_page_checkbox_enable(self, name, enable):
        """
        在小程序授权设置页面操作CheckBox
        :param name: 设置的名称
        :param enable: 是否打开
        :return:
        """
        pass

    def release(self):
        pass

    @property
    def e(self):
        if self.driver_type != DRIVER_TYPE_AT:
            raise Exception("not supported.")
        return self.at.e


if __name__ == "__main__":
    mmpnative = MMPAndroidNative(None)