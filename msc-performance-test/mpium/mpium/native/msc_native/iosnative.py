#!/usr/bin/env python3
import json
import logging
import platform
import threading
from copy import deepcopy

from .basenative import BaseNative
from .mixin import Mixin
from ..lib.wx_wda import *
from ...framework.exception import *

tidevice = None

logger = logging.getLogger("minium")
if "Windows" in platform.platform():
    isWindows = True
else:
    isWindows = False


class MSCIOSNative(BaseNative, Mixin):
    useTIDevice = False
    mini = None

    def __init__(self, json_conf: dict, full_conf: dict):
        if json_conf is None:
            json_conf = {}
        super(MSCIOSNative, self).__init__(json_conf, full_conf)
        # 显式调用 Mixin 的 __init__ 方法来初始化
        Mixin.__init__(self)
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
        # 获取性能的实例
        self.perf = None
        self.perf_data = []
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
                    server_url=self.server_url, bundle_id=self.bundle_id, environment={"env_urlScheme": launch_url}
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
        self.wait_for_js_downloaded()

    def wait_for_js_downloaded(self):
        retry_times = 10
        FINISHED = "finished"
        res = {}
        timeout_times = 0
        while retry_times > 0:
            try:
                res = self.connection.send("MSCNative.getAutomatorJsStatus", max_retry_times=0)
                timeout_times = 0
            except MiniTimeoutError as e:
                timeout_times = timeout_times + 1
                # 连续两次 timeout 就认为是老版本的 msc，不支持这个方法
                if timeout_times >= 2:
                    self.logger.warn("MSCNative.getAutomatorJsStatus timeout twice, ignore")
                    return
            if (
                hasattr(res, "result")
                and res.result.get("pageJS", None) == FINISHED
                and res.result.get("serviceJS", None) == FINISHED
            ):
                return
            retry_times = retry_times - 1
            time.sleep(1)
        raise Exception(f"等待native下载自动化js超时, 最后状态 {json.dumps(res.result)}")

    def init_wda(self):
        if self.server_url is not None:
            return
        server_url = None
        if self.wda_server:
            server_url = "http://%s" % self.wda_server
        else:
            if self.wda_project_path and not isWindows:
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
                env["env_urlScheme"] = self.transfer_url
                env["automatorUrl"] = self.automator_url
                env["automatorServer"] = self.automator_server
                env["msc_automatorUrl"] = self.automator_url
                env["msc_automatorServer"] = self.automator_server
                env["skipAd"] = "YES"
                logger.info("environment: {}".format(json.dumps(env)))
                self.app = WdaUI(server_url=self.server_url, bundle_id=self.bundle_id, environment=env)
                try:
                    if not self.no_click_alert:
                        self.app.session.set_alert_callback(self._alert_callback) if callable(
                            self._alert_callback
                        ) else logger.error("Alert callback would not callable")
                except:
                    logger.warning("没点掉alert, 放弃了")

                if self.bundle_id in ["com.meituan.iToGo.ep"]:
                    logger.info("美团外卖APP启动成功")
                elif self.bundle_id in ["com.dianping.ba.dpscope"]:
                    logger.info("点评APP启动成功")
                else:
                    logger.info("美团APP启动成功")
                if self.bundle_id == "com.meituan.iToGo.ep":
                    self.app.session(text=self.message_tab_name_mine).click()
                else:
                    self.app.session(text=self.message_tab_name).click()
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
        self.connection.send("MSCNative.openUrl", {"url": path})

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
        stack = self.connection.send("MSCNative.getPageStack")
        return stack.result

    def pick_media_file(
        self,
        cap_type="camera",
        media_type="photo",
        original=False,
        duration=5.0,
        names=None,
    ):
        """
        获取媒体文件
        :param cap_type: camera: 拍摄 | album: 从相册获取
        :param names: 传入一个 list 选择多张照片或者视频(照片和视频不能同时选择, 且图片最多 9 张, 视频一次只能选择一个)
        :param media_type: photo 或者 video
        :param duration: 拍摄时长
        :param original: 是否选择原图(仅图片)
        :return:
        """
        if cap_type == "album" and names is None:
            raise Exception("从相册选择照片必须提供照片名称, 可以通过 wda inspector 查看照片名称")
        if cap_type == "camera":
            self._capture_photo(media_type=media_type, duration=duration)
        elif cap_type == "album":
            if media_type == "photo":
                if isinstance(names, str):
                    names = [names]
                self._select_photos_from_album(names=names, original=original)
            elif media_type == "video":
                if isinstance(names, list):
                    names = names[0]
                self._select_video_from_album(name=names)

    def input_text(self, text):
        """
        input 组件填写文字(使用此函数之前必须确保输入框处于输入状态)
        :param text: 内容
        :return:
        """
        self.app.session(class_name="TextField").set_text(text)

    def input_clear(self):
        """
        input 组件清除文字(使用此函数之前必须确保输入框处于输入状态)
        :return:
        """
        self.app.session(class_name="TextField").clear_text()

    def textarea_text(self, text: str, index=0):
        """
        给 textarea 输入文字需要在小程序层提供该 textarea 的 index 信息
        :param text: 内容
        :param index: 多个 textarea 同时存在一个页面从上往下排序, 计数从 1 开始
        :return:
        """
        self.app.session(class_name="TextView")[index].set_text(text)

    def textarea_clear(self, index=0):
        """
        给 textarea 清除文字需要在小程序层提供该 textarea 的 index 信息
        :param index: 多个 textarea 同时存在一个页面从上往下排序, 计数从 1 开始
        :return:
        """
        self.app.session(class_name="TextView")[index].clear_text()

    def allow_authorize(self, answer=True, title=None):
        """
        处理授权确认弹框
        :param answer: True or False
        :return:
        """
        if title:
            return self.app.session(
                xpath='//*[contains(@label, "{title}")]/../Button[@name="{text}"]'.format(
                    title=title, text="允许" if answer else "拒绝"
                )
            ).click_if_exists(timeout=10.0)
        else:
            return self.app.session(
                xpath='//Button[@label="授权说明"]/../Button[@name="{text}"]'.format(text="允许" if answer else "拒绝")
            ).click_if_exists(timeout=10.0)

    def allow_login(self, answer=True):
        """
        处理微信登陆确认弹框
        :return:
        """
        if answer:
            self.app.session(class_name="Button", text="允许").click_if_exists(timeout=10.0)
        else:
            self.app.session(class_name="Button", text="拒绝").click_if_exists(timeout=10.0)

    def allow_get_user_info(self, answer=True):
        """
        处理获取用户信息确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "获取你的昵称")

    def allow_get_location(self, answer=True):
        """
        处理获取位置信息确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "获取你的位置信息")

    def allow_record(self, answer=True):
        """
        处理录音确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "使用你的麦克风")

    def allow_write_photos_album(self, answer=True):
        """
        处理保存相册确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "保存图片或视频到你的相册")

    def allow_camera(self, answer=True):
        """
        处理使用摄像头确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "使用你的摄像头")

    def allow_get_user_phone(self, answer=True):
        """
        处理获取用户手机号码确认弹框
        :param answer: True or False
        :return:
        """
        self.allow_authorize(answer, "你的手机号码")

    def allow_send_subscribe_message(self, answer=True):
        """
        允许发送订阅消息
        """
        if answer:
            btn_text = "允许"
        else:
            btn_text = "取消"
        self.app.session(
            xpath='//ScrollView[.//StaticText[contains(@label, "发送以下消息")]]//Button[@label="{btn_text}"]'.format(
                btn_text=btn_text
            )
        ).click_if_exists(timeout=5.0)

    def modal_exists(self, title):
        """
        指定title的modal是否存在
        """
        if not self.app.session(xpath='//Button[.//StaticText[@name="{title}"]]'.format(title=title)).exists:
            logger.info(f"没有出现预期弹窗: title[{title}]")
            # title 和 content同时传入的时候，才能get到这个title的信息, 所以此处只有确定会有title时才做处理
            return False

        return True

    def handle_modal(self, btn_text="确定", title: str = None, index=-1, force_title=False):
        """
        处理模态弹窗
        :param title: 传入弹窗的 title 可以校验当前弹窗是否为预期弹窗
        :param btn_text: 根据传入的 文字 进行点击
        :param index: 当页面存在完全相同的两个控件时，通过指定 index 来选取
        :return:
        """
        if title and force_title:
            if not self.modal_exists(title):
                return False
        logger.info(f"可能出现弹框：{title}, 自动选择{btn_text}")
        return self.app.session(
            xpath='//Button//StaticText[@name="{btn_text}"]'.format(btn_text=btn_text), index=index
        ).click_if_exists(timeout=5.0)

    def handle_action_sheet(self, item):
        """
        处理上拉菜单
        :param item: 要选择的 item
        :return:
        """
        self.app.session(class_name="ScrollView").subelems(class_name="Button", text=item).click(timeout=10.0)

    def forward_miniprogram(self, names, text: str = None, create_new_chat=True):
        """
        通过右上角更多菜单转发小程序
        ps: 好友太多会有性能问题
        :type text: 分享携带的内容
        :param names: 要分享的人
        :param create_new_chat: 是否创建群聊
        :return:
        """
        raise "not Implement"

    def forward_miniprogram_inside(self, names, create_new_chat=True):
        """
        小程序内触发转发小程序
        ps: 好友太多会有性能问题
        :param names: 要分享的人
        :param create_new_chat: 是否创建群聊
        :return:
        """
        raise "not Implement"

    def send_custom_message(self, message: str = None):
        """
        处理小程序 im 发送自定义消息
        :param message: 消息内容
        :return:
        """
        self.app.session(class_name="TextView").set_text(message + "\n")

    def phone_call(self):
        """
        处理小程序拨打电话
        :return:
        """
        self.app.session(partial_text="呼叫").click(timeout=10.0)
        self.app.session.alert.accept()

    def map_select_location(self, name: str):
        """
        原生地图组件选择位置
        :param name: 位置名称
        :return:
        """
        self.app.session(class_name="SearchField", text="搜索地点").set_text(name)
        timeout = time.time() + 10
        while (
            self.app.session(text=name, class_name="StaticText").click_if_exists(timeout=5.0) and timeout > time.time()
        ):
            btn = self.app.session(class_name="Button", text="确定")
            if btn.exists and btn.enabled:
                return self.app.session(class_name="Button", text="确定").click(timeout=10.0)
        # 没有命中就选第一个
        timeout = time.time() + 10
        while self.app.session(xpath="//Table/Cell[1]").click_if_exists(timeout=5.0) and timeout > time.time():
            btn = self.app.session(class_name="Button", text="确定")
            if btn.exists and btn.enabled:
                return self.app.session(class_name="Button", text="确定").click(timeout=10.0)

    def map_back_to_mp(self):
        """
        原生地图组件查看定位,返回小程序
        :return:
        """
        self.app.session(class_name="Button", text="返回").click_if_exists(timeout=10.0)

    def deactivate(self, duration):
        """
        使微信进入后台一段时间, 再切回前台
        :param duration: float
        :return: NULL
        """
        self.app.deactivate(duration=duration)

    def click_coordinate(self, x, y):
        """
        点击坐标(x,y)
        :param x:
        :param y:
        :return:
        """
        self.app.session.click(x, y)

    def get_pay_value(self):
        """
        获取支付金额, IOS隐私设置不允许获取
        """
        raise NotImplementedError("iOS private value")

    def input_pay_password(self):
        """
        输入支付密码, IOS隐私设置不允许自动化输入
        """
        raise NotImplementedError()

    def close_payment_dialog(self):
        """
        关闭支付弹窗
        """
        self.app.session(text="closeModalBtn").click_if_exists(timeout=5.0)

    def hide_keyboard(self):
        """
        点击完成键，隐藏键盘
        :return:
        """
        self.app.session(class_name="Button", text="Done").click_if_exists(timeout=5.0)

    def text_exists(self, text="", iscontain=False, wait_seconds=5):
        """
        检测是否存在text
        """
        if iscontain:
            return self.app.session(partial_text=text).exists
        else:
            return self.app.session(text=text).exists

    def text_click(self, text="", iscontain=False):
        """
        点击内容为text的控件
        """
        if iscontain:
            return self.app.session(partial_text=text).click_if_exists(timeout=10.0)
        else:
            return self.app.session(text=text).click_if_exists(timeout=10.0)

    @property
    def orientation(self):
        """
        获取屏幕方向
        :return:
        """
        return self.app.session.orientation

    @orientation.setter
    def orientation(self, value):
        """
        设置屏幕方向
        :param value: (string) LANDSCAPE | PORTRAIT | UIA_DEVICE_ORIENTATION_LANDSCAPERIGHT |
                    UIA_DEVICE_ORIENTATION_PORTRAIT_UPSIDEDOWN
        :return:
        """
        self.app.session.orientationset(value)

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

    def _capture_photo(self, media_type, duration=10.0):
        """
        capture a photo by camera
        :param media_type: photo or video
        :param duration: capture duration
        :return:
        """
        if media_type == "photo":
            self.app.session(text="拍照").click(timeout=10.0)
            self.app.session(text="轻触拍照，按住摄像").click(timeout=10.0)
        elif media_type == "video":
            self.app.session(text="拍摄").click(timeout=10.0)
            self.app.session(text="轻触拍照，按住摄像").tap_hold(duration=duration)
        time.sleep(2.0)
        while self.app.session(text="确定").exists:
            try:
                self.app.session(text="确定").click(timeout=10.0)
            except Exception as e:
                logger.warning(str(e))

    def _select_photos_from_album(self, names: list, original=False):
        """
        select photos from album
        :param names: photo name list
        :param original: use original photo or not
        :return:
        """
        self.app.session(text="从手机相册选择").click(timeout=10.0)
        for name in names:
            rect = self.app.session(partial_text=name).bounds
            self.app.session.click(rect.x + rect.width - 10, rect.y + 10)
        if original:
            self.app.session(text="原图").click(timeout=10.0)
        self.app.session(partial_text="完成").click(timeout=10.0)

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

    def mt_restart(self, mini):
        self.start_wechat()
        mini._init_minium(self.qr_code)

    def get_authorize_settings(self):
        """
        todo @locker
        :return:
        """
        pass

    def back_from_authorize_setting(self):
        """
        todo @locker
        :return:
        """
        self.app.session(class_name="Button", text="返回").click(timeout=10.0)

    def authorize_page_checkbox_enable(self, name, enable):
        """
        todo @locker
        :return:
        """
        pass

    @staticmethod
    def _alert_callback(session):
        """
        auto accept when system alert view popup
        :return:
        """
        if session.alert.exists:
            logger.info("出现弹框, 默认接受")
            session.alert.accept()

    def _perf_callback(self, data_type: str, value: dict):
        timestamp = int(value["timestamp"] / 1000)  # value["timestamp"] is ms
        if len(self.perf_data) > 0 and self.perf_data[-1]["timestamp"] == timestamp:
            item = self.perf_data[-1]
        else:
            item = {"timestamp": timestamp}
            self.perf_data.append(item)
        if data_type == "cpu" or data_type == "fps":
            item[data_type] = value["value"]
        elif data_type == "memory":
            item["mem"] = value["value"]

    def start_get_perf(self, timeinterval=15):
        """
        开始获取性能数据
        :param timeinterval: 抽样时间间隔
        :return: boolen
        """
        global tidevice
        if not self.useTIDevice:
            return False
        if not tidevice:
            import tidevice
        t = tidevice.Device(self.udid)
        self.perf = tidevice.Performance(t)
        self.perf.start(self.bundle_id, callback=self._perf_callback)
        return True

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

    def stop_get_perf(self):
        """
        停止获取性能数据
        :return: string: json.dumps([{cpu, mem, fps, timestamp}])
        """
        if not self.perf:
            return ""
        self.perf.stop()
        result = json.dumps(self.perf_data)
        self.perf_data = []
        return result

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


if __name__ == "__main__":
    native = MSCIOSNative({
        "device_info": {
            "udid": "00008101-0012054634440..",
            "model": "iPhone 12",
            "version": "12.2.5",
            "name": "Jiangqifan's iPhone12",
        }
    })
    native.connect_weapp(
        "imeituan://www.meituan.com/mmp?reload=true&appId=app_1631027034525&checkUpdateUrl=https%3A%2F%2Fmsstest-corp.sankuai.com%2Fv1%2Fmss_YYj7uWYVx0aZutA5O5LKww%3D%3D%2Fmmp%2FcheckUpdate.877b58e0c12b8031eb7e120e5ba119c0.json&debug=true&liveReload=false&killWhenSuspend=true&automatorUrl=http%3A%2F%2Fportal-portm.sankuai.com%2Fmpium%2Fautomator-fe&debugMode=launch&codeOrigin=mmpstudio&automatorServer=wss%3A%2F%2Fmpium-server.sankuai.com%2Fws%2Fclient%3FsessionId%3Dliuzhe&targetPath=%2Fpage%2Fcomponent%2Findex%3FautomatorServer%3Dwss%3A%2F%2Fmpium-server.sankuai.com%2Fws%2Fclient%3FsessionId%3D3d158d90-1055-11ec-8a42-c78f5c61a505"
    )
    try:
        native.pick_media_file(names=["照片6,拍摄时间,2021年3月22日 上午11:49"])
    finally:
        native.release()
