#!/usr/bin/env python3
# Created by jiangqifan on 2021-09-05
from copy import deepcopy
import json
import logging
import threading
import platform
from .basenative import BaseNative
from ..lib.wx_wda import *
from ...lib import url_util
from ...framework.exception import *
from .mixin import Mixin

tidevice = None

logger = logging.getLogger("minium")
if "Windows" in platform.platform():
    isWindows = True
else:
    isWindows = False


class MRNIOSNative(BaseNative, Mixin):
    useTIDevice = False
    mini = None

    def __init__(self, json_conf: dict, full_conf: dict):
        if json_conf is None:
            json_conf = {}
        super(MRNIOSNative, self).__init__(json_conf, full_conf)
        # 目标设备, 目标app
        self.qr_code = ""
        self.logger = logger
        self.no_click_alert = full_conf.get("no_click_alert", False)
        self.message_tab_name = full_conf.get("meituan_app_message_tab_name", "消息,按钮")
        self.message_tab_name_mine = full_conf.get("meituan_app_message_tab_name", "我的")

        self.udid = json_conf.get("device_info", {}).get("udid")
        self.bundle_id = json_conf.get("device_info", {}).get("bundle_id", "com.meituan.imeituan-beta")
        self.device_environment = json_conf.get("environment", {})
        # 使用xcode + wda project需要以下信息
        self.wda_project_path = json_conf.get("wda_project_path")
        self.usbmux_address = json_conf.get("usbmux_address")
        self.wda_runner = None
        # 使用tidevice
        self.wda_bundle = json_conf.get("wda_bundle", None)
        # 直接使用已经代理过的wda_server
        self.wda_server = json_conf.get("wda_server", None)
        # 目标app实例
        self.app = None

        # 健康弹窗处理
        self.health_modal_handle_thread = None
        self.stop_check = True
        self.check_done = True
        self.logs_dict = {}
        self.logs_file_dict = {}
        self.server_url = None
        self.pre_launch_url = self.full_conf.get("pre_launch_url", None)
        # 转为list
        if self.pre_launch_url is not None and not isinstance(self.pre_launch_url, list):
            self.pre_launch_url = [self.pre_launch_url]
        self.pre_launch_wait_time = self.full_conf.get("pre_launch_wait_time", 10)

    ###############################
    #                    interface                        #
    ###############################
    def pre_launch(self):
        if self.pre_launch_url is None or len(self.pre_launch_url) == 0:
            return
        self.init_wda()
        try:
            for launch_url in self.pre_launch_url:
                app = WdaUI(
                    server_url=self.server_url,
                    bundle_id=self.bundle_id,
                    environment={"env_urlScheme": launch_url},
                )
                logger.info(f"pre_launch: {launch_url} in {self.pre_launch_wait_time}s")
                time.sleep(self.pre_launch_wait_time)
                app.close()
        except Exception as e:
            logger.error(f"pre launch error: {str(e)}")
            raise e

    def start_wechat(self):
        self._do_start_app()
        self.connect_automator_server()
        try:
            self.ping_client(10)
        except Exception as e:
            logger.error("无法ping通app，可能app未与测试服务建立建立连接")
            raise

    def init_wda(self):
        if self.server_url is not None:
            return
        server_url = None
        if self.wda_server:
            server_url = "http://%s" % self.wda_server
        else:
            if self.wda_project_path and not isWindows:
                # TODO: 可以尝试下
                self.wda_runner = WebDriverRunner(self.udid, self.wda_project_path)
            else:
                self.wda_runner = TIDevice(self.udid, self.wda_bundle)
            server_url = "http://localhost:%s" % self.wda_runner.port
        self.useTIDevice = True
        self.server_url = server_url
        return

    def _do_start_app(self):
        """
        启动美团App
        :return:
        """
        self.init_connection_info()
        self.init_wda()
        for i in range(3):
            try:
                if self.wda_runner:
                    self.wda_runner.print_wda_runner_status()
                logger.warning(f"第 {i + 1} 次启动APP, 共3次机会 " + self.bundle_id)

                env = deepcopy(self.device_environment)
                # 将 mrn_automatorServer 拼接到 URL 中

                env["env_urlScheme"] = url_util.append_query(
                    self.transfer_url, {"mrn_automatorServer": self.automator_server}
                )

                logger.info("environment: {}".format(json.dumps(env)))
                self.app = WdaUI(
                    server_url=self.server_url,
                    bundle_id=self.bundle_id,
                    environment=env,
                )
                try:
                    if not self.no_click_alert:
                        (
                            self.app.session.set_alert_callback(self._alert_callback)
                            if callable(self._alert_callback)
                            else logger.error("Alert callback would not callable")
                        )
                except:
                    logger.warning("没点掉alert, 放弃了")

                if self.bundle_id in ["com.meituan.iToGo.ep"]:
                    logger.info("美团外卖APP启动成功")
                elif self.bundle_id in ["com.dianping.ba.dpscope"]:
                    logger.info("点评APP启动成功")
                else:
                    logger.info("美团APP启动成功")
                # if self.bundle_id == "com.meituan.iToGo.ep":
                #     self.app.session(text=self.message_tab_name_mine).click()
                # else:
                #     self.app.session(text=self.message_tab_name).click()
                return
            except Exception as e:
                if i == 2:
                    e.args += f"setup error: 第 {i + 1} 次启动APP失败"
                    raise
                logger.error(f"setup error: 第 {i + 1} 次启动APP失败: {str(e)}")
                # log wda client process state
                if self.wda_runner:
                    self.wda_runner.print_wda_runner_status()
                if "Connection refused" in str(e):
                    logger.warning("Connection refused, 端口不可用，重新选择 iproxy 端口")
                    if self.wda_runner:
                        self.wda_runner.remove_iproxy()
                        self.wda_runner.pick_unuse_port()
                        self.wda_runner.listen_port()
                        self.server_url = "http://localhost:%s" % self.wda_runner.port
                    continue
                logger.info("正在重启 WebDriverAgent ...")
                if self.wda_runner:
                    # 关闭之前的 wda
                    if hasattr(self.wda_runner, "kill_xctest"):
                        self.wda_runner.kill_xctest()
                    self.wda_runner.start_driver()
                    self.wda_runner.listen_port()
                    self.server_url = "http://localhost:%s" % self.wda_runner.port

    def _listen_log(self, cmd, listener):
        p = subprocess.Popen(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        begin = time.time()
        TIMEOUT = 10
        stoped = False

        def release():
            p.kill()
            nonlocal stoped
            stoped = True

        # 超时后主动结束
        def timeout_check():
            while time.time() - begin < TIMEOUT:
                time.sleep(2)
                if stoped:
                    return
            release()

        threading.Thread(target=timeout_check, args=()).start()
        for line in iter(p.stdout.readline, b""):
            try:
                line_str = line.rstrip().decode("utf8")
                if listener(line_str):
                    release()
                    return line_str
            except:
                pass
        return None

    def get_crash_info(self, detail_file_path=None):
        # cmd = 'mpiumsyslog |grep "Application crashed with guid="'
        cmd = "mpiumsyslog"
        result: str = None
        detail_file = None
        if detail_file_path is not None:
            detail_file = open(detail_file_path, "a+")

        def check(line_str: str):
            if detail_file is not None:
                detail_file.write(line_str + "\n")
            if "Application crashed with guid=" in line_str:
                nonlocal result
                result = line_str
                return True

        threading.Thread(target=self._listen_log, args=(cmd, check)).start()
        time.sleep(2)
        self.app = WdaUI(server_url=self.server_url, bundle_id=self.bundle_id)
        # wait for listener
        begin = time.time()
        TIMEOUT = 10
        while time.time() - begin < TIMEOUT and result is None:
            time.sleep(2)

        self.app.session.close()

        if result is None:
            self.logger.warning("get crash log failed")
            return CrashInfo(None, None)
        else:
            array = result.split("guid=")
            if len(array) > 0:
                guid = array[1]
                self.logger.warning(f"crash {guid}")
                return CrashInfo(guid, None)
            self.logger.warning(f"crash none")

    def connect_weapp(self, path, sessionId=None):
        """
        连接
        """
        logger.info(" connect to %s" % path)
        self.qr_code = path
        self.connection.send("MRNNative.openUrl", {"url": path})

    def screen_shot(self, filename: str, return_format: str = "raw") -> object:
        """
        截图
        :param filename: 文件存放的路径
        :param return_format: 除了将截图保存在本地之外, 需要返回的图片内容格式: raw(default) or pillow
        :return: raw data or PIL.Image
        """
        try:
            self.app.client.screenshot(png_filename=filename)
            return filename
        except Exception as e:
            logger.warning("screen shot failed, %s" % e)

    def home(self):
        self.app.client.home()

    def activate(self):
        self.app.session.app_activate(self.bundle_id)

    # 获取native页面栈信息
    def get_page_stack(self):
        stack = self.connection.send("MRNNative.getPageStack")
        return stack.result

    def release(self):
        """
        remove port forward process
        :return:
        """
        if self.wda_runner:
            self.wda_runner.remove_iproxy()
        if self.connection:
            self.connection.system_close = True
            self.connection.destroy()
        if self.disable_logcat:
            self.disable_logcat()

    ###############################
    #                      private                         #
    ###############################

    def _select_video_from_album(self, name: str):
        """
        select video from album
        :param name: video file name
        :return:
        """
        self.app.session(text="从手机相册选择").click(timeout=10.0)
        rect = self.app.session(partial_text=name).bounds
        self.app.session.click(rect.x + rect.width - 10, rect.y + 10)
        self.app.session(partial_text="完成").click(timeout=10.0)

    def is_native_app_running(self):
        # 远程无法执行
        # code = os.system(f"""tidevice ps |grep 'meituan'|grep -v grep""")
        # return code == 0
        app_current = self.app.client.app_current()
        return app_current is not None and app_current.get("bundleId") == self.bundle_id

    def stop_wechat(self):
        """
        :return:
        """
        self.logger.info("stop native app")
        if self.health_modal_handle_thread:  # 健康弹窗仍在监听的话，需要断掉，不然会报错
            self.stop_check = True
            self._wait(lambda: self.check_done, timeout=20, interval=2)
        self.app.session.close()

    @staticmethod
    def _alert_callback(session):
        """
        auto accept when system alert view popup
        :return:
        """
        if session.alert.exists:
            logger.info("出现弹框, 默认接受")
            session.alert.accept()

    def mt_input_login(self, phoneNumber, password, timeout=3):
        time.sleep(timeout)
        if self.app.session(xpath='//StaticText[@label="换号"]').exists:
            self.app.session(xpath='//StaticText[@label="换号"]').click()
        if self.app.session(xpath='//Button[@label="密码登录"]').exists:
            self.app.session(xpath='//Button[@label="密码登录"]').click()
        self.app.session(xpath="//TextField").clear_text()
        self.app.session(xpath="//TextField").set_text(phoneNumber)
        self.app.session(xpath="//SecureTextField").clear_text()
        self.app.session(xpath="//SecureTextField").set_text(password)
        if self.app.session(xpath='//TextView[contains(@value,"我已阅读")]/preceding-sibling::*').exists:
            self.app.session(xpath='//TextView[contains(@value,"我已阅读")]/preceding-sibling::*').click()
        else:
            self.app.session(
                xpath="//Window[1]/Other[3]/Other[1]/Other[1]/Other[1]/Other[1]/Other[1]/Other[1]/Other[2]/Other[2]/StaticText[1]"
            ).click_if_exists(timeout=timeout)
        self.app.session(xpath='//Button[@label="登录"]').click_if_exists(timeout=10.0)
        # 在弹出是否存储密码提示时,点击以后
        self.app.session(
            xpath='//XCUIElementTypeButton[@label="存储密码"]/../../../../../../../descendant::XCUIElementTypeButton[@label="以后"]'
        ).click_if_exists(timeout=5.0)

    def logcat(self, mini, log_name, filter):
        cmd = "mpiumsyslog -u {}".format(self.udid)
        if self.usbmux_address is not None:
            cmd = f"{cmd} --socket {self.usbmux_address}"
        self.log_cat(mini, cmd, log_name, filter)

    def check_device_status(self):
        """
        检查设备是否可用
        """
        try:
            self.app.status()
            return True
        except:
            return False
