#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os
import time
from multiprocessing import Process

from constant import DID
from util.adb_helper import get_android_build_version
from util.helper import result_path
from util.test_logger import logger


class Perfetto:

    def __init__(self, pkg_info, did, duration):
        self.info = pkg_info
        self.did = did
        self.duration = duration
        self.process_log = None
        self.out = None
        self.zip = None
        self.build_version = None
        self.min_version = 9

    def _start_trace(self):
        logger.info(f'start tracing...{time.strftime("%H:%M:%S")}')
        if self.build_version < self.min_version:
            trace = os.path.join(os.environ['ANDROID_HOME'], 'platform-tools/systrace/systrace.py')
            os.system(f'python {trace} -e {self.did} -a com.sankuai.meituan -t {self.duration} -o {self.out} '
                      f'gfx view wm am pagecache memory freq sched aidl webview binder_lock binder_driver dalvik')
        else:
            trace = os.path.abspath('record_android_trace')
            config = os.path.abspath('config.pbtx')
            os.system(f'{trace} -n -s {self.did} -c {config} -o {self.out}')

    def run(self, round):
        if not self.build_version:
            version = get_android_build_version(self.did)
            self.build_version = int(version.split('.')[0])
        logger.info(f'run...{time.strftime("%H:%M:%S")}')
        if self.build_version < self.min_version:
            name = f'{self.info["name"]}_{DID[self.did]}_{self.did}_test_round_{round}.html'
        else:
            name = f'{self.info["name"]}_{DID[self.did]}_{self.did}_test_round_{round}.perfetto-trace'
        self.out = os.path.join(result_path(), name)
        self.zip = os.path.join(result_path(), name + '.zip')
        self.process_log = Process(target=self._start_trace, args=())
        self.process_log.start()

    def join(self):
        if self.process_log:
            self.process_log.join()
            logger.info('stop tracing...')
        if os.path.exists(self.out):
            result = os.path.join(result_path(), f'analyze_trace_result_{self.info["name"]}.txt')
            os.chdir('met_per_analyzer')
            os.system(f'echo {self.out} >> {result}')
            os.system(
                f'./trace_processor --pre-metrics meituan_startup.sql --run-metrics base_info.sql,jarvis_info.sql,ipc_info.sql {self.out} 1>> {result}')
            os.chdir('..')
            os.system(f'zip -j {self.zip} {self.out}')
            os.system(f'rm -f {self.out}')
