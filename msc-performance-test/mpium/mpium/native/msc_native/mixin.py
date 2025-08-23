import json
import os
import subprocess
import threading
import time
import traceback
from datetime import datetime
from io import TextIOWrapper

import requests

from ...lib import url_util
from ...miniprogram.base_driver.connection import Connection

NATIVE_COMMND_PREFIX = "MSCNative."

MPIUM_SERVER_HOST = "mpium-server.sankuai.com"
# MPIUM_SERVER_HOST = "mpium-server.fe.test.sankuai.com"
AUTOMATOR_URL = "https://s3plus.sankuai.com/v1/mss_de6928b9387d43f0b5da79507447e8f2/wegs-data/automator-files/msc/prod"
TRANSFER_URL = "imeituan://www.meituan.com/messagecenter"


class Mixin:
    def __init__(self):
        # 日志订阅状态管理
        self.log_subscription = {
            "active": False,  # 是否正在订阅
            "key_words": [],  # 关键字列表
            "log_name": None,  # 日志文件名
            "filter": None,  # 过滤器函数或字符串
            "output_file": None,  # 输出文件句柄
            "file_lock": None,  # 文件写入锁
        }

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
            base_ws_url = f"wss://{MPIUM_SERVER_HOST}/ws/"
            driver_base_ws_url = f"ws://{MPIUM_SERVER_HOST}/ws/"
            new_session_url = f"http://{MPIUM_SERVER_HOST}/newSession"

            self.sessionId = requests.get(new_session_url).json().get("id")
            self.logger.info("sessionId:  " + self.sessionId)
            self.automator_server = "%sclient?sessionId=%s" % (base_ws_url, self.sessionId)
            # 准备 automator_url
            automator_url = self.full_conf.get("automator_url", None)
            if automator_url is None:
                automator_url = AUTOMATOR_URL
            self.automator_url = automator_url
            self.logger.info("automator_url:  " + self.automator_url)
            # transfer_appid = self.full_conf.get("transfer_appid", None)
            transfer_appid = None
            transfer_url = self.get_transfer_url()
            # 准备 client_url
            if transfer_url:
                query = {
                    "automatorServer": self.automator_server,
                    "automatorUrl": self.automator_url,
                    # 部分包使用了 msc_ 前缀
                    "msc_automatorServer": self.automator_server,
                    "msc_automatorUrl": self.automator_url,
                }
                self.client_url = url_util.append_query(transfer_url, query)
            else:
                self.client_url = url_util.update_query_args(
                    project_path,
                    [
                        "automatorServer",
                        self.automator_server,
                        "automatorUrl",
                        self.automator_url,
                        # 部分包使用了 msc_ 前缀
                        "msc_automatorServer",
                        self.automator_server,
                        "msc_automatorUrl",
                        self.automator_url,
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

    # 修改mmpsdk版本
    def change_sdk_version(self, mini, version=None):
        if version is None:
            self.logger.warning("Please input sdk version in the method")
            return False
        bundle = {}
        next_bundle = {"bundles": []}
        test_mmpsdk = "https://msstest-corp.sankuai.com/v1/mss_YYj7uWYVx0aZutA5O5LKww==/mmp/mmpsdk.%s.json" % version
        prod_mmpsdk = "https://portal-portm.meituan.com/mmp/versions/%s" % version
        check_update_url = url_util.get_query_arg(self.qr_code, "checkUpdateUrl")
        response = None
        try:
            # 先获取test环境mmpsdk, 如果获取失败则获取prod环境mmpsdk
            response = requests.get(test_mmpsdk)
            if response.status_code != 200:
                response = requests.get(prod_mmpsdk)
        except Exception as e:
            self.logger.warning("Please check the mmp version exists of you set")
        data = response.json()
        dist = data.get("dist")
        mmpsdk = dist.get("zip")
        dioMmpsdk = dist.get("dio")
        try:
            last_update_data = requests.get(check_update_url)
            if last_update_data.status_code == 200:
                last_data = last_update_data.json()
                bundle = last_data.get("bundles")[0]
                bundle["mmpsdk"] = mmpsdk
                bundle["dioMmpsdk"] = dioMmpsdk
                next_bundle["bundles"].append(bundle)
        except Exception as e:
            self.logger.warning("The last update data was not obtained")
        # 把新生成的checkUpdateUrl写入portm
        url = "http://portm.sankuai.com/api/nisper"
        uri = "http://portal-portm.sankuai.com/test/jiangqifan/mmpium/%s" % int(round(time.time() * 1000))
        payload = json.dumps(["files.save", {"uri": uri, "type": 1, "value": json.dumps(next_bundle)}])
        headers = {
            "Portm-AppKey": "com.sankuai.fe.portm.manager",
            "Portm-AppSecret": "a14c3323-ddf0-48fe-8e91-e0fdd46001d0",
            "Portm-token": "bb1de849-db6a-4d7f-ac1d-adc7b343851c",
            "Content-Type": "application/json",
        }
        response = requests.request("POST", url, headers=headers, data=payload)
        self.qr_code = url_util.update_query_args(self.qr_code, ["checkUpdateUrl", uri, "reload", "true"])
        self.mt_open_url(mini, self.qr_code)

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

    # mock location
    # 实际case未使用
    def mt_mock_location(self, mini, params=None):
        if params is None or not isinstance(params, dict):
            raise Exception(f"mt_mock_location: params expect type was <class 'dict'>, but {type(params)}")
        check_result = self.check_location(params)
        if check_result is not None:
            raise Exception(f"mt_mock_location: {check_result}")
        self.connection.send(NATIVE_COMMND_PREFIX + "mockLocation", params)

    # restore location
    # 实际case未使用
    def mt_restore_location(self, mini):
        self.connection.send(NATIVE_COMMND_PREFIX + "restoreLocation", {})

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
    def mt_open_url(self, mini, url=None):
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
        "mmp_config":
        {
            "keep_alive_time": 300
        },
        "msc_update":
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
        output_file = os.path.join(logs_output_path, log_name if log_name.endswith(".log") else log_name + ".log")

        # 增加进程启动的详细日志
        self.logger.info(f"启动logcat进程，命令: {cmd}")
        p = subprocess.Popen(cmd.split(), stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        self.logs_dict[log_name] = p.pid
        self.logger.info(f"logcat进程已启动，PID: {p.pid}")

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
                f.write(f"{datetime.now()} command: {cmd}\n")
                f.flush()

                # 增加进程健康检查
                start_time = time.time()
                line_count = 0
                last_activity_time = time.time()

                # threading.Thread(target=self.inspect_process, args=(p, f)).start()
                for line in iter(p.stdout.readline, b""):
                    current_time = time.time()
                    line_count += 1
                    last_activity_time = current_time

                    # 每处理100行日志或每10秒输出一次状态
                    if line_count % 100 == 0 or (current_time - start_time) % 10 < 1:
                        self.logger.debug(f"logcat进程{p.pid}运行正常，已处理{line_count}行日志")

                    decodeExpection = None
                    try:
                        lineStr = line.rstrip().decode("utf8")
                    except Exception as e:
                        decodeExpection = e

                    if decodeExpection is not None:
                        f.write("[mpium]decode log line failed.\n")
                        self.logger.warning(f"logcat日志解码失败: {str(decodeExpection)}")
                    else:
                        try:
                            if hasattr(filterOrAcceptor, "__call__"):
                                if filterOrAcceptor(lineStr):
                                    f.write(lineStr + "\n")
                            elif isinstance(filterOrAcceptor, str):
                                if filterOrAcceptor in lineStr:
                                    f.write(lineStr + "\n")
                            else:
                                f.write(lineStr + "\n")
                        except Exception as filter_error:
                            self.logger.warning(f"过滤器执行失败: {str(filter_error)}")
                            f.write(lineStr + "\n")  # 过滤器失败时仍然写入日志

                    # 定期刷新文件缓冲区
                    if line_count % 10 == 0:
                        f.flush()

                # 进程结束后的处理
                while True:
                    returnCode = p.poll()
                    if returnCode is not None:
                        break
                    time.sleep(1)

                end_time = time.time()
                duration = end_time - start_time

                # 记录详细的退出信息
                exit_msg = f"{datetime.now()}----------- native log process exit, returnCode = {returnCode}, duration = {duration:.2f}s, lines_processed = {line_count}\n"
                f.write(exit_msg)

                # 如果进程很快退出且没有处理任何日志，记录错误信息
                if duration < 2 and line_count == 0:
                    self.logger.error(f"logcat进程异常快速退出: PID={p.pid}, 返回码={returnCode}, 持续时间={duration:.2f}秒")

                    # 尝试获取stderr信息
                    try:
                        stderr_output = p.stderr.read().decode('utf-8', errors='ignore')
                        if stderr_output:
                            f.write(f"{datetime.now()}----------- stderr output: {stderr_output}\n")
                            self.logger.error(f"logcat进程stderr输出: {stderr_output}")
                    except Exception as e:
                        self.logger.warning(f"无法读取logcat进程stderr: {str(e)}")
                elif returnCode != 0:
                    self.logger.warning(f"logcat进程非正常退出: PID={p.pid}, 返回码={returnCode}, 持续时间={duration:.2f}秒, 处理日志行数={line_count}")
                else:
                    self.logger.info(f"logcat进程正常退出: PID={p.pid}, 持续时间={duration:.2f}秒, 处理日志行数={line_count}")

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

        # 启动带有自动重启功能的logcat监听
        threading.Thread(target=self._logcat_with_auto_restart, args=(mini, log_name, filter)).start()
        time.sleep(1)
        return logs_output_path

    def _logcat_with_auto_restart(self, mini, log_name, filter):
        """
        带有自动重启功能的logcat监听
        """
        max_restart_attempts = 5  # 最大重启次数
        restart_delay = 5  # 重启延迟（秒）
        restart_count = 0

        # 添加一个标志来控制是否应该继续重启
        restart_flag_key = f"{log_name}_restart_enabled"
        if not hasattr(self, '_logcat_restart_flags'):
            self._logcat_restart_flags = {}
        self._logcat_restart_flags[restart_flag_key] = True

        while restart_count <= max_restart_attempts and self._logcat_restart_flags.get(restart_flag_key, False):
            try:
                if restart_count > 0:
                    self.logger.info(f"第{restart_count}次重启logcat监听: {log_name}")
                    time.sleep(restart_delay)
                    # 清理之前的记录
                    if log_name in self.logs_dict:
                        del self.logs_dict[log_name]
                    if log_name in self.logs_file_dict:
                        del self.logs_file_dict[log_name]

                # 启动logcat
                self.logcat(mini, log_name, filter)

                # 如果logcat正常结束（没有异常），检查是否需要重启
                if self._logcat_restart_flags.get(restart_flag_key, False):
                    # 检查进程退出的原因
                    pid = self.logs_dict.get(log_name)
                    if pid:
                        # 如果进程很快退出，可能是异常情况，需要重启
                        self.logger.warning(f"logcat进程{pid}意外退出，准备重启: {log_name}")
                        restart_count += 1
                        restart_delay = min(restart_delay * 1.5, 30)  # 逐渐增加重启延迟，最大30秒
                    else:
                        # 正常退出
                        break
                else:
                    # 手动停止，不需要重启
                    break

            except Exception as e:
                self.logger.error(f"logcat监听过程中发生异常: {str(e)}, 日志名: {log_name}")
                restart_count += 1
                if restart_count <= max_restart_attempts:
                    self.logger.info(f"等待{restart_delay}秒后重启logcat监听: {log_name}")
                    time.sleep(restart_delay)
                    restart_delay = min(restart_delay * 1.5, 30)

        if restart_count > max_restart_attempts:
            self.logger.error(f"logcat监听重启次数超过限制({max_restart_attempts})，停止重启: {log_name}")

        # 清理重启标志
        if restart_flag_key in self._logcat_restart_flags:
            del self._logcat_restart_flags[restart_flag_key]

    def disable_logcat(self, mini=None, log_name=None):
        def stop(log_name):
            # 首先停止自动重启机制
            restart_flag_key = f"{log_name}_restart_enabled"
            if hasattr(self, '_logcat_restart_flags') and restart_flag_key in self._logcat_restart_flags:
                self._logcat_restart_flags[restart_flag_key] = False
                self.logger.info(f"已停止logcat自动重启机制: {log_name}")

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

    # ======== 日志订阅功能 ========

    def subscribe_log(self, mini, key_words, log_name=None, filter=None):
        """
        订阅日志
        :param mini: Mini 实例
        :param key_words: 关键字列表
        :param log_name: 日志文件名（可选）
        :param filter: 过滤器函数或字符串（可选）
        :return: 订阅结果
        """
        # 1. 检查是否已经订阅
        if self.log_subscription["active"]:
            raise Exception("日志订阅已激活，请先取消订阅")

        # 2. 参数验证
        if not isinstance(key_words, list) or len(key_words) == 0:
            raise Exception("key_words 必须是非空列表")

        # 3. 设置订阅配置
        self.log_subscription.update({"active": True, "key_words": key_words, "log_name": log_name, "filter": filter})

        # 4. 创建日志文件（如果指定了文件名）
        if log_name:
            self._create_log_file(mini, log_name)

        # 5. 设置消息监听器
        self._setup_log_message_listener()

        # 6. 向 Native 发送订阅请求
        try:
            result = self.connection.send(NATIVE_COMMND_PREFIX + "subscribeLog", {"key_words": key_words})
            self.logger.info(f"日志订阅成功，关键字: {key_words}")
            if log_name:
                self.logger.info(f"日志将写入文件: {log_name}")
            return result
        except Exception as e:
            # 如果订阅失败，清理状态
            self._cleanup_log_subscription()
            raise e

    def unsubscribe_log(self):
        """
        取消订阅日志
        :return: 取消结果
        """
        if not self.log_subscription["active"]:
            self.logger.warning("没有活跃的日志订阅")
            return

        try:
            # 1. 向 Native 发送取消订阅请求
            result = self.connection.send(NATIVE_COMMND_PREFIX + "unsubscribeLog", {})
            self.logger.info("日志订阅已取消")
            return result
        except Exception as e:
            self.logger.error(f"取消日志订阅失败: {str(e)}")
            raise e
        finally:
            # 2. 清理订阅资源
            self._cleanup_log_subscription()

    def _handle_log_message(self, message):
        """
        处理接收到的日志消息
        :param message: 日志消息内容
        """
        if not self.log_subscription["active"]:
            return

        log_content = message.get("log", "")
        if not log_content:
            return

        # 应用过滤器
        if self.log_subscription["filter"]:
            filter_func = self.log_subscription["filter"]
            if callable(filter_func):
                try:
                    if not filter_func(log_content):
                        return
                except Exception as e:
                    self.logger.warning(f"过滤器执行失败: {str(e)}")
                    return
            elif isinstance(filter_func, str):
                if filter_func not in log_content:
                    return

        # 写入日志文件
        if self.log_subscription["output_file"]:
            self._write_log_to_file(log_content)

    def _write_log_to_file(self, log_content):
        """
        将日志写入文件
        :param log_content: 日志内容
        """
        if not self.log_subscription["output_file"]:
            return

        try:
            # 使用文件锁确保线程安全
            if self.log_subscription["file_lock"]:
                with self.log_subscription["file_lock"]:
                    self._do_write_log(log_content)
            else:
                self._do_write_log(log_content)
        except Exception as e:
            self.logger.error(f"写入日志文件失败: {str(e)}")

    def _do_write_log(self, log_content):
        """
        实际的日志写入操作
        :param log_content: 日志内容
        """
        output_file = self.log_subscription["output_file"]
        if output_file and not output_file.closed:
            # 添加时间戳
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            formatted_log = f"[{timestamp}] {log_content}\n"
            output_file.write(formatted_log)
            output_file.flush()

    def _setup_log_message_listener(self):
        """
        设置日志消息监听器
        """
        if hasattr(self, "connection") and self.connection:
            self.connection.register("MSCNative.publishLog", self._handle_log_message)
            self.logger.debug("日志消息监听器已设置")
        else:
            raise Exception("Connection 对象不可用，无法设置日志消息监听器")

    def _create_log_file(self, mini, log_name):
        """
        创建日志文件
        :param mini: Mini 实例
        :param log_name: 日志文件名
        """
        # 创建日志目录
        logs_output_path = os.path.join(mini.test_config.get("case_output", ""), "logcat")
        if not os.path.exists(logs_output_path):
            os.makedirs(logs_output_path)

        # 创建日志文件
        if not log_name.endswith(".log"):
            log_name = log_name + ".log"

        output_file_path = os.path.join(logs_output_path, log_name)

        try:
            output_file = open(output_file_path, "a+", encoding="utf-8")

            # 创建文件锁
            file_lock = threading.Lock()

            # 保存文件句柄和锁
            self.log_subscription["output_file"] = output_file
            self.log_subscription["file_lock"] = file_lock

            # 写入开始标记
            start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            output_file.write(f"\n=== 日志订阅开始: {start_time} ===\n")
            output_file.write(f"关键字: {self.log_subscription['key_words']}\n")
            output_file.write("=" * 50 + "\n")
            output_file.flush()

            self.logger.info(f"日志文件已创建: {output_file_path}")

        except Exception as e:
            self.logger.error(f"创建日志文件失败: {str(e)}")
            raise e

    def _cleanup_log_subscription(self):
        """
        清理订阅资源
        """
        try:
            # 关闭文件句柄
            if self.log_subscription.get("output_file"):
                output_file = self.log_subscription["output_file"]
                if not output_file.closed:
                    # 写入结束标记
                    end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    output_file.write(f"\n=== 日志订阅结束: {end_time} ===\n\n")
                    output_file.flush()
                    output_file.close()

            # 清理消息监听器
            if hasattr(self, "connection") and self.connection:
                self.connection.remove("MSCNative.publishLog", self._handle_log_message)

            # 重置订阅状态
            self.log_subscription = {
                "active": False,
                "key_words": [],
                "log_name": None,
                "filter": None,
                "output_file": None,
                "file_lock": None,
            }

            self.logger.debug("日志订阅资源已清理")

        except Exception as e:
            self.logger.error(f"清理日志订阅资源失败: {str(e)}")
