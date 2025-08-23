import os
import subprocess
import threading
import time
import traceback
import json
from datetime import datetime
from io import TextIOWrapper
from urllib.parse import quote

import requests

from ...lib import url_util
from ...miniprogram.base_driver.connection import Connection

NATIVE_COMMND_PREFIX = "KNB"

# MPIUM_SERVER_HOST = "mpium-server.sankuai.com"
MPIUM_SERVER_HOST = "mpium-server.fe.test.sankuai.com"


class Mixin:
    def __init__(self):
        pass

    def init_connection_info(self):
        project_path = self.full_conf.get("project_path")
        if project_path:
            # 准备 automator_server
            self.app_id = url_util.get_query_arg(project_path, "appId")
            base_ws_url = f"wss://{MPIUM_SERVER_HOST}/ws/"
            driver_base_ws_url = f"ws://{MPIUM_SERVER_HOST}/ws/"
            new_session_url = f"http://{MPIUM_SERVER_HOST}/newSession"

            self.sessionId = requests.get(new_session_url).json().get("id")
            self.logger.info("sessionId:  " + self.sessionId)
            self.automator_server = f"{base_ws_url}client?sessionId={self.sessionId}"
            # 更新客户端URL，添加automatorServer参数，Android 需要用到
            self.client_url = f"imeituan://www.meituan.com/knb?url=https://knb.sankuai.com/page/434&mpiumAutomatorServer={quote(self.automator_server)}"
            self.driver_url = f"{driver_base_ws_url}driver?sessionId={self.sessionId}"
        else:
            self.logger.warning("Can not find project_path in config")

    def connect_automator_server(self):
        i = 3
        while i:
            try:
                self.logger.info("Trying to connect automator server ...")
                connection = Connection(
                    self.driver_url,
                    timeout=self.full_conf.get("request_timeout"),
                    app=self.full_conf.get("app"),
                    auto_reconnect=True,
                    app_id=self.app_id,
                )
                self.connection = connection
            except Exception as e:
                self.logger.exception(e)
                i -= 1
                if i == 0:
                    raise Exception("three times try to connect auto server has all fail ...")
                continue
            else:
                break

    def ping_client(self, times):
        success = self.connection.ping(times, 3)
        if not success:
            raise Exception("ping client failed, because client connection is not established.")

    def log_cat(self, mini, cmd, log_name, filterOrAcceptor=None):
        if log_name is None:
            raise Exception("please set log_name")
        logs_output_path = os.path.join(mini.test_config.get("case_output", ""), "logcat")
        if not os.path.exists(logs_output_path):
            os.makedirs(logs_output_path)
        output_file = os.path.join(logs_output_path, log_name if log_name.endswith(".log") else log_name + ".log")
        p = subprocess.Popen(cmd.split(), stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        self.logs_dict[log_name] = p.pid

        f: TextIOWrapper = None
        try:
            f = open(output_file, "a+")
        except Exception as e:
            self.logger.error(f"create log file {output_file} failed.")
            self.logger.error(traceback.format_exc())
        else:
            with f:
                self.logs_file_dict[log_name] = f
                f.write(f"{datetime.now()} pid: {p.pid}\n")
                # threading.Thread(target=self.inspect_process, args=(p, f)).start()
                for line in iter(p.stdout.readline, b""):
                    decodeExpection = None
                    try:
                        lineStr = line.rstrip().decode("utf8")
                    except Exception as e:
                        decodeExpection = e

                    if decodeExpection is not None:
                        f.write("[mpium]decode log line failed.\n")
                    else:
                        if hasattr(filterOrAcceptor, "__call__"):
                            if filterOrAcceptor(lineStr):
                                f.write(lineStr + "\n")
                        elif isinstance(filterOrAcceptor, str):
                            if filterOrAcceptor in lineStr:
                                f.write(lineStr + "\n")
                        else:
                            f.write(lineStr + "\n")
                while True:
                    returnCode = p.poll()
                    if returnCode is not None:
                        break
                    time.sleep(1)
                f.write(f"{datetime.now()}----------- native log process exit, returnCode = {returnCode}\n")

    def flush_logcat(self, mini=None, log_name=None):
        if self.logs_file_dict.get(log_name) is not None:
            f: TextIOWrapper = self.logs_file_dict[log_name]
            if f is not None and not f.closed:
                f.flush()

    def enable_logcat(self, mini=None, log_name=None, filter=None):
        """
        "filter": 可以传字符串，或者函数。
            如果传字符串则会使用该字符串作为关键字过滤每一行日志
            如果传函数，可以在函数中自行判断是否需要写入日志文件，返回 True 则表示需要写入。

        返回值为日志文件的绝对路径
        """
        if log_name is None or log_name == "":
            raise Exception("logname is empty")
        if self.logs_dict.get(log_name) is not None:
            raise Exception("dumplicate logname")
        logs_output_path = os.path.join(mini.test_config.get("case_output", ""), "logcat", log_name + ".log")
        threading.Thread(target=self.logcat, args=(mini, log_name, filter)).start()
        time.sleep(1)
        return logs_output_path

    def disable_logcat(self, mini=None, log_name=None):
        def stop(log_name):
            retry_times = 1
            pid = self.logs_dict.get(log_name, None)
            if pid is None:
                self.logger.error("log_name: %s not exists" % (log_name))
            else:
                while retry_times >= 0:
                    try:
                        self.logger.warning(f"kill ps ${pid}")
                        os.kill(int(pid), 9)
                        break
                    except Exception:
                        retry_times -= 1

            if self.logs_dict.get(log_name) is not None:
                del self.logs_dict[log_name]
            else:
                self.logger.warning("logs_dict has no %s" % (log_name))

            if self.logs_file_dict.get(log_name) is not None:
                del self.logs_file_dict[log_name]
            else:
                self.logger.warning("logs_file_dict has no %s" % (log_name))

        if log_name is None:
            # 停止所有logcat
            for key in list(self.logs_dict.keys()):
                stop(key)
        else:
            stop(log_name)

    # open url
    def mt_open_url(self, url=None):
        """
        打开指定URL

        Args:
            url (str): 要打开的URL

        Returns:
            返回打开URL的结果
        """
        if url is None:
            raise Exception("mt_open_url: url is empty")
        return self.connection.sendKNBMessage("KNB.openUrl", {"url": url})

    # 关闭页面
    def close_page(self):
        """
        关闭当前页面
        """
        return self.connection.sendKNBMessage("KNB.nativeClosePage")

    # 重新加载页面
    def reload_page(self):
        """
        重新加载当前页面
        """
        return self.connection.sendKNBMessage("KNB.reloadWebView")

    # 获取WebView信息
    def get_webview_info(self, info_type):
        """
        获取 WebView 相关信息的公共方法

        Args:
            info_type (str): 信息类型,可选值: UA/containerName/initialURL/currentUrl/Cookie

        Returns:
            返回对应类型的 WebView 信息
        """
        return self.connection.sendKNBMessage("KNB.getWebViewInfo", {"type": info_type})

    # 获取UA
    def getUA(self):
        """
        获取WebView的UA信息
        """
        return self.get_webview_info("UA")

    # 获取容器名称
    def getContainerName(self):
        """
        获取容器名称
        """
        return self.get_webview_info("containerName")

    # 获取初始URL
    def getInitialURL(self):
        """
        获取初始URL
        """
        return self.get_webview_info("initialURL")

    # 获取当前URL
    def getCurrentUrl(self):
        """
        获取当前URL
        """
        return self.get_webview_info("currentUrl")

    # 获取Cookie
    def getCookie(self):
        """
        获取Cookie
        """
        return self.get_webview_info("Cookie")

    # 设置Cookie
    def set_cookie(self, cookies):
        """
        设置指定域名下的 Cookie

        Args:
            cookies (list): Cookie 配置列表,每个 cookie 包含:
                - domainList: 域名
                - name: cookie 名称
                - value: cookie 值
                - expires: 过期时间(秒)

        Returns:
            返回 KNB.mockSetCookie 的调用结果
        """
        return self.connection.sendKNBMessage("KNB.mockSetCookie", {"cookies": cookies})

    # 获取离线包
    def get_offline_bundle(self):
        """
        获取离线包信息

        Returns:
            dict: 返回离线包相关信息
        """
        return self.connection.sendKNBMessage("KNB.getOfflineBundle")

    # 执行JS
    def execute_js(self, script):
        """
        在WebView中执行JavaScript代码

        Args:
            script (str): 要执行的JavaScript代码

        Returns:
            返回JavaScript执行结果
        """
        return self.connection.sendKNBMessage("KNB.executeJS", {"script": script})

    # 调用桥方法
    def call_wx_method(self, method, args=None, sync_type="auto", is_capture_fail=True):
        """
        调用KNB桥方法

        Args:
            method (str): 方法名称，如msi.openPage
            args (dict): 方法参数
            sync_type (str): 同步类型，auto/sync/async
            is_capture_fail (bool): 失败时是否截图

        Returns:
            返回桥方法调用结果
        """
        try:
            script = self._build_bridge_call_script(method, args, sync_type)
            return self.execute_js(script)
        except Exception:
            if is_capture_fail:
                self.capture_all(f"call_wx_method_exception_{method}")
            raise

    def _build_bridge_call_script(self, method, args=None, sync_type="auto"):
        """
        构建桥调用的JavaScript脚本

        Args:
            method (str): 方法名称
            args (dict): 方法参数
            sync_type (str): 同步类型

        Returns:
            str: 构建好的JavaScript脚本
        """
        if args is None:
            args = {}

        # 添加成功和失败回调
        args_with_callback = args.copy()
        args_with_callback.update({
            "success": "function(res){ console.log(res); }",
            "fail": "function(err){ console.log(err); }",
        })

        # 构建调用脚本
        script = f"{method}({json.dumps(args_with_callback)})"
        return script

    # 导航到页面
    def navigate_to(self, url, params=None, is_wait_url_change=True):
        """
        跳转到对应的页面

        Args:
            url (str): 跳转的url
            params (dict): 跳转的参数
            is_wait_url_change (bool): 是否等待URL跳转成功

        Returns:
            返回跳转结果
        """
        full_url = url
        if params:
            query_string = "&".join([f"{k}={v}" for k, v in params.items()])
            if "?" in url:
                full_url = f"{url}&{query_string}"
            else:
                full_url = f"{url}?{query_string}"

        return self.mt_open_url(full_url)

    # 重定向到页面
    def redirect_to(self, url, params=None, is_wait_url_change=True):
        """
        关闭当前页面，重定向到应用内的某个页面

        Args:
            url (str): 跳转的url
            params (dict): 跳转的参数
            is_wait_url_change (bool): 是否等待URL跳转成功

        Returns:
            返回重定向结果
        """
        # 先关闭当前页面
        self.close_page()
        # 然后导航到新页面
        return self.navigate_to(url, params, is_wait_url_change)

    # 返回上一页
    def go_back(self):
        """
        返回上一页
        """
        return self.connection.sendKNBMessage("KNB.nativeClosePage")

    # 冷启动KNB页面
    def cold_start_knb(self, url=None):
        """
        冷启动：杀掉app，重启并打开KNB页面

        Args:
            url (str): 要打开的KNB页面URL
        """
        # 停止应用
        self.stop_app()
        time.sleep(3)
        # 启动应用
        self.start_app()
        # 如果提供了URL，则打开该URL
        if url:
            self.mt_open_url(url)

    def stop_app(self):
        """
        停止应用
        """
        self.native.stop_app()

    def start_app(self):
        """
        启动应用
        """
        self.native.start_app()
