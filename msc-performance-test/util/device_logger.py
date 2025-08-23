#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import os
import subprocess

from constant import *
from util.adb_helper import find_adb
from util.helper import log_file_path, full_log_file_path
from util.test_logger import logger


class DeviceLogger:

    def __init__(self, pkg_info, did):
        self.log_tag = 'mtqaaaa|skip adview|ios_launcher|AuroraLogger|test_tag'
        self.log_file = '/storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/met/assets/startup.json'
        self.info = pkg_info
        self.did = did
        self.process_log = None
        self.process_grep = None
        self.process_tail = None

    def pull_log_file(self):
        adb = find_adb()
        try:
            subprocess.check_call([adb, '-s', self.did, 'pull', self.log_file])
            os.system(f'cat startup.json >> {full_log_file_path(self.info, self.did)}')
            os.system(f'echo >> {full_log_file_path(self.info, self.did)}')
        except Exception as e:
            logger.error(e, exc_info=True)

    def run(self):
        logger.debug('device logger run')
        log_file = log_file_path(self.info, self.did)
        if DEVICE_TYPE_ANDROID == self.info['type']:
            adb = find_adb()
            subprocess.check_call([adb, '-s', self.did, 'logcat', '-c'])
            self.process_log = subprocess.Popen([adb, '-s', self.did, 'logcat'], stdout=subprocess.PIPE)
            self.process_grep = subprocess.Popen(['grep', '--line-buffered', '-E', self.log_tag],
                                                 stdin=self.process_log.stdout, stdout=open(log_file, 'a'))
        elif DEVICE_TYPE_IOS == self.info['type']:
            self.process_log = subprocess.Popen(['idevicesyslog', '-u', self.did], stdout=open('tmp.log', 'w'))
            self.process_tail = subprocess.Popen(['tail', '-f', 'tmp.log'], stdout=subprocess.PIPE)
            self.process_grep = subprocess.Popen(['grep', '--line-buffered', '-E', self.log_tag],
                                                 stdin=self.process_tail.stdout, stdout=open(log_file, 'a'))
        else:
            raise SystemError
        return os.path.abspath(log_file)

    def stop(self):
        if self.process_log:
            self.process_log.terminate()
            logger.info(f'log process pid: {self.process_log.pid}')
            os.system(f'kill -9 {self.process_log.pid}')
            logger.debug('process log terminated')
        if self.process_grep:
            self.process_grep.terminate()
            logger.debug('process grep terminated')
        if self.process_tail:
            self.process_tail.terminate()
            logger.debug('process tail terminated')
