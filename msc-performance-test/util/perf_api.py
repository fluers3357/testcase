from util.http_client import HttpClient
import os
import json
from util.singleton import *
from util.test_logger import logger

@singleton
class PerfAPI:

    def __init__(self):
        pass

    def init_perf(self, tags):
        self.os = ""
        self.deviceType = ""
        self.caseName = ""
        self.env = ""
        self.logs = []
        if 'os' in tags.keys():
            self.os = tags['os']
        if 'device' in tags.keys():
            self.deviceType = tags['device']
        if 'case_name' in tags.keys():
            self.caseName = tags['case_name']
        if 'env' in tags.keys():
            self.env = tags['env']
        else:
            self.env = 'test'
        self.headers = {'Content-Type': 'text/plain'}
        self.host = 'https://prism-report-custom.dreport.meituan.net'
        self.category = 'prism-report-custom'

    def addLog(self, type, value, tags={}):
        log = {
            "type" : type,
            "value": value,
            "tags": tags
        }
        self.logs.append(log)

    def report(self):
        res = self._post()
        logger.info(f"perf 统一上报请求返回 {res}")

    def _post(self):
        url = self.host
        self.data = {
            "category": self.category,
            "env": {
                "os": self.os,
                "device" : self.deviceType,
                "case_name" : self.caseName,
                "env" : self.env
            },
            "logs": self.logs
        }
        logger.info(f"上报数据 {self.data}")
        return HttpClient.post(url, self.headers, self.data)

if __name__ == '__main__':
    pass