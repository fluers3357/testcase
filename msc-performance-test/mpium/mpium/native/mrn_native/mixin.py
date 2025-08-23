from datetime import datetime
from io import TextIOWrapper
import os
import time
import json
import requests
import threading
import subprocess
import traceback
from ...lib import url_util
from ...miniprogram.base_driver.connection import Connection

NATIVE_COMMND_PREFIX = "MRNNative."

MPIUM_SERVER_HOST = "mpium-server.sankuai.com"
# MPIUM_SERVER_HOST = "mpium-server.fe.test.sankuai.com"
AUTOMATOR_URL = "https://s3plus.sankuai.com/v1/mss_de6928b9387d43f0b5da79507447e8f2/wegs-data/automator-files/mrn/prod"
TRANSFER_URL = "imeituan://www.meituan.com/mrn/mrnautomator"


class Mixin:
    def __init__(self):
        pass

    def get_transfer_url(self) -> str:
        return None

    def getSessionSummary(self):
        """
        获取session的摘要信息
        {
            "id":"c03c5f50-2a6c-11ed-a7c1-431ec85327be",
            "driver":{
                "closed":false,
                "connectTimes":1,
                "lastConnectTime":1662088210625
                "aliveTime":1662088248106,
                "type":"driver",
                "cacheSize":0,
                "alive":true,
                "delay":4
            },
            "client":{
                "closed":false,
                "connectTimes":1,
                "lastConnectTime":1662088209389,
                "aliveTime":1662088248088,
                "type":"client",
                "cacheSize":0,
                "alive":true,
                "delay":83
            }
        }
        """
        if self.sessionId is None:
            return None
        new_session_url = "http://%s/session/%s" % (MPIUM_SERVER_HOST, self.sessionId)

        response = requests.get(new_session_url).json()
        if not response.get("success"):
            return None
        return response.get("data")

    def init_connection_info(self):
        """
        获取qr code
        """
        if hasattr(self, "sessionId") and hasattr(self, "client_url") and hasattr(self, "driver_url"):
            return
        project_path = self.full_conf.get("project_path")
        self.transfer_url = self.full_conf.get("transfer_url", TRANSFER_URL)
        if project_path:
            # 准备 automator_server
            self.app_id = url_util.get_query_arg(project_path, "appId")
            base_ws_url = "wss://%s/ws/" % (MPIUM_SERVER_HOST)
            driver_base_ws_url = "ws://%s/ws/" % (MPIUM_SERVER_HOST)
            new_session_url = "http://%s/newSession" % (MPIUM_SERVER_HOST)

            self.sessionId = requests.get(new_session_url).json().get("id")
            self.automator_server = "%sclient?sessionId=%s" % (
                base_ws_url,
                self.sessionId,
            )
            # 准备 automator_url
            automator_url = self.full_conf.get("automator_url", None)
            if automator_url is None:
                automator_url = AUTOMATOR_URL
            self.automator_url = automator_url
            # transfer_appid = self.full_conf.get("transfer_appid", None)
            transfer_appid = None
            transfer_url = self.get_transfer_url()
            # 准备 client_url
            if transfer_url:
                query = {
                    "mrn_automatorServer": self.automator_server,
                }
                self.client_url = url_util.append_query(transfer_url, query)
            else:
                self.client_url = url_util.update_query_args(
                    project_path,
                    [
                        "mrn_automatorServer",
                        self.automator_server,
                    ],
                    transfer_appid,
                )
            self.logger.info("client_url:  " + self.client_url)

            self.driver_url = driver_base_ws_url + "driver?sessionId=%s" % self.sessionId
        else:
            self.logger.warning("Can not find project_path in config")

    def connect_automator_server(self):
        if hasattr(self, "connection"):
            return
        i = 3
        while i:
            try:
                self.logger.info("Trying to connect automator server ...")
                self.logger.info(self.driver_url)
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

    # 登录
    def mt_login(self, account, password, timeout=3):
        def login():
            return self.mt_input_login(account, password, timeout)

        return self.mini.app.call_block_wx_method("mtLogin", None, login)

    def check_location(self, params):
        providers = ["gps", "wifi", "network", "unkonwn"]
        result = None
        for k, v in params.items():
            if k == "provider":
                if v not in providers:
                    result = f"provider expect to get one of {providers}, but '{v}'"
            else:
                if not isinstance(v, (int, float)):
                    result = f"{k} expect type was <class 'int'> or <class 'float'>, but {type(v)}"
        return result

    # set location sequence
    def mt_set_location_sequence(self, mini, params=None):
        if params is None or not isinstance(params, dict):
            raise Exception(f"mt_set_location_sequence: params expect type was <class 'dict'>, but {type(params)}")
        locations = params["locations"]
        for i in range(len(locations)):
            location = locations[i]
            check_result = self.check_location(location)
            if check_result is not None:
                raise Exception(f"mt_set_location_sequence: {check_result}")
        self.connection.send(NATIVE_COMMND_PREFIX + "setLocationSequence", params)

    # open url
    def mt_open_url(self, url=None):
        if url is None:
            raise Exception(f"mt_open_url: url is empty")
        self.connection.send(NATIVE_COMMND_PREFIX + "openUrl", {"url": url})

    """
     {
        "appId": "",
        "url": "",
        "cacheTimeout": ""
      }
    """

    def mt_mock_ddd(self, mini, infos, batchCheckUpdateUrl=None):
        if infos is None:
            infos = []
        if not isinstance(infos, list):
            infos = [infos]
        params = {"infos": infos}
        if batchCheckUpdateUrl is not None:
            params["batchCheckUpdateUrl"] = batchCheckUpdateUrl
        return self.connection.send(NATIVE_COMMND_PREFIX + "mockDDD", params)

    def mt_restore_mock_ddd(self, mini, appIds):
        if appIds is None:
            appIds = []
        if not isinstance(appIds, list):
            appIds = [appIds]
        return self.connection.send(NATIVE_COMMND_PREFIX + "restoreMockDDD", {"appIds": appIds})

    def mt_get_version_info(self, mini):
        return self.connection.send(NATIVE_COMMND_PREFIX + "getVersionInfo", {})

    """
    参数举例:
    {
        "mrn_config":
        {
            "keep_alive_time": 300
        },
        "mrn_update":
        {
            "batch_update_time": 1
        }
    }
    """

    def mt_mock_horn(self, mini, hornConfig):
        return self.connection.send(NATIVE_COMMND_PREFIX + "mockHorn", hornConfig)

    def mt_restore_mock_horn(self, mini):
        return self.connection.send(NATIVE_COMMND_PREFIX + "restoreMockHorn", {})

    def mt_get_engine_pool_info(self, mini):
        return self.connection.send(NATIVE_COMMND_PREFIX + "getEnginePoolInfo", {})

    # def inspect_process(self, p: subprocess.Popen, f: TextIOWrapper):
    #     while True:
    #         returnCode = p.poll()
    #         if returnCode is not None:
    #             f.write("process {} terminated, returnCode = {}".format(p.pid, returnCode))
    #             return
    #         time.sleep(1)
    def log_cat(self, mini, cmd, log_name, filterOrAcceptor=None):
        if log_name is None:
            raise Exception("please set log_name")
        logs_output_path = os.path.join(mini.test_config.get("case_output", ""), "logcat")
        if not os.path.exists(logs_output_path):
            os.makedirs(logs_output_path)
        output_file = os.path.join(
            logs_output_path,
            log_name if log_name.endswith(".log") else log_name + ".log",
        )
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
