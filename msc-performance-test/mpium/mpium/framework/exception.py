#!/usr/local/bin/python3
# -*- coding: utf-8 -*-

import time

import mpium.miniprogram.base_driver.minium_log as minum_log


class MiniError(Exception):
    def __init__(self, msg):  # real signature unknown
        ep_data = {}
        ep_data["TimeStamp"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        ep_data["Type"] = str(self.__class__.__name__)
        ep_data["Args"] = msg
        ep_data["Trace"] = ""
        minum_log.report_exception(ep_data)
        Exception.__init__(self, msg)


class MiniConnectError(MiniError):
    ...


class MiniTimeoutError(MiniConnectError):
    ...


class MiniRefuseError(MiniConnectError):
    ...


class MiniNotAttributeError(AttributeError):
    ...


class MiniLaunchError(MiniError):
    ...


class MiniShutdownError(MiniError):
    ...


class MiniConfigError(MiniError):
    ...


class MiniAppError(MiniError):
    ...


class MiniObserverError(MiniError):
    ...


class MiniNoncallableError(MiniObserverError):
    ...


class MiniParamsError(Exception):
    ...


class MiniElementNotFoundError(Exception):
    ...


class LoadCaseError(ModuleNotFoundError):
    def __init__(self, *args: object, name: str = ..., path: str = ...) -> None:
        if len(args) > 0 and isinstance(args[0], ModuleNotFoundError):
            err = args[0]
            super().__init__(err.msg, *args[1:], name=err.name, path=err.path)
            self.with_traceback(err.__traceback__)
        else:
            super().__init__(*args, name=name, path=path)


class CrashInfo:
    def __init__(self, crash_id, crash_log):
        self.timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        self.crash_id = crash_id
        self.crash_log = crash_log

    def toJSON(self):
        return {
            'timestamp': self.timestamp,
            'crash_id': self.crash_id,
            'crash_log': self.crash_log
        }

    @classmethod
    def isEmptyCrashJson(cls, crash: dict):
        return crash['crash_id'] is None and (crash['crash_log'] is None or len(crash['crash_log']) == 0)


class AppCrashError(Exception):
    def __init__(self, msg, crash_info: CrashInfo):
        self.crash_info = crash_info
        Exception.__init__(self, msg)
