#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import json
import os.path
import re
import csv

import numpy
# 替换 pandas 导入
# from pandas import DataFrame
from scipy import stats

from constant import *
from util.helper import full_log_file_path
from util.test_logger import logger

# 自定义 DataFrame 实现
class DataFrame:
    def __init__(self, data=None):
        self.data = data or {}
        self._columns = list(self.data.keys()) if data else []
        self._index = list(range(len(next(iter(self.data.values()), []))))

    def __getitem__(self, key):
        if isinstance(key, str):
            return self.data.get(key, [])
        elif isinstance(key, list) or isinstance(key, tuple):
            return DataFrame({k: self.data.get(k, []) for k in key})
        return None

    def to_csv(self, path):
        with open(path, 'w', newline='') as f:
            writer = csv.writer(f)
            # 写入列名
            writer.writerow(self._columns)
            # 写入数据行
            rows = []
            for i in range(len(self._index)):
                row = [self.data.get(col, [])[i] if i < len(self.data.get(col, [])) else '' for col in self._columns]
                rows.append(row)
            writer.writerows(rows)

# 修改 _three_sigma 函数以适配自定义 DataFrame
def _three_sigma(df, keys):
    # 提取需要的列数据
    data = {k: df.data.get(k, []) for k in keys}

    # 计算每行的 z-score
    z_scores = {}
    for k in keys:
        if k in data and data[k]:
            try:
                # 尝试转换为数值类型
                values = [float(v) if v != '' else 0 for v in data[k]]
                z_scores[k] = stats.zscore(values)
            except:
                # 如果无法计算 z-score，则设置为 0
                z_scores[k] = [0] * len(data[k])

    # 找出符合条件的行索引
    valid_indices = []
    for i in range(len(df._index)):
        valid = True
        for k in keys:
            if k in z_scores and i < len(z_scores[k]):
                if abs(z_scores[k][i]) >= 3:
                    valid = False
                    break
        if valid:
            valid_indices.append(i)

    # 创建新的 DataFrame，只包含符合条件的行
    result_data = {}
    for col in df._columns:
        if col in df.data:
            result_data[col] = [df.data[col][i] for i in valid_indices if i < len(df.data[col])]

    return DataFrame(result_data)


class Parser:

    def __init__(self, info, did, test_type, log, count):
        self.info = info
        self.did = did
        self.test_type = test_type
        self.log = log
        self.count = count
        self.prog = re.compile(r"{.*}")
        self.data_keys = set()
        self.tag_keys = set()
        self.data_sort_keys = []
        self.test_data = {}
        self.step = None

    def run(self):
        logger.info(f'parser run, test type: {self.test_type}, device_type: {self.info["type"]}')
        df1, df2 = self._remove_outliers()
        return df1, df2

    def _remove_outliers(self):
        df = self._parse()
        df.to_csv(f'{self.log}.csv')
        if self.info['type'] == DEVICE_TYPE_ANDROID:
            if 'Main.init' not in self.data_keys:
                return df, _three_sigma(df, ANDROID_KEYS_SIMPLE)
            return df, _three_sigma(df, ANDROID_KEYS)
        elif self.info['type'] == DEVICE_TYPE_IOS:
            if 'FirstObjcLoad' not in self.data_keys:
                return df, _three_sigma(df, IOS_KEYS_SIMPLE)
            return df, _three_sigma(df, IOS_KEYS)
        else:
            raise SystemError

    def _collect_valid_data(self, log_file):
        valid_data = []
        if not os.path.isfile(log_file):
            logger.error(f'{log_file} file not found.')
            return valid_data
        for log in self._parse_file(log_file):
            if not self._validate_log(log):
                continue
            valid_data.append(log)
            self.data_keys = self.data_keys.union(log['data'].keys())
            self.tag_keys = self.tag_keys.union(log['tags'].keys())
        return valid_data.copy()

    def _parse(self):
        self._step()
        valid_data = self._collect_valid_data(self.log)
        if len(valid_data) < int(self.count) and DEVICE_TYPE_ANDROID == self.info['type']:
            logger.warning(f'log count: {len(valid_data)}, test count: {self.count}')
            valid_data = self._collect_valid_data(full_log_file_path(self.info, self.did))
        if not valid_data:
            raise SystemError(f'No data found in {full_log_file_path(self.info, self.did)}')
        sort_data = {}
        for dk in self.data_keys:
            i = 0
            while dk not in valid_data[i]['data'].keys():
                i = i + 1
            sort_data[dk] = int(valid_data[i]['data'][dk])
        for k, v in sorted(sort_data.items(), key=lambda item: item[1]):
            if k in self.data_keys:
                self.data_sort_keys.append(k)
        for log in valid_data:
            for top_key in log.keys():
                if top_key == 'type':
                    self.test_data.setdefault(top_key, [])
                    self.test_data[top_key].append(log[top_key])
                elif top_key == 'tags':
                    self._fill_empty_value(log[top_key], self.tag_keys)
                elif top_key == 'data':
                    self._fill_empty_value(log[top_key], self.data_sort_keys)
                    for i in range(len(self.step)):
                        start = 'start'
                        if i == 0:
                            end = self.step[0]
                            k = f'{start} ~ {end}'
                            value = -1
                            if end in self.data_keys:
                                value = log[top_key][end]
                            self.test_data.setdefault(k, [])
                            self.test_data[k].append(value)
                        else:
                            start = self.step[i - 1]
                            end = self.step[i]

                            k = f'{start} ~ {end}'
                            value = -1
                            if start in self.data_keys and end in self.data_keys:
                                value = log[top_key][end] - log[top_key][start]
                            self.test_data.setdefault(k, [])
                            self.test_data[k].append(value)
                    for t in ['T1', 'T2']:
                        self.test_data.setdefault(t, [])
                        self.test_data[t].append(self._t1t2(t, log[top_key]))
                    for t in ['T2 End']:
                        self.test_data.setdefault(t, [])
                        self.test_data[t].append(self._t1t2(t, log[top_key]))
                else:
                    logger.debug(f'top key: {top_key}')
            self.test_data.setdefault('version', [])
            self.test_data['version'].append(self.info['name'])
        df = DataFrame(self.test_data)
        return df

    def _fill_empty_value(self, dic, keys):
        for k in keys:
            self.test_data.setdefault(k, [])
            if k in dic:
                self.test_data[k].append(dic[k])
            else:
                self.test_data[k].append('')

    def _step(self):
        if DEVICE_TYPE_ANDROID == self.info['type']:
            self.step = ['App.attach+', 'App.onCreate-', 'Main.init', 'Main.onResume-', 'complete']
        elif DEVICE_TYPE_IOS == self.info['type']:
            self.step = ['FirstObjcLoad', 'FoundationBegin', 'ForegroundEnd', 'LaunchCompleted']
        else:
            raise SystemError

    def _t1t2(self, t, data):
        if DEVICE_TYPE_ANDROID == self.info['type']:
            if t == 'T1':
                if 'Main.init' not in self.data_keys:
                    return -1
                return data['Main.init']
            elif t == 'T2':
                if 'Main.init' not in self.data_keys:
                    return -1
                return data['complete'] - data['Main.init']
            elif t == 'T2 End':
                return data['complete']
            else:
                raise SystemError
        elif DEVICE_TYPE_IOS == self.info['type']:
            if t == 'T1':
                if 'ForegroundEnd' not in self.data_keys:
                    return -1
                return data['ForegroundEnd']
            elif t == 'T2':
                if 'ForegroundEnd' not in self.data_keys:
                    return -1
                return data['LaunchCompleted'] - data['ForegroundEnd']
            elif t == 'T2 End':
                return data['LaunchCompleted']
            else:
                raise SystemError
        else:
            raise SystemError

    def _validate_log(self, log):
        if 'type' not in log or log['type'] != self.test_type:
            return False
        if 'data' not in log or not log['data']:
            logger.warning(f'empty data')
            return False
        if 'tags' not in log or not log['tags']:
            logger.warning(f'empty tags')
            return False
        if self.info['type'] == DEVICE_TYPE_IOS:
            if log['tags']['loginUserId'] == '0':
                logger.error(f'login failed.')
                return False
            if log['tags']['lat'] == '0' or log['tags']['lng'] == '0':
                logger.error(f'get location failed.')
                return False
        return True

    def _parse_file(self, log):
        original_data = []
        with open(log, 'r') as file:
            for line in file:
                result = self.prog.search(line.strip())
                if not result:
                    continue
                json_str = result.group(0)
                # remove chinese in ios log: "city":"\\M-e\\M^L\\M^W\\M-d\\M-:\\M-,"
                json_str = re.sub(r'"city":".+?",', '', json_str)
                try:
                    j = json.loads(json_str)
                    original_data.append(j)
                except Exception as e:
                    logger.error(json_str)
                    logger.error(e)
        return original_data


if __name__ == '__main__':
    parser = Parser({'name': 'aimeituan-release_11.15.400-158587-aarch32', 'type': 'Android'}, '0093c4ce0804',
                    'startup', 'Android-aimeituan-release_11.15.400-158587-aarch32-Mi5X-3-0093c4ce0804.log', '50')
    parser.run()
