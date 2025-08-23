#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import os
import time
import platform
import subprocess
import threading

import requests
import websocket
from websocket import WebSocketConnectionClosedException

from .base_driver.app import App
from .base_driver.connection import Connection
from .base_driver.minium_object import MiniumObject
from ..framework.exception import *
from ..framework.miniconfig import MiniConfig
from ..lib import url_util
from ..native import get_native_driver

LOG_FORMATTER = "%(levelname)-5.5s %(asctime)s %(filename)-10s %(funcName)-15s %(lineno)-3d %(message)s"

MAC_DEVTOOL_PATH = "/Applications/美团小程序开发者工具.app/Contents/MacOS/美团小程序开发者工具"
LINUX_DEVTOOL_PATH = "/user/bin/mmpstudio"
WINDOWS_DEVTOOL_PATH = "cli"
LINUX_DEVTOOL_PSNAME = "mmpstudio"
MAC_DEVTOOL_PSNAME = "美团小程序开发者工具.app"
UPLOAD_URL = "https://stream.weixin.qq.com/weapp/UploadFile"
TEST_PORT = 58688
MPIUM_SERVER_HOST = "mpium-server.sankuai.com"
AUTOMATOR_URL = "http://s3plus.sankuai.com/v1/mss_de6928b9387d43f0b5da79507447e8f2/wegs-data/automator-files/mmp/prod"

# source_path是存放资源文件的路径
cur_path = os.path.dirname(os.path.realpath(__file__))
resource_path = os.path.join(os.path.dirname(cur_path), "wx_resources")
if not os.path.exists(resource_path):
    os.mkdir(resource_path)


class LogLevel(object):
    INFO = 20
    DEBUG_SEND = 12
    METHOD_TRACE = 11
    DEBUG = 9


def build_version():
    config_path = os.path.join(os.path.dirname(__file__), "version.json")
    if not os.path.exists(config_path):
        return {}
    else:
        with open(config_path, "rb") as f:
            version = json.load(f)
            return version


class MMPMinium(MiniumObject):
    """
    自动化入口
    """

    def __init__(self, conf: MiniConfig = None, uri="ws://localhost", native=None, **kwargs):
        """
        初始化
        :param uri: WebSocket 地址
        :param conf: 配置
        :param native: native实例
        """
        super().__init__()
        if not conf:
            conf = MiniConfig()
        elif isinstance(conf, dict):
            conf = MiniConfig(conf)
        self.conf = conf
        if native is None and conf.device_desire and conf.platform:
            self.native = get_native_driver(conf.platform, conf)
        else:
            self.native = native
        self.host_app = conf.get("mmp_ide_config", {}).get("host_app", None)
        self.simulator_env = conf.get("mmp_ide_config", {}).get("simulator_env", None)
        self.version = build_version()
        self.logger.info(self.version)
        self.start_cmd = ""
        self.app = None
        self.connection = None
        self.platform = conf.platform
        test_port = str(conf.test_port) if conf.get("test_port", None) else str(TEST_PORT)
        self.uri = uri + ":" + test_port + "/automator"
        self.test_port = test_port
        self.open_id = conf.get("account_info", {}).get("open_id", None)
        self.ticket = conf.get("account_info", {}).get("ticket", None)
        self.project_path = conf.get("project_path", None)
        self.is_remote = False
        self.launch_first_page = False
        self.automator_ready = False

        if conf.get("dev_tool_path", None):
            self.dev_tool_path = conf.dev_tool_path
        elif "Linux" in platform.platform():
            self.dev_tool_path = LINUX_DEVTOOL_PATH
        elif "Darwin" in platform.platform() or "macOS" in platform.platform():
            self.dev_tool_path = MAC_DEVTOOL_PATH
        else:
            raise MiniConfigError("Dev tool doesn't support current OS yet")
        self._is_windows = "Windows" in platform.platform()

        if "Linux" in platform.platform():
            self.psName = LINUX_DEVTOOL_PSNAME
        elif "Darwin" in platform.platform() or "macOS" in platform.platform():
            self.psName = MAC_DEVTOOL_PSNAME
        else:
            raise MiniConfigError("Dev tool doesn't support current OS yet")

        if self.platform == "ide":
            self.launch_dev_tool()
        else:
            self.enable_remote_debug()

    def __del__(self):
        self.native = None

    def __getattr__(self, name):
        """
        当minium中方法不存在且native中存在，返回native的方法
        """
        if self.native:
            item = getattr(self.native, name)
            if callable(item):
                return item
        raise AttributeError("'%s' object has no attribute '%s'" % (self.__class__.__name__, name))

    def _dev_cli(self, cmd, match=""):
        if not self.dev_tool_path or not os.path.exists(self.dev_tool_path):
            raise MiniConfigError("dev_tool_path: %s not exists" % self.dev_tool_path)
        return self.do_shell(cmd=cmd, print_msg=False, match=match)

    def enable_remote_debug(self):
        """
        获取qr code
        """
        if self.project_path:
            # 准备 automator_server
            base_ws_url = "wss://%s/ws/" % (MPIUM_SERVER_HOST)
            driver_base_ws_url = "ws://%s/ws/" % (MPIUM_SERVER_HOST)
            new_session_url = "http://%s/newSession" % (MPIUM_SERVER_HOST)

            self.sessionId = requests.get(new_session_url).json().get("id")
            automator_server = "%sclient?sessionId=%s" % (base_ws_url, self.sessionId)

            # 准备 automator_url
            automator_url = self.conf.get("automator_url", None)
            if automator_url is None:
                automator_url = AUTOMATOR_URL

            # 准备 target_path, 为了在target_path 上增加 automator_sever
            target_path = url_util.get_query_arg(self.project_path, "targetPath") or self.conf.get("target_path", None)
            fe_connect = target_path is not None and self.conf.get("fe_connect", False)
            if fe_connect:
                # target_path = url_util.update_query_args(target_path, ["automatorServer", automator_server])
                target_path += "?automatorServer=" + automator_server

            # 准备 qr_code
            qr_code = url_util.update_query_args(
                self.project_path,
                [
                    "automatorServer",
                    automator_server if not fe_connect else None,
                    "automatorUrl",
                    automator_url if not fe_connect else None,
                    "targetPath",
                    target_path,
                ],
            )
            # if (url_util.get_query_arg(self.project_path, "reload") is None):
            #     qr_code = url_util.update_query_args("reload", "true")

            self.qr_code = qr_code
            self.logger.info(self.qr_code)
            # driver ws 连接地址
            self.uri = driver_base_ws_url + "driver?sessionId=%s" % self.sessionId
            self.connect_automator_server()
        else:
            self.logger.warning("Can not find project_path in config")

    def connect_automator_server(self):
        i = 3
        while i:
            try:
                self.logger.info("Trying to connect automator server ...")
                self.logger.info(self.uri)
                connection = Connection(
                    self.uri, timeout=self.conf.get("request_timeout"), app=self.conf.get("app"), auto_reconnect=True
                )
                self.connection = connection
            except Exception as e:
                self.logger.exception(e)
                i -= 1
                if i == 0:
                    raise MiniConnectError("three times try to connect auto server has all fail ...")
                continue
            else:
                break

    def afterAppConnected(self):
        self.app = App(
            self.connection,
            self.conf.get("auto_relaunch"),
            native=self.native,
            platform=self.platform,
            app=self.conf.get("app"),
        )

    def reload(self):
        self.connection.send("MMPNative.openUrl", {"url": self.qr_code})

    def check_devtools_running(self):
        running = False
        result = self.do_shell(cmd="msc check")
        for i in range(len(result)):
            if "ready" in result[i]:
                open = self.open_automator()
                if open:
                    running = True
        return running

    def open_automator(self):
        project_config_path = os.path.join(self.project_path, "mmp.config.json")
        if not os.path.exists(project_config_path):
            return False
        try:
            with open(project_config_path, "r") as f:
                config = json.loads(f.read())
            automator = config.get("automator", False)
            if automator:
                return True
            config["automator"] = True
            config["audits"] = False
            with open(project_config_path, "w") as f:
                json.dump(config, f)
            self.compile()
            self.wait_for_first_page_launch()
            self.wait_automator_ready()
            return True
        except Exception:
            return False

    def wait_automator_ready(self):
        def on_message(ws, message):
            self.logger.debug("RECV > %s" % (message))
            msg = json.loads(message)
            method = msg["method"]
            if method == "App.initialized":
                self.automator_ready = True
                ws.close()

        def on_error(ws, error):
            self.logger.info("automator connect occur error")
            self.logger.error(error)

        def on_close():
            self.logger.info("automator connect closed")

        def on_open():
            self.logger.info("Connect to automator successfully")

        ws = websocket.WebSocketApp(
            url=self.uri,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open,
        )
        thread = threading.Thread(target=ws.run_forever, args=())
        thread.daemon = True
        thread.start()
        i = 30
        while i:
            if self.automator_ready:
                break
            else:
                i -= 1
                if i == 0:
                    ws.close()
                    raise MiniAppError("Automator not ready, please retry open your project or retry compile")
                time.sleep(1)

    def launch_dev_tool(self):
        ide_running = self.check_devtools_running()
        if not ide_running:
            # start dev tool with mpium model
            self.logger.info("Starting dev tool and launch MiniProgram project ...")

            # 启动 dev_tool
            if self.project_path:
                if not os.path.exists(self.project_path):
                    raise MiniConfigError("project_path: %s not exists" % self.project_path)
                if not os.path.isdir(self.project_path):
                    raise MiniConfigError("project_path: %s is not directory" % self.project_path)
                self.kill()
                self.openDevTool()
                self.compile()
                self.wait_for_first_page_launch()
                self.wait_automator_ready()
            else:
                raise MiniConfigError(
                    "Can not find project_path in config, that means you must open dev tool by automation way first"
                )
        # 连接
        try:
            self.connect_dev_tool()
        except MiniConnectError as e:
            self.logger.warning("Please ensure your local address like 127.0.0.1 or localhost is not pass by proxy")
            self.logger.warning("Please ensure the version of base lib in dev tool is upper than 2.7.5")
            self.logger.warning("Try to set a bigger number into request_time in config")
            raise e
        except MiniLaunchError as e:
            self.logger.error(f"{str(e)}, restart now...")
            self.connection.send("Tool.close")
            time.sleep(5)
            self.logger.info("Starting dev tool again...")
            self._dev_cli(self.start_cmd)
            self.connect_dev_tool()
            # self.launch_dev_tool_with_login()

    def connect_dev_tool(self):
        i = 3
        while i:
            try:
                self.logger.info("Trying to connect Dev tool ...")
                self.logger.info(self.uri)
                connection = Connection(
                    self.uri, timeout=self.conf.get("request_timeout"), app=self.conf.get("app"), auto_reconnect=True
                )
                self.connection = connection
                self.app = App(
                    connection,
                    self.conf.get("auto_relaunch"),
                    native=self.native,
                    platform=self.platform,
                    app=self.conf.get("app"),
                )
            except Exception as e:
                self.logger.exception(e)
                i -= 1
                if i == 0:
                    raise MiniConnectError("three times try to connect Dev tool has all fail ...")
                continue
            else:
                break
        return True

    def commonRequest(self, path):
        user_path = os.path.expanduser("~")
        server_config_path = os.path.join(user_path, ".mmp-studio", "server.config.json")
        try:
            config = json.loads(open(server_config_path).read())
            request_uri = "http://" + str(config["address"]) + ":" + str(config["port"]) + path
            response = requests.get(request_uri)
            return response.json()
        except Exception as e:
            raise e

    def compile(self):
        self.logger.info("Trying to compile project ...")
        i = 2
        while i:
            response = self.commonRequest("/api/v1/compileProject")
            if not response.get("success", True):
                i -= 1
                if i == 0:
                    raise MiniAppError(
                        response.get("message", "compile project failed, please check your code works well")
                    )
                time.sleep(5)
            else:
                self.logger.info("Compile successfully")
                break

    def closeDevTool(self):
        try:
            self.commonRequest("/api/v1/quitApp")
            time.sleep(1)
        except Exception:
            self.logger.info("")

    def openDevTool(self):
        self.start_cmd = (
            "msc open -s %s -k -t -p %s --host-app=%s --simulator-env=%s --project-config=%s --launch-mode=%s"
            % (
                self.project_path,
                self.test_port,
                self.host_app if self.host_app else "",
                self.simulator_env if self.simulator_env else "",
                {},
                "automator",
            )
        )
        self._dev_cli(self.start_cmd, "打开开发者工具成功")

    def get_process_id(self, psName):
        child = subprocess.Popen(["pgrep", "-f", psName], stdout=subprocess.PIPE, shell=False)
        pids = str(child.communicate()[0], "utf-8").split("\n")
        port_pid = (
            os.popen("netstat -anvp tcp | grep %s | awk '{print $9}' | awk -F\" / \" '{ print $1 }'" % self.test_port)
            .read()
            .split("/")[0]
        )
        if port_pid:
            pids.append(port_pid)
        return " ".join(pids)

    def kill(self):
        pid = self.get_process_id(self.psName)
        if pid:
            os.system("kill -9 %s" % pid)
            time.sleep(1)

    def do_shell(self, cmd, print_msg=False, match=""):
        p = subprocess.Popen(cmd, shell=True, stderr=subprocess.STDOUT, stdout=subprocess.PIPE)
        result = []
        for line in iter(p.stdout.readline, b""):
            line = line.rstrip().decode("utf8")
            if print_msg:
                print(line)
            if match and match in line:
                result = line
                break
            result.append(line)
        return result

    def wait_for_first_page_launch(self):
        ws_host = "127.0.0.1"
        ws_port = self.test_port
        base_url = "ws://%s:%s/audits" % (
            ws_host,
            ws_port,
        )

        def on_message(ws, message):
            self.logger.debug("RECV > %s" % (message))
            msg = json.loads(message)
            method = msg["method"]
            if method == "MMP.onLaunchFirstPage":
                self.launch_first_page = True
                self.logger.info("Launch first page successfully")
                ws.close()
            elif method == "MMP.onAppLaunchError":
                ws.close()
                raise MiniAppError(message)

        def on_error(ws, error):
            self.logger.info("Audits manager connect occur error")
            self.logger.error(error)

        def on_close():
            self.logger.info("Audits manager connect closed")

        def on_open():
            self.logger.info("Connect to audits manager successfully")

        ws = websocket.WebSocketApp(
            url=base_url,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open,
        )
        thread = threading.Thread(target=ws.run_forever, args=())
        thread.daemon = True
        thread.start()
        i = 300
        while i:
            if self.launch_first_page:
                break
            else:
                i -= 1
                if i == 0:
                    ws.close()
                    raise MiniAppError("Launch first page error, please ensure your code works well")
                time.sleep(1)

    def get_app_config(self):
        """
        获取 app 的配置
        :return: object
        """
        raise NotImplementedError

    def get_system_info(self):
        """
        获取系统信息
        :return:
        """
        return self.app.call_wx_method("getSystemInfoSync").get("result", {"result": {}}).get("result", None)

    def clear_auth(self):
        """
        清除用户授权信息. 公共库 2.9.4 开始生效
        :return:
        """
        # TODO WEGS
        raise NotImplementedError

    def get_test_accounts(self):
        """
        获取已登录的真机账号
        :return: list [{openid, nickName}]
        """
        # TODO WEGS
        raise NotImplementedError

    def shutdown(self):
        """
        关闭 Driver, 释放native引用
        :return: status
        """
        # TODO WEGS
        raise NotImplementedError

    def release(self):
        # """
        # 释放所有资源, 不允许在case中调用
        # :return: None
        # """
        # 释放native
        if getattr(self.native, "mini", None):
            self.native.mini = None  # IDE native借用minium通信通道交互
        self.native = None
        # 释放app
        if self.is_remote:
            try:
                self.logger.info("MiniProgram closing")
                self.app.exit()  # 退出小程序
            except (MiniTimeoutError, MiniAppError, WebSocketConnectionClosedException) as e:
                self.logger.exception(f"Close app excrption:{e}")
            finally:
                if self.app is not None:
                    self.app.native = None
                    self.app = None
        # 释放connection
        try:
            self.connection.system_close = True
            # self.connection.send_async("Tool.close")
        except WebSocketConnectionClosedException:
            pass
        finally:
            if self._wait(lambda: not self.connection._is_connected, 5, 1):  # already closed
                self.connection.remove_all_observers()
            else:
                self.connection.destroy()


if __name__ == "__main__":
    mini = MMPMinium()
