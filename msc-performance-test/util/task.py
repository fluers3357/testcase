#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
from dataclasses import dataclass
from util.test_logger import logger
import csv


@dataclass
class Task:
    name: str = ''
    offset: int = 0
    costTime: int = 0
    threadName: str = ''


def android_task():
    tasks = []
    with open('../case/temp/005e0f760804 - AuroraLogger.log') as f:
        task = None
        for l in f:
            if 'AttachMainProcess_start' in l and 'costTime' not in l:
                task = []
                if not task:
                    tasks.append(task)
            if '[Finish]' in l:
                data = l.strip().split('[Finish]')[-1].split(',')
                t = Task()
                t.name = data[0].split('=')[-1].strip()
                t.costTime = int(data[1].split('=')[-1])
                t.offset = int(data[2].split('=')[-1])
                t.threadName = data[3].split('=')[-1].strip()
                task.append(t)

    num = 0
    for tl in tasks:
        f = csv.writer(open(f'task{num}.csv', 'w'))
        f.writerow(['name', 'offset', 'costTime', 'threadName'])
        for t in tl:
            f.writerow([t.name, t.offset, t.costTime, t.threadName])
        num += 1


def ios_task():
    import re
    import json
    prog = re.compile(r"{.*}")
    data = []
    with open('/Users/hhk/MT/PTQA/meituan/meituan-performance-test/iOS-00008030-001428423A61802E-11.9.400-89017.log',
              'r') as file:
        for line in file:
            result = prog.search(line.strip())
            if not result:
                continue
            json_str = result.group(0)
            j = json.loads(json_str)
            data.append(j)
    f = csv.writer(open(f'task_ios.csv', 'w'))
    for d in data:
        vs = []
        ks = []
        for k, v in d['tags'].items():
            ks.append(k)
            vs.append(v)
        logger.info(f"{ks}")
        f.writerow(vs)


if __name__ == '__main__':
    ios_task()
