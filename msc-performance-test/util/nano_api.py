#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: XuLiya <xuliya02@meituan.com>
"""
from util.http_client import HttpClient
import os
import json
from util.test_logger import logger

class NanoAPI:
    # 状态常量定义
    STATUS_WAITING = 1001  # 等待中
    STATUS_PACKAGING = 1002  # 打包中
    STATUS_SUCCESS = 1003  # 打包成功
    STATUS_FAILED = 1004  # 打包失败

    def __init__(self, env="prod", job_id="", device_id="", build_url=""):
        self.job_id = job_id
        self.device_id = device_id
        self.build_url = build_url
        self.headers = {'Content-Type': 'application/json'}
        if env == "prod":
            self.host = 'https://nano.sankuai.com'
        else:
            self.host = 'http://nano.fe.test.sankuai.com'
        logger.info(f"debug env {env} {self.host}")
        self.task_start_api = '/api/msc_task_info/update'
        # 更新为新的打包任务接口
        self.package_task_update_api = '/api/msc/fore/do_pack_update'
        self.package_task_end_api = '/api/msc/fore/do_pack_end_process' 
        self.task_end_api = '/api/msc_task_info/end_process'
        self.upload_perf_data_api = '/api/msc_startup_data_info/upload'
        self.upload_phase_data_api = '/api/msc_task_data_info/upload'
        self.update_perf_data_api = '/api/msc_startup_data_info/updateIsCount'
        self.create_task_api = '/api/msc/fore/build'
        self.trigger_daily_performance_test_api = '/api/msc_scheduled_tasks/executor/trigger-daily-performance-test'
        self.script_startup_data_api = '/api/msc_scheduled_tasks/executor/script-startup-data'
        # 兼容老接口，保留原有属性
        self.data = {
            "jobId": job_id,
            "jenkinsBuildUrl": build_url,
            "deviceId": device_id
        }
        logger.info(f"init self.data:{self.data}")

    def package_task_start(self, data={}):
        """
        打包任务开始 - 兼容老接口调用
        """
        logger.info("package_task_start 被调用，转换为新接口格式")
        # 转换为新接口格式
        update_data = {
            "id": int(self.job_id),
            "status": self.STATUS_WAITING,
            "reason": "任务开始"
        }
        if self.build_url:
            update_data["jenkinsUrl"] = self.build_url
        
        res = self._post(self.package_task_update_api, update_data)
        logger.info(f"package_task_start 请求返回 {res}")

    def package_task_update(self, status, hpx_task_url=None, reason="", test_package_url=None):
        """
        打包任务状态更新
        
        Args:
            status: 状态码 (1001:等待中, 1002:打包中, 1003:打包成功, 1004:打包失败)
            hpx_task_url: HPX任务地址
            reason: 状态说明
            test_package_url: 测试包地址（成功时需要）
        """
        update_data = {
            "id": int(self.job_id),
            "status": status,
            "reason": reason
        }
        
        if hpx_task_url:
            update_data["hpxTaskUrl"] = hpx_task_url
        
        if self.build_url:
            update_data["jenkinsUrl"] = self.build_url
            
        if test_package_url:
            update_data["testPackageUrl"] = test_package_url
            
        logger.info(f"package_task_update 请求数据 {update_data}")
        res = self._post(self.package_task_update_api, update_data)
        logger.info(f"package_task_update 请求返回 {res}")
        return res

    def package_task_end(self, data={}):
        """
        打包任务结束 - 兼容老接口调用
        """
        logger.info("package_task_end 被调用，根据状态确定成功或失败")
        # 根据传入的data判断成功还是失败
        success = data.get("status", 0) == 1 or data.get("result", 0) == 1
        status = self.STATUS_SUCCESS if success else self.STATUS_FAILED
        reason = data.get("reason", "执行完成" if success else "执行失败")
        
        update_data = {
            "id": int(self.job_id),
            "status": status,
            "reason": reason
        }
        
        if self.build_url:
            update_data["jenkinsUrl"] = self.build_url
            
        # 如果有测试包地址，添加到请求中
        if "testPackageUrl" in data and data["testPackageUrl"]:
            update_data["testPackageUrl"] = data["testPackageUrl"]
        logger.info(f"package_task_end 请求数据 {update_data}")
        logger.info(f"package_task_end 请求url{self.package_task_end_api}")
        res = self._post(self.package_task_end_api, update_data)
        logger.info(f"package_task_end 请求返回 {res}")

    def task_start(self, data={}):
        res = self._post_with_common_param(self.task_start_api, data)
        logger.info(f"task_start 请求返回 {res}")

    def task_end(self, data={}):
        logger.info(f"task_end 请求上传 {data}")
        res = self._post_with_common_param(self.task_end_api, data)
        logger.info(f"task_end 请求返回 {res}")

    def upload_perf_data(self, data=[]):
        logger.info(f"upload_perf_data 上传数据 {data}")
        res = self._post(self.upload_perf_data_api, data)
        logger.info(f"upload_perf_data 请求返回 {res}")

    def update_perf_data(self, data=[]):
        logger.info(f"update_perf_data 上传数据 {data}")
        res = self._post(self.update_perf_data_api, data)
        logger.info(f"update_perf_data 请求返回 {res}")

    def upload_phase_data(self, data=[]):
        logger.info(f"upload_phase_data 上传数据 {data}")
        res = self._post(self.upload_phase_data_api, data)
        logger.info(f"upload_phase_data 请求返回 {res}")

    def create_task(self, data={}):
        logger.info(f"create_task 请求数据 {data}")
        res = self._post(self.create_task_api, data)
        logger.info(f"create_task 请求返回 {res}")

    def trigger_daily_performance_test(self, data={}):
        logger.info(f"trigger_daily_performance_test 请求数据 {data}")
        res = self._post(self.trigger_daily_performance_test_api, data)
        logger.info(f"trigger_daily_performance_test 请求返回 {res}")
        return res

    def report_script_startup_data(self, data={}):
        logger.info(f"report_script_startup_data 请求数据 {data}")
        res = self._post(self.script_startup_data_api, data)
        logger.info(f"report_script_startup_data 请求返回 {res}")
        return res

    def _post_with_common_param(self, api, data):
        url = self.host + api
        logger.info(f"api:{api} self.data:{self.data}")
        data = {**data, **self.data}
        return HttpClient.post(url, self.headers, data)

    def _post(self, api, data):
        url = self.host + api
        return HttpClient.post(url, self.headers, data)
