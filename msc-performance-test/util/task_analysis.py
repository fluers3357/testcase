#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: XuLiya <xuliya02@meituan.com>
"""
import csv
import json
import os
import re

import matplotlib.pyplot as plt
import numpy as np

from constant import *
from util.helper import result_path
from util.test_logger import logger


class TaskAnalysis:

    def __init__(self, info, did, log):
        self.info = info
        self.did = did
        self.log = log

    def run(self):
        self.task_analysis()

    def task_analysis(self):
        logger.info('task analysis running')
        if not os.path.exists(self.log):
            raise FileNotFoundError(f'{self.log} file not found.')

        if self.info['type'] == DEVICE_TYPE_ANDROID:
            self.android_task('Main')
            self.android_task('Non-main')
        elif self.info['type'] == DEVICE_TYPE_IOS:
            self.ios_task('Main')
            self.ios_task('Non-main')
        else:
            raise SystemError
        logger.info('task analysis end')

    def android_task(self, thread_type):
        tasks = []
        task = []

        if thread_type == 'Main':
            find_str = 'threadName = main'
        else:
            find_str = 'threadName = Aurora'

        with open(self.log, 'r') as f:
            for line in f:
                if '[Finish]' in line and find_str in line:
                    try:
                        data = line.strip().split('[Finish]')[-1].split(',')
                        if len(data) < 4:
                            logger.error(f'data: {str(data)}, length less than 4.')
                            continue
                        name = data[0].split('=')[-1].strip()
                        cost_time = int(data[1].split('=')[-1])
                        offset = int(data[2].split('=')[-1])
                        thread_name = data[3].split('=')[-1].strip()
                        t = {'name': name, 'costTime': cost_time, 'offset': offset, 'threadName': thread_name}
                        task.append(t)
                    except Exception as e:
                        logger.error(data)
                        logger.error(e)
                if 'Test Beginning' in line:
                    task = []
                if 'AuroraLogger>>>T2:Complete' in line:
                    task.sort(key=lambda i: i['offset'])
                    tasks.append(task)
                    task = []
        if not tasks:
            logger.error('tasks is empty.')

        base_name = os.path.splitext(os.path.basename(self.log))[0]
        if not base_name:
            logger.error('log name is empty')
        self.task_csv(tasks, base_name, thread_type)

        self.task_png(tasks, base_name, thread_type, 'offset')
        self.task_png(tasks, base_name, thread_type, 'costTime')

    def ios_task(self, thread_type):
        tasks = []
        task = []

        if thread_type == 'Main':
            find_str = 'iOS_Queue_main'
        else:
            find_str = 'iOS_Queue_child'

        with open(self.log, 'r') as f:
            for line in f:
                if 'ios_launcher' in line and find_str in line:
                    # remove chinese in ios log: "city":"\\M-e\\M^L\\M^W\\M-d\\M-:\\M-,"
                    line = re.sub(r'"city":".+?",', '', line)
                    try:
                        json_data = json.loads(line.strip().split()[-1])
                        name = json_data['tags']['taskName'].strip()
                        cost_time = int(json_data['tags']['threadCost'])
                        offset = int(json_data['tags']['taskOffset'])
                        thread_name = json_data['tags']['threadName'].strip()
                        t = {'name': name, 'costTime': cost_time, 'offset': offset, 'threadName': thread_name}
                        task.append(t)
                    except Exception as e:
                        logger.error(json_data)
                        logger.error(e)
                if 'startup' in line:
                    if task:
                        task.sort(key=lambda i: i['offset'])
                        tasks.append(task)
                        task = []
        if not tasks:
            logger.error('tasks is empty.')

        base_name = os.path.splitext(os.path.basename(self.log))[0]
        if not base_name:
            logger.error('log name is empty')
        self.task_csv(tasks, base_name, thread_type)

        self.task_png(tasks, base_name, thread_type, 'offset')
        self.task_png(tasks, base_name, thread_type, 'costTime')

    def task_png(self, tasks, name, thread_type, data_type):
        offsets, cost_times = {}, {}
        offsets_max, offsets_min, offsets_median, cost_times_max, cost_times_min, cost_times_median = [], [], [], [], [], []
        for tl in tasks:
            for t in tl:
                if t['name'] in offsets.keys():
                    offsets[t['name']].append(t['offset'])
                    cost_times[t['name']].append(t['costTime'])
                else:
                    offsets[t['name']] = [t['offset']]
                    cost_times[t['name']] = [t['costTime']]
        for k, v in offsets.items():
            offsets_max.append(max(v))
            offsets_min.append(min(v))
            offsets_median.append(np.median(v))
        for k, v in cost_times.items():
            cost_times_max.append(max(v))
            cost_times_min.append(min(v))
            cost_times_median.append(np.median(v))

        names = list(offsets.keys())
        _max, _min, _median = [], [], []
        if data_type == 'offset':
            _max = offsets_max
            _min = offsets_min
            _median = offsets_median
        elif data_type == 'costTime':
            _max = cost_times_max
            _min = cost_times_min
            _median = cost_times_median

        plt.figure(dpi=128, figsize=(30, 17))
        plt.subplots_adjust(top=0.95, bottom=0.3, left=0.08, right=0.95)
        plt.xticks(rotation=90)

        plt.bar(x=names, height=_max, alpha=0.8, facecolor='yellowgreen', label='max')
        plt.bar(x=names, height=_min, alpha=0.85, facecolor='lightskyblue', label='min')
        plt.scatter(names, _median, marker='_', color='red', label='median')
        for a, b in zip(names, _max):
            plt.text(a, b, b, ha='center', va='bottom', fontsize=9)
        for a, b in zip(names, _min):
            if b != 0:
                plt.text(a, 0.98 * b, b, ha='center', fontsize=9)

        plt.title(f'{thread_type} Task {data_type} {self.info["name"]} {DID[self.did]}', fontsize=33)
        plt.xlabel('task name', fontsize=30, color='black')
        plt.ylabel(f'{data_type}(ms)', fontsize=30, color='black')
        plt.tick_params(axis='y', which='major', labelsize=20)
        plt.tick_params(axis='x', which='major', labelsize=15)
        plt.legend(loc='upper left', fontsize=30)
        plt.savefig(f"{result_path()}/Task_{thread_type}_{data_type}_{name}.png")
        plt.close()

    def task_csv(self, tasks, base_name, thread_type):
        f = csv.writer(open(f'{result_path()}/Task_{thread_type}_{base_name}.csv', 'w'))
        f.writerow(['round', 'name', 'offset', 'costTime', 'threadName'])
        for i, tl in enumerate(tasks):
            for t in tl:
                f.writerow([i, t['name'], t['offset'], t['costTime'], t['threadName']])
