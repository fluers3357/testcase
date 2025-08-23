#!/usr/bin/env python3

import subprocess
import threading
import time
from logging import getLogger
from re import findall
import re

from ...framework.exception import *
from ...utils.utils import retry
from ..lib.atx_driver import ATXDriver
from .basenative import BaseNative
from .mixin import Mixin


SCREEN_SHOT_DRIVER_TYPE_MINICAP = "minicap"

TRANSFER_URL = "imeituan://www.meituan.com/mrn/debug"


def getADBWrap(serial):
    from ..lib.at.core.adbwrap import AdbWrap

    return AdbWrap.apply_adb(serial)


class MRNAndroidNative(BaseNative, Mixin):
    def __init__(self, json_conf, full_conf):
        super(MRNAndroidNative, self).__init__(json_conf, full_conf)
        self.logger = getLogger("minium")
        if json_conf is None:
            json_conf = {}
        self.serial = json_conf.get("serial")
        self.driver_type = json_conf.get("android_native_driver", "atx")
        self.logger.info(f"android_native_driver use {self.driver_type}")

        self.qr_code = ""
        self.package_name = json_conf.get("device_info", {}).get("package_name", "com.meituan.android")
        self.activity = json_conf.get("device_info", {}).get(
            "activity", "com.meituan.mrn.lib.hera.sample.SampleActivity"
        )
        self.device_environment = json_conf.get("environment", {})
        self.adb = getADBWrap(self.serial)

        # 开始初始化 ATX
        # TODO: 确认下是否有效
        # 杀掉新的 at 的进程
        pid_mapping = self.adb.get_all_android_pids(re.compile(r".*com.tencent.weautomator.*", re.I))
        pids = pid_mapping.values()
        if len(pids) > 0:
            for pid in pids:
                self.adb.run_shell("kill %s" % pid)
            time.sleep(2)
        # 杀掉老的 at 的进程
        pid_mapping = self.adb.get_all_android_pids(re.compile(r".*com.tencent.mm.atstub.atserver.*", re.I))
        pids = pid_mapping.values()
        if len(pids) > 0:
            for pid in pids:
                self.adb.run_shell("kill %s" % pid)
            time.sleep(2)
        self.atx = ATXDriver(self.serial)
        if self.atx.device.window_size():
            self.logger.info("atx alive")
        time.sleep(2)
        # 尝试点击授权按钮
        self.__try_click_atx_approve_btn()

        self.logs_dict = {}
        self.logs_file_dict = {}

        self.pre_launch_url = self.full_conf.get("pre_launch_url", None)
        # 转为list
        if self.pre_launch_url is not None and not isinstance(self.pre_launch_url, list):
            self.pre_launch_url = [self.pre_launch_url]
        self.pre_launch_wait_time = self.full_conf.get("pre_launch_wait_time", 10)

    def get_transfer_url(self):
        return self.full_conf.get("transfer_url", TRANSFER_URL)

    def pre_launch(self):
        if self.pre_launch_url is None or len(self.pre_launch_url) == 0:
            return
        for launch_url in self.pre_launch_url:
            self.adb.stop_app(self.package_name)
            self.logger.info(f"close: {self.package_name}")
            time.sleep(2)
            command = "am start -p %s -d '%s'" % (self.package_name, launch_url)
            self.adb.run_shell(command)
            self.logger.info(f"preluanch: {launch_url} in {self.pre_launch_wait_time}s")
            time.sleep(self.pre_launch_wait_time)

    def connect_weapp(self, path):
        self.logger.info(" connect to %s" % path)
        self.qr_code = path
        self.connection.send("MRNNative.openUrl", {"url": path})

    def start_wechat(self):
        self.init_connection_info()
        self.connect_automator_server()
        self.adb.stop_app(self.package_name)
        self.logger.info(f"stop app {self.package_name}")
        time.sleep(1)
        command = "am start -p %s -d '%s'" % (self.package_name, self.client_url)
        for name in self.device_environment.keys():
            command += " --es {} '{}'".format(name, self.device_environment[name])
        self.logger.info("adb command: {}".format(command))
        crash_info: CrashInfo = None
        for i in range(1, 3):
            try:
                self.logger.info(f"第{i}次启动App " + self.package_name)
                self.adb.run_shell(command)
                # 最多5秒，每秒检查一次app是否启动成功，只要成功了就退出循环. 这是留给 App 的启动时间
                for j in range(5):
                    time.sleep(1)
                    if self.is_native_app_front_running():
                        break
                # 如果没有启动成功, 则关闭一下，重新再启动
                # 要再等五秒是因为，可能启动好之后一会儿 app 又挂掉了
                time.sleep(5)
                self.logger.debug("即将开始检查App是否启动成功")

                # check is client connected to server
                def try_restart_app(get_crash_info=False):
                    nonlocal crash_info
                    if i == 4:
                        raise AppCrashError("多次尝试启动 App 失败", crash_info)
                    if get_crash_info:
                        crash_info = self.get_crash_info()
                    time.sleep(2)
                    self.logger.warning(f"第{i + 1}启动App失败,尝试重启")
                    self.stop_wechat()
                    time.sleep(2)

                if not self.is_native_app_front_running():
                    self.logger.warning("未检测到 app 处于前台, 将尝试重启")
                    try_restart_app(True)
                    continue

                self.logger.debug("即将开始检查连接是否通畅")
                is_ping_success = self.connection.ping(6, 3)
                # 如果是覆盖安装，6 次 ping 应该能检测出来是否连接成功
                if not is_ping_success:
                    self.__try_click_private_approve_btn()

                is_ping_success = self.connection.ping(24, 3)
                if not is_ping_success:
                    # 加个重试防止本地突然网络抖动
                    sumary = retry(2)(self.getSessionSummary)()
                    is_client_connected = (
                        False if sumary is None else sumary.get("client", {}).get("connectTimes", 0) > 0
                    )
                    if not is_client_connected:
                        self.logger.warning(
                            "通过检测发现 native 并未向 mpium-server 建立连接, 将尝试重启(如果是app包不具备自动化测试能力，重启也无法解决此问题，请更换包)"
                        )
                    else:
                        self.logger.warning("无法与client native 通信，将尝试重启")
                    try_restart_app()
                    continue

                if self.package_name == "com.sankuai.meituan.takeoutnew":
                    self.logger.info("启动美团外卖APP成功")
                elif self.package_name == "com.dianping.v1":
                    self.logger.info("启动点评APP成功")
                else:
                    self.logger.info("启动美团APP成功")
                break
            except Exception as e:
                self.logger.error("启动 App 失败")
                raise e

    def __try_click_atx_approve_btn(self):
        try:
            self.logger.info("尝试点击继续使用")
            self.atx.device(text="继续使用").click_exists(timeout=3)
            self.atx.device(text="取消").click_exists(timeout=3)
        except Exception as e:
            self.logger.error(f"继续使用弹窗失败")
            self.logger.error(e)

    def __try_click_private_approve_btn(self):
        try:
            self.logger.info("尝试点击授权按钮")
            self.atx.device(text="同意").click_exists(timeout=3)
        except Exception as e:
            self.logger.error(f"尝试点击隐私合规弹窗失败")
            self.logger.error(e)

    def is_native_app_running(self):
        return self.is_native_app_front_running()

    def is_native_app_front_running(self):
        if not self.adb.app_is_running(self.package_name):
            return False
        activities, stack_array = self._get_page_stack_infos()
        return len(activities) > 0 and len([k for k in activities if k[2].find(self.package_name) > -1]) > 0

    def stop_wechat(self):
        self.logger.info("stop native app")
        self.adb.stop_app(self.package_name)

    def screen_shot(self, filename, quality=30):
        self.logger.debug("begin to screenshot")
        return self.atx.device.screenshot(filename)

    def mt_input_login(self, account, password, timeout=3):
        self.__mt_input_login_by_atx(account, password, timeout)
        return

    def __mt_input_login_by_atx(self, account, password, timeout=3):
        self.atx.device(text="密码登录").click_exists(timeout=timeout)
        account_input = self.atx.device(className="android.widget.EditText", instance=0)
        password_input = self.atx.device(className="android.widget.EditText", instance=1)
        if account_input.exists:
            account_input.set_text(account)
        if password_input.exists:
            password_input.set_text(password)
        self.atx.device(className="android.widget.CheckBox").click_exists(timeout=timeout)
        self.atx.device(text="欢迎登录美团").click_exists(timeout=timeout)
        self.atx.device(text="登录").click_exists(timeout=timeout)

    def home(self):
        self.adb.press_home()

    def activate(self):
        if self.package_name == "com.dianping.v1":
            command = "am start -p %s -d 'dianping://mrn'" % (self.package_name)
        elif self.package_name == "com.sankuai.meituan.takeoutnew":
            command = "am start -p %s -d 'meituanwaimai://waimai.meituan.com/mrn'" % (self.package_name)
        else:
            command = "am start -p %s -d 'imeituan://www.meituan.com/mrn'" % (self.package_name)
        self.adb.run_shell(command)

    def get_crash_info(self, temp_file=None):
        crash_log = self.print_crash_log()
        return CrashInfo(None, crash_log)

    def print_crash_log(self):
        """
        打印crash日志，并且将crash日志作为字符串返回，每次打印完会清除一下 logcat
        """
        crash_log = []
        command = f"adb -s {self.serial} logcat -v threadtime -b crash"
        p = subprocess.Popen(command.split(), stderr=subprocess.PIPE, stdout=subprocess.PIPE)

        def kill_logcat_crash_process():
            time.sleep(5)
            p.kill()

        threading.Thread(target=kill_logcat_crash_process, args=()).start()
        self.logger.warning("native crash log begin ----")
        for line in iter(p.stdout.readline, b""):
            try:
                line = line.decode("utf-8")
            except:
                line = "decode fail"
            print(line)
            crash_log.append(line)
        self.logger.warning("native crash log end ----")
        command = f"adb -s {self.serial} logcat -c"
        p = subprocess.Popen(command.split(), stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        return "".join(crash_log)

    def _get_page_stack_infos(self):
        stack = self.adb.run_shell("dumpsys activity activities")
        stack_array = stack.split("\n")
        result = []
        for i in range(len(stack_array)):
            if "Activities=[" in stack_array[i]:
                findList = findall(r"({.*?})", stack_array[i])
                for j in range(len(findList)):
                    item = findList[j][1:-1].split(" ")
                    result.append(item)
        reversed_list = list(reversed(stack_array))
        for i in range(len(stack_array)):
            if "* ActivityRecord{" in reversed_list[i]:
                findList = findall(r"({.*?})", reversed_list[i])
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
                result.append({"id": item[0], "name": item[2]})
        for i in range(len(stack_array)):
            if "Intent { dat=" in stack_array[i] and len(result) > 0:
                for k in range(len(result)):
                    if stack_array[i].find(result[k].get("name")) != -1:
                        stack_names = findall(r"({.*?})", stack_array[i])[0][2:-2].split(" ")
                        result[k]["name"] = (
                            stack_names[0].replace("dat=", "") + " " + stack_names[2].replace("cmp=", "")
                        )
        return result

    def logcat(self, mini, log_name, filter):
        subprocess.call("adb -s {} logcat -c".format(self.serial), shell=True)
        self.log_cat(mini, "adb -s {} logcat".format(self.serial), log_name, filter)

    def release(self):
        if self.connection:
            self.connection.system_close = True
            self.connection.destroy()
        if self.disable_logcat:
            self.disable_logcat(None)
