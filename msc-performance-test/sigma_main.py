#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import json
import os
import sys

from jenkinsapi.jenkins import Jenkins

from constant import *
from util.helper import up
from util.hpx_builder import HpxBuilder
from util.http_client import HttpClient
from util.test_logger import logger


def callback(callback_id, report_url):
    data = {
        "id": int(callback_id),
        "resultStatus": 8,
        "issueUrl": {"crashCount": 0, "crashDetails": "[]"},
        "reportUrl": report_url,
        "ext_info": {
            "taskDesc": "启动速度性能测试",
            "result": {
                "csv": [],
                "images": []
            },
            "time": {
                "startTime": "2021-06-29 17:10:00",
                "stopTime": "2021-06-29 17:22:00",
                "runTime": 1
            }
        }
    }
    url = 'https://zerox.sankuai.com/zerox/api/resultCallBack'
    resp = HttpClient.post(url=url, headers={'Content-type': 'application/json'}, data=data)
    logger.debug(json.dumps(resp))


def start_job_with_balance(_os, packages, callback_id, balance):
    jenkins = Jenkins('http://172.18.73.157:8080/', username='ptqa_local_test',
                      password='ed9950f6b3c944bfd620460092e2c8f4')
    try:
        if _os.lower() == DEVICE_TYPE_ANDROID.lower():
            job_name = f'performance-test/Android_Startup_Test_Mi5X{balance}'
        elif _os.lower() == DEVICE_TYPE_IOS.lower():
            job_name = f'performance-test/iOS_Startup_Test{balance}'
        else:
            raise SystemError

        params = {'base_package_url': packages[0],
                  'test_package_url': packages[1],
                  'callback_id': callback_id, 'count': '50'}

        jenkins.build_job(jobname=job_name, params=params)
        logger.info(f'start job: {job_name}, params:{json.dumps(params)}')
    except Exception as e:
        logger.error(f'start test job failed. {e}')
        raise SystemError


def job_balance_path():
    job_balance = os.path.join(up(up(os.getcwd())), 'job_balance')
    if not os.path.exists(job_balance):
        try:
            os.makedirs(job_balance)
        except FileExistsError as e:
            logger.error(e)
            raise SystemError
    return job_balance


def read_balance_file(balance_file):
    text = ''
    if os.path.exists(balance_file):
        with open(balance_file, 'r') as f:
            text = f.read().strip()
    return text


def get_balance(balance_file):
    text = read_balance_file(balance_file)
    if not text:
        balance = 2
    else:
        balance = int(text) % 3 + 2
    with open(balance_file, 'w') as f:
        f.write(str(balance))
    return balance


def start_test_job(_os, packages, callback_id):
    balance_path = job_balance_path()
    logger.info(f'balance path: {balance_path}')
    if _os.lower() == DEVICE_TYPE_ANDROID.lower():
        balance_file = os.path.join(balance_path, 'Android_balance.txt')
        balance = get_balance(balance_file)
        logger.info(f'Android job balance :{balance}')
    elif _os.lower() == DEVICE_TYPE_IOS.lower():
        balance_file = os.path.join(balance_path, 'iOS_balance.txt')
        balance = get_balance(balance_file)
        logger.info(f'iOS job balance :{balance}')
    else:
        raise SystemError
    start_job_with_balance(_os, packages, callback_id, f'_{balance}')


def main():
    if len(sys.argv) < 5:
        raise SystemError
    _, _os, branch, module_list, callback_id, build_url = sys.argv

    try:
        packages = HpxBuilder(_os, branch, module_list).build()
        logger.info(f'{_os} {branch} {module_list} build successfully.')
        start_test_job(_os, packages, callback_id)
    except Exception as e:
        logger.error(f'build package failed. {e}')
        callback(callback_id, build_url)
        raise SystemError


if __name__ == '__main__':
    main()
