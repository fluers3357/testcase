#!/usr/local/bin/python3
# -*- coding: utf-8 -*-

import time
import json
import logging
import threading
from uuid import uuid4

import websocket

from mpium.framework.exception import *
from .minium_log import MonitorMetaClass

CLOSE_TIMEOUT = 5
MAX_WAIT_TIMEOUT = 30
g_thread = None
logger = logging.getLogger("minium")


class DevToolMessage(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise MiniNotAttributeError(name)


class Command(object):
    max_timeout = 30
    """
    通信命令
    :method: 命令方法
    :params: 命令参数
    :timeout: 命令返回时间，仅对同步指令有效
    :desc: 命令超时时提醒信息
    """

    def __init__(self, method: str, params: dict = None, max_timeout: int = None, desc: str = None) -> None:
        self.id = None
        self.method = method
        self.params = params or {}
        self.max_timeout = max_timeout or self.max_timeout
        self.desc = desc or f"call {method}"

    @classmethod
    def set_timeout(cls, timeout):
        cls.max_timeout = timeout


def json2obj(data):
    try:
        return json.loads(data, object_hook=DevToolMessage)
    except (TypeError, json.JSONDecodeError):
        return None


class Connection(object, metaclass=MonitorMetaClass):
    def __init__(self, uri, timeout=MAX_WAIT_TIMEOUT, app=None, auto_reconnect=False, app_id=None):
        super().__init__()
        self.logger = logger
        self.observers = {}
        self.app = app
        self.uri = uri
        self.timeout = timeout
        Command.set_timeout(self.timeout)
        self._is_connected = False
        self._msg_lock = threading.Condition()
        self._ws_event_queue = dict()
        self._req_id_counter = int(time.time() * 1000) % 10000000000
        self._sync_wait_map = {}
        self._async_msg_map = {}
        self._method_wait_map = {}
        self.system_close = False
        self.auto_reconnect = auto_reconnect
        self.app_id = app_id
        self._create_client()
        self._connect()

    def _create_client(self):
        self._client = websocket.WebSocketApp(
            self.uri,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )

    def register(self, method: str, callback):
        if method not in self.observers:
            self.observers[method] = []
        self.observers[method].append(callback)

    def remove(self, method: str, callback=None):
        if method in self.observers.keys():
            if callback is None:  # remove all callback
                del self.observers[method]
            elif callback in self.observers[method]:
                self.observers[method].remove(callback)
        else:
            self.logger.warning("remove key which is not in observers")

    def remove_all_observers(self):
        try:
            obs_list = [x for x in self.observers.keys()]
            for obs in obs_list:
                del self.observers[obs]
        except Exception as e:
            raise KeyError(e)

    def notify(self, method: str, message):
        if method == "App.bindingCalled" and message["name"] in self.observers:
            for callback in self.observers[message["name"]]:
                if callable(callback):
                    callback(message)
                else:
                    raise MiniNoncallableError(f"{str(callback)}(message={message})")
        elif method in self.observers:
            for callback in self.observers[method]:
                if callable(callback):
                    callback(message)
                else:
                    raise MiniNoncallableError(f"{str(callback)}(message={message})")
        else:
            return

    def _connect(self, timeout=30):
        self._thread = threading.Thread(target=self._ws_run_forever, args=())
        self._thread.daemon = True
        self._thread.start()

        s = time.time()
        while time.time() - s < timeout:
            if self._is_connected:
                logger.info("Connect successfully")
                break
        else:
            raise MiniTimeoutError("connect to server timeout: %s, thread:%s" % (self.uri, self._thread.is_alive()))

    def _ws_run_forever(self):
        try:
            self._client.run_forever()
        except Exception as e:
            self.logger.exception(e)
            self._is_connected = False
            return
        self.logger.info("websocket run forever shutdown")

    def _send(self, message):
        return self._client.send(message)

    def ping(self, times, timeout=None):
        if self.app not in ["mmp", "msc", "knb", "mrn"]:
            return False
        method = "System.ping"
        max_timeout = timeout if timeout is not None else self.timeout
        uid = str(uuid4())

        message_dict = {"id": uid, "method": method, "params": {}}
        # TODO: 整体梳理一下 sourceFrom 字段
        if self.app == "knb":
            message_dict["sourceFrom"] = "BASE"

        message = json.dumps(message_dict, separators=(",", ":"))
        if len(message) > 512:
            self.logger.debug("SEND > %s..." % message[:509])
        else:
            self.logger.debug("SEND > %s" % message)
        retry_times = times
        while retry_times > 0:
            try:
                self._sync_wait_map[uid] = None
                self._sync_wait_msg_id = uid
                self._send(message)
                cmd = Command(method, {}, max_timeout)
                cmd.id = uid
                self._receive_response(cmd)
                return True
            except MiniTimeoutError as e:
                self.logger.debug("SEND > retry %s" % uid)
                retry_times -= 1
        return False

    def _wait(self, cmd: Command):
        stime = time.time()
        self._msg_lock.acquire()
        self._msg_lock.wait(cmd.max_timeout)  # 如果是因为其他命令的返回触发了notify，需要重新等待
        self._msg_lock.release()
        etime = time.time()
        if etime - stime >= cmd.max_timeout:
            cmd.max_timeout = 0
        else:
            cmd.max_timeout = cmd.max_timeout - (etime - stime)  # 剩余要等待的时间

    def _notify(self):
        self._msg_lock.acquire()
        self._msg_lock.notify_all()  # 全部唤醒，让其自己决定是否需要重新wait
        self._msg_lock.release()

    def send(self, method: str or Command, params=None, source_from=None, max_timeout=None, max_retry_times=3):
        # 同步发送消息，函数会阻塞
        if isinstance(method, Command):
            cmd = method
        else:
            cmd = Command(method, params, max_timeout)
        cmd.id = str(uuid4())
        message_dict = {"id": cmd.id, "method": cmd.method, "params": cmd.params}
        if self.app_id is not None:
            message_dict["appId"] = self.app_id
        if source_from is not None:
            message_dict["sourceFrom"] = source_from
        # MRN 除了 可测性 SDK 提供的基础能力(System.close, System.ping, BASE.screenInfo)之外, 均需要带上 sourceFrom
        if self.app == "mrn":
            message_dict["sourceFrom"] = "MRN"
        message = json.dumps(message_dict)
        if len(message) > 512:
            self.logger.debug("SEND > %s..." % message[:509])
        else:
            self.logger.debug("SEND > %s" % message)
        retry_times = max_retry_times
        err = None
        while retry_times > -1:
            try:
                self._sync_wait_msg_id = cmd.id
                self._sync_wait_map[cmd.id] = None  # 该ID未有返回message
                self._send(message)
                res = self._receive_response(cmd)
                return res
            except MiniTimeoutError as e:
                err = e
                if not self.ping(3, timeout=5):
                    raise err
                self.logger.debug(f"SEND > retry {cmd.id}")
                retry_times -= 1
                cmd.max_timeout = max_timeout or self.timeout  # 重置timeout
        raise err

    # TODO: 整体梳理一下 sourceFrom 字段
    def sendKNBMessage(self, method: str or Command, params=None, max_timeout=None, max_retry_times=3):
        return self.send(method, params, "knb", max_timeout, max_retry_times)

    def send_async(self, method, params=None) -> str:
        if not params:
            params = {}
        uid = uuid4()

        message = json.dumps({"id": str(uid), "method": method, "params": params})

        self._send(message)
        if len(message) > 512:
            self.logger.debug("ASYNC_SEND > %s..." % message[:509])
        else:
            self.logger.debug("ASYNC_SEND > %s" % message)
        return str(uid)

    def _receive_response(self, cmd: Command):
        # 等待接收到message的通知
        while cmd.max_timeout > 0:
            self._wait(cmd)
            if cmd.id in self._sync_wait_map and self._sync_wait_map[cmd.id] is not None:  # 获取到了数据
                response = self._sync_wait_map[cmd.id]
                if "error" in response and "message" in response["error"]:
                    err_msg = response["error"]["message"]
                    if err_msg:
                        self.logger.error(f"[{cmd.id}]: {err_msg}")
                        raise MiniAppError(err_msg)
                return response
            elif cmd.max_timeout > 0:  # 线程是被其他消息唤醒，重新等待
                self.logger.debug("rewait for %s" % cmd.id)
            else:
                if cmd.id in self._sync_wait_map:
                    del self._sync_wait_map[cmd.id]
                raise MiniTimeoutError("[%s] receive from remote timeout, id: %s" % (cmd.desc, cmd.id))

    def _on_close(self, *args):
        if self.system_close:
            self._is_connected = False
        elif self.auto_reconnect:
            # TODO 验证
            print("reconnect ws")
            self._create_client()
            self._connect()

    def _on_open(self, *args):
        self._is_connected = True

    def _on_message(self, message, *args):
        # 有些ws的库会传ws实例！至今不懂为什么有些会有些不会，先兼容一下
        if args:
            # 会传 ws 实例的情况
            message = args[0]
        ret_json = json2obj(message)
        is_be_ping = "method" in ret_json and ret_json["method"] == "System.ping" and "params" in ret_json
        if is_be_ping:
            pass
        if len(message) > 512:
            self.logger.debug("RECV < %s..." % message[:509])
        else:
            self.logger.debug("RECV < %s" % message)
        if isinstance(ret_json, dict):
            if "id" in ret_json:  # response
                req_id = ret_json["id"]
                if req_id in self._sync_wait_map:
                    self._sync_wait_map[req_id] = ret_json
                    self._notify()
                else:
                    if "method" in ret_json and ret_json["method"] == "System.close":
                        self.system_close = True
                    self.logger.warning("received async msg: %s", req_id)
                    self._async_msg_map[req_id] = ret_json
            else:
                if "method" in ret_json and ret_json["method"] in self._method_wait_map:
                    self._method_wait_map[ret_json["method"]] = ret_json
                    self._notify()
                if "method" in ret_json and "params" in ret_json:
                    # self._push_event(ret_json["method"], ret_json["params"])
                    self.notify(ret_json["method"], ret_json["params"])

    def _push_event(self, method, params):
        if method in self._ws_event_queue:
            self._ws_event_queue[method].append(params)
        else:
            self._ws_event_queue[method] = [params]

    def _on_error(self, error, *args):
        if args:
            # 会传 ws 实例的情况
            error = args[0]
        if "Connection is already closed" in str(error):
            self.logger.warning(error)
            return
        self.logger.error(error)
        self._is_connected = False

    def destroy(self):
        logger.error("断开连接")
        self._client.close()
        self._thread.join(CLOSE_TIMEOUT)

    def wait_for(self, method: str or Command, max_timeout=None):
        if isinstance(method, Command):
            cmd = method
        else:
            cmd = Command(method, max_timeout=max_timeout)
        if cmd.method in self._method_wait_map and self._method_wait_map.get(cmd.method, None):
            # 已经有监听到并没被删除（一般只有别的线程同样在等这个方法，但又还没响应才会命中，兜底逻辑）
            return True
        self._method_wait_map[cmd.method] = None
        while cmd.max_timeout > 0:
            self._wait(cmd)
            if cmd.method in self._method_wait_map and self._method_wait_map.get(cmd.method, None):
                del self._method_wait_map[cmd.method]
                return True
        self.logger.error("Can't wait until %s" % cmd.method)
        return False

    def get_async_msg_return(self, msg_id=None):
        if not msg_id:
            self.logger.warning("Can't get msg without msg_id, you can get msg_id when calling send_async()")
        if msg_id in self._async_msg_map:
            return self._async_msg_map.pop(msg_id)
        return None
