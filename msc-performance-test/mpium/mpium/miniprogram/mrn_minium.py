#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mrn_minium.py
"""

from typing import Optional

from ..framework.miniconfig import MiniConfig
from ..lib import url_util
from ..native import get_native_driver
from ..native.mrn_native.basenative import BaseNative
from .base_driver.app import App
from .base_driver.minium_object import MiniumObject


class MRNMinium(MiniumObject):
    """
    自动化入口
    """

    def __init__(self, conf: Optional[MiniConfig] = None, native: Optional[BaseNative] = None):
        """
        初始化
        :param conf: 配置
        :param native: native 实例
        """
        super().__init__()

        if not conf:
            conf = MiniConfig()
        elif isinstance(conf, dict):
            conf = MiniConfig(conf)
        self.conf = conf

        if not native and conf.device_desire and conf.platform:
            self.native = get_native_driver(conf.platform, conf)
        else:
            self.native = native

        self.app = None
        self.connection = None
        self.platform = conf.platform

        self.project_path = conf.get("project_path", None)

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
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")

    def enable_remote_debug(self):
        """
        获取qr code
        """

        if self.project_path:
            # 准备 automator_server
            automator_server = self.native.automator_server
            # 准备 target_path, 为了在target_path 上增加 automator_sever
            target_path = url_util.get_query_arg(self.project_path, "targetPath") or self.conf.get("target_path", None)

            # 准备 qr_code
            # TODO: 确认下 mrn_automatorServer 是不是不需要
            qr_code = url_util.update_query_args(
                self.project_path,
                [
                    "mrn_automatorServer",
                    automator_server,
                ],
            )
            self.qr_code = qr_code
            # self.logger.info(self.qr_code)
            self.connection = self.native.connection
        else:
            self.logger.warning("Can not find project_path in config")

    def afterAppConnected(self):
        self.app = App(
            self.connection,
            self.conf.get("auto_relaunch"),
            native=self.native,
            platform=self.platform,
            app=self.conf.get("app"),
        )

    def reload(self):
        self.connection.send("MRNNative.openUrl", {"url": self.qr_code})

    def get_system_info(self):
        """
        获取系统信息
        :return:
        """
        return self.app.call_wx_method("getSystemInfoSync").get("result", {"result": {}}).get("result", None)

    def release(self):
        """
        释放所有资源, 不允许在case中调用
        :return: None
        """
        self.native = None
        self.connection = None
        self.logger.info("end minium release")
