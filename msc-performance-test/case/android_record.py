#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/7/29 3:10 下午
# @Author  : siyue
# @Site    : 
# @File    : android_record.py
# @Software: PyCharm
import os
import re
import signal
import subprocess
import time
from util.test_logger import logger

def execute_command(command):
    ex = subprocess.Popen(command, stdout=subprocess.PIPE, shell=True)
    out, err = ex.communicate()
    status = ex.wait()
    logger.info(out.decode())
    return out.decode()


def start_scheme(device_id, scheme_url):
    adb_shell = 'adb -s %s shell "am start -p com.sankuai.meituan -d  \'%s\'"' % (device_id, scheme_url)
    execute_command(adb_shell)


class androidRecord(object):
    def __init__(self, device_id):
        record_path = os.path.join(os.path.abspath(os.path.dirname(os.path.dirname(__file__))), 'recordPath')
        self.record_process = None
        self.device_id = device_id
        if os.path.exists(record_path):
            logger.info("recordPath ok")
        else:
            os.makedirs(record_path)
        self.video_path = record_path

    def _start_record_process(self, record_cmd):
        obj = subprocess.Popen(record_cmd, shell=True,
                               stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.record_process = obj
        time.sleep(1)

    def stop_record(self):
        self.record_process.send_signal(signal.SIGINT)

    def start_record(self, package):
        arr = re.findall(r"\d*", package['name'])
        l2 = sorted(set(arr), key=arr.index)
        video_name = "android" + "_".join(l2) + "_" + str(int(time.time() * 1000)) + ".mp4"
        record_cmd = "scrcpy -s " + self.device_id + " -Nr " + self.video_path + "/" + video_name + " --max-fps 60"
        logger.info(record_cmd)
        self._start_record_process(record_cmd)
