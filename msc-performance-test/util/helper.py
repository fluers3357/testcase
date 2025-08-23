#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os
import subprocess
import time
from util.test_logger import logger
from constant import *
import socket
import hashlib

def shell(cmd):
    ret = subprocess.run(cmd, stdout=subprocess.PIPE)
    return ret.stdout.decode('utf-8')


def get_available_port(default):
    """获取可用端口"""
    port = default
    logger.debug(f'开始查找可用端口，起始端口: {port}')
    start_total = time.time()
    
    while True:
        logger.debug(f'正在检查端口 {port}...')
        start_time = time.time()
        ret = shell(['lsof', f'-i:{port}'])
        check_time = time.time() - start_time
        logger.debug(f'端口 {port} 检查耗时: {check_time:.3f}秒, 结果: {"被占用" if ret else "可用"}')
        
        if not ret:
            total_time = time.time() - start_total
            logger.debug(f'找到可用端口: {port}, 总耗时: {total_time:.3f}秒')
            return port
            
        logger.debug(f'端口 {port} 被占用，尝试下一个端口')
        port += 1
        
def get_device_specific_port(device_id, base_port=10000, port_range=5000, max_attempts=10):
    """
    根据设备 ID 生成可用的端口号，如果初始端口被占用则递增尝试
    
    Args:
        device_id: 设备 ID
        base_port: 端口号起始值，默认 10000
        port_range: 端口号范围，默认 5000 (即 10000-15000)
        max_attempts: 最大尝试次数，默认 10
        
    Returns:
        int: 可用的端口号
    """
    try:
        # 使用设备 ID 的后8位作为基础
        device_suffix = device_id[-8:] if len(device_id) > 8 else device_id
        
        # 计算初始端口
        hash_obj = hashlib.md5(device_suffix.encode())
        hash_value = int(hash_obj.hexdigest(), 16)
        initial_port = base_port + (hash_value % port_range)
        
        # 从初始端口开始尝试
        current_port = initial_port
        attempts = 0
        
        while attempts < max_attempts:
            if is_port_available(current_port):
                if current_port != initial_port:
                    logger.info(f"初始端口 {initial_port} 被占用，使用新端口 {current_port}")
                return current_port
                
            current_port += 1
            attempts += 1
            
            # 确保端口号在有效范围内
            if current_port >= base_port + port_range:
                current_port = base_port
                
            logger.debug(f"端口 {current_port-1} 被占用，尝试下一个端口 {current_port}")
            
        raise Exception(f"无法找到可用端口，已尝试 {max_attempts} 次")
        
    except Exception as e:
        logger.error(f"获取设备端口时出错: {str(e)}")
        raise


def is_port_available(port):
    """
    检查端口是否可用
    
    Args:
        port: 要检查的端口号
        
    Returns:
        bool: 端口是否可用
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            result = s.connect_ex(('127.0.0.1', port))
            if result != 0:
                logger.debug(f"端口 {port} 可用")
                return True
            else:
                logger.debug(f"端口 {port} 被占用")
                return False
    except Exception as e:
        logger.error(f"检查端口 {port} 时发生错误: {str(e)}")
        return False

def package_info(url):
    file_name = url.split('/')[-1]
    if file_name.endswith('.apk'):
        _type = DEVICE_TYPE_ANDROID
    elif file_name.endswith('.ipa'):
        _type = DEVICE_TYPE_IOS
    elif file_name.endswith('.hap'):
        _type = DEVICE_TYPE_HARMONY
    else:
        raise SystemError('file ext name is not apk or ipa.')
    name = os.path.splitext(file_name)[0]
    return {'name': name, 'type': _type}


def log_file_path(info, did):
    name = f'{info["type"]}-{info["name"]}-{DID[did]}-{did}.log'
    return os.path.join(result_path(), name)


def full_log_file_path(info, did):
    name = f'{info["type"]}-{info["name"]}-{DID[did]}-{did}-FULL-LOG.log'
    return os.path.join(result_path(), name)


def result_path():
    return os.path.join(os.getcwd(), 'result')


def up(path):
    return os.path.dirname(path)
