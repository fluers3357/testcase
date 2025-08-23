#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os
import random
import shutil
import time
import requests
import subprocess

import pexpect
import pytest
from appium.webdriver.appium_service import AppiumService

from constant import *
from util.adb_helper import find_adb
from util.device_logger import DeviceLogger
from util.helper import get_available_port, package_info
from util.http_client import HttpClient
from util.test_logger import logger


def pytest_addoption(parser):
    parser.addoption('--package', action='store', required=True, help='package url')
    parser.addoption('--msc-bundle-url', help='msc bundle url', required=True)
    parser.addoption('--device-id', action='store', required=True, help='device id')
    parser.addoption('--test-count', action='store', help='test count', type=int, default=100)
    parser.addoption('--ios-beta', action='store_true', help='ios beta version')
    parser.addoption('--android-perfetto', action='store_true', help='enable android perfetto')
    parser.addoption('--sleep-time', action='store', help='sleep second', type=int, default=5)
    parser.addoption('--trace-duration', action='store', help='trace duration', default='5')
    parser.addoption('--case-name', help='msc test case name', required=True)
    parser.addoption('--test-demo-app', help='test msc demo app', action="store_true", default=False)
    parser.addoption('--timer-mode', help='timer-mode', action="store_true", default=False)
    parser.addoption('--desc', help='msc test desc', required=True)
    parser.addoption('--container-url', help='container url', required=True)
    parser.addoption('--group', help='group', required=True)
    parser.addoption('--use-external-appium', action='store_true', default=False,
                    help='使用外部已存在的 Appium 服务，否则启动新的 Appium 服务')

@pytest.fixture(scope='session')
def is_test_demo_app(request):
    return request.config.getoption('--test-demo-app')

@pytest.fixture(scope='session')
def is_timer_mode(request):
    return request.config.getoption('--timer-mode')

@pytest.fixture(scope='session')
def appPackage(is_test_demo_app):
    return MEITUAN_PACKAGE_NAME if not is_test_demo_app else DEMO_PACKAGE_NAME

@pytest.fixture(scope='session')
def appPackage_Harmony(request):
    return HMEITUAN_PACKAGE_NAME

@pytest.fixture(scope='session')
def appActivity(is_test_demo_app):
    return MEITUAN_MAIN_ACTIVITY if not is_test_demo_app else DEMO_MAIN_ACTIVITY


@pytest.fixture(scope='session')
def local_package(request):
    url = request.config.getoption('--package')
    if not url:
        raise SystemError('package is none.')
    file_name = url.split('/')[-1]
    if os.path.exists(file_name):
        local_file = os.path.abspath(file_name)
    else:
        # 支持本地路径的包
        if os.path.exists(url):
            local_file = os.path.abspath(file_name)
            shutil.copy(url, local_file)
        else:
            local_file = HttpClient.download(url, '')
    logger.info(f'local package: {local_file}')
    yield local_file
    os.system(f'rm -f {local_file}')


@pytest.fixture(scope='session')
def package(request):
    path = request.config.getoption('--package')
    if not path:
        raise SystemError('package is none.')
    return package_info(path)


@pytest.fixture(scope='session')
def msc_bundle_url(request):
    return request.config.getoption('--msc-bundle-url')


@pytest.fixture(scope='session')
def case_name(request):
    return request.config.getoption('--case-name')


@pytest.fixture(scope='session')
def device_id(request):
    return request.config.getoption('--device-id')


@pytest.fixture(scope='session')
def test_count(request):
    return request.config.getoption('--test-count')

@pytest.fixture(scope='session')
def desc(request):
    return request.config.getoption('--desc')

@pytest.fixture(scope='session')
def enable_perfetto(request):
    return request.config.getoption('--android-perfetto')

@pytest.fixture(scope='session')
def sleep_time(request, device_id):
    return request.config.getoption('--sleep-time')

@pytest.fixture(scope='session')
def container_url(request):
    return request.config.getoption('--container-url')

@pytest.fixture(scope='session')
def group(request):
    return request.config.getoption('--group')

@pytest.fixture(scope='session')
def trace_duration(request, device_id):
    return request.config.getoption('--trace-duration')

@pytest.fixture(scope='session')
def ios_bundle(request):
    if request.config.getoption('--ios-beta'):
        return MEITUAN_BUNDLE_ID_BETA
    return MEITUAN_BUNDLE_ID

@pytest.fixture(scope='session')
def use_external_appium(request):
    return request.config.getoption('--use-external-appium')

def get_device_specific_port(device_id, base_port=10000):
    """
    基于设备 ID 获取专属端口号，并确保端口可用
    """
    import socket
    import hashlib
    
    def is_port_in_use(port):
        """检查端口是否被使用"""
        try:
            # 尝试连接端口
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect(('localhost', port))
            return True
        except socket.error:
            return False
            
    def is_appium_running_on_port(port):
        """检查指定端口是否运行着 Appium 服务"""
        try:
            response = requests.get(f'http://localhost:{port}/wd/hub/status', timeout=1)
            return response.status_code == 200
        except:
            return False

    # 使用设备 ID 生成稳定的哈希值
    device_hash = int(hashlib.md5(device_id.encode()).hexdigest(), 16)
    port_offset = device_hash % 4000  # 限制偏移量范围
    base_port = max(base_port, 10000)  # 确保基础端口号不小于 10000
    
    # 初始端口 = 基础端口 + 设备特定偏移量
    initial_port = base_port + port_offset
    current_port = initial_port
    
    # 在一定范围内查找可用端口
    for _ in range(100):  # 最多尝试 100 个端口
        if not is_port_in_use(current_port) and not is_appium_running_on_port(current_port):
            logger.debug(f'设备 {device_id} 分配到端口: {current_port}')
            return current_port
        
        # 如果端口被占用，尝试下一个端口
        current_port += 1
        if current_port >= base_port + 5000:  # 超出范围则从基础端口重新开始
            current_port = base_port
            
    raise RuntimeError(f'无法为设备 {device_id} 找到可用端口')

def get_appium_command():
    """获取 appium 启动命令"""
    import subprocess
    import os
    
    # 尝试几种可能的 appium 路径
    possible_paths = [
        'appium',  # 系统 PATH 中的 appium
        '/home/sankuai/.nvm/versions/node/v14.13.1/bin/node /opt/meituan/conan-slave-plugin/appium-1.21.0',
        '/usr/local/bin/appium',
        'npx appium'
    ]
    
    # 使用 find 命令查找 appium 相关文件
    try:
        # 查找 appium 可执行文件
        find_result = subprocess.run(
            'find /opt /home -name "appium*" -type f -executable 2>/dev/null | head -5',
            shell=True, capture_output=True, timeout=10, text=True
        )
        if find_result.returncode == 0 and find_result.stdout.strip():
            found_paths = find_result.stdout.strip().split('\n')
            possible_paths.extend(found_paths)
            logger.info(f'通过 find 命令找到的 appium 路径: {found_paths}')
    except Exception as e:
        logger.debug(f'find 命令执行失败: {e}')
    
    # 查找 node 和 appium 组合
    try:
        node_result = subprocess.run(
            'find /home -name "node" -type f -executable 2>/dev/null | head -3',
            shell=True, capture_output=True, timeout=10, text=True
        )
        appium_result = subprocess.run(
            'find /opt -name "appium*" -type f 2>/dev/null | head -3',
            shell=True, capture_output=True, timeout=10, text=True
        )
        
        if node_result.returncode == 0 and appium_result.returncode == 0:
            node_paths = node_result.stdout.strip().split('\n') if node_result.stdout.strip() else []
            appium_paths = appium_result.stdout.strip().split('\n') if appium_result.stdout.strip() else []
            
            # 组合 node 和 appium 路径
            for node_path in node_paths:
                for appium_path in appium_paths:
                    if node_path and appium_path:
                        combined_cmd = f'{node_path} {appium_path}'
                        possible_paths.append(combined_cmd)
                        
    except Exception as e:
        logger.debug(f'查找 node/appium 组合失败: {e}')
    
    # 测试每个路径
    for cmd in possible_paths:
        try:
            # 测试命令是否可用
            result = subprocess.run(f'{cmd} --version', shell=True, capture_output=True, timeout=5)
            if result.returncode == 0:
                logger.info(f'找到可用的 appium 命令: {cmd}')
                return cmd
        except Exception as e:
            logger.debug(f'测试命令失败 {cmd}: {e}')
            continue
    
    # 如果都不可用，使用默认路径
    default_cmd = '/home/sankuai/.nvm/versions/node/v14.13.1/bin/node /opt/meituan/conan-slave-plugin/appium-1.21.0'
    logger.warning(f'未找到可用的 appium 命令，使用默认路径: {default_cmd}')
    return default_cmd

@pytest.fixture(scope='session')
def connect(device_id, use_external_appium):
    if use_external_appium:
        return connect_external_appium(device_id)
    else:
        port = get_device_specific_port(device_id)
        logger.info(f'启动新的 Appium 服务，端口: {port}')
        
        appium_cmd = f'{get_appium_command()} -p {port}'
        appium_process = subprocess.Popen(appium_cmd, shell=True)
        
        time.sleep(10)
        
        try:
            response = requests.get(f"http://localhost:{port}/wd/hub/status", timeout=10)
            if response.status_code == 200:
                logger.info(f"新 Appium 服务启动成功: localhost:{port}")
            else:
                raise Exception(f"Appium 服务状态异常: {response.status_code}")
        except Exception as e:
            appium_process.terminate()
            raise Exception(f"无法连接到新启动的 Appium 服务: {e}")
        
        yield appium_process, port
        
        appium_process.terminate()
        logger.info(f'关闭 Appium 服务，端口: {port}')

def connect_external_appium(device_id):
    """连接到外部已存在的 Appium 服务"""
    # 查找现有的 Appium 服务
    for port in range(4723, 4800):  # 常见的 Appium 端口范围
        try:
            response = requests.get(f'http://localhost:{port}/wd/hub/status', timeout=1)
            if response.status_code == 200:
                logger.info(f'找到外部 Appium 服务: localhost:{port}')
                return None, port
        except:
            continue
    
    # 如果没找到，使用默认端口
    default_port = 4723
    logger.info(f'使用默认 Appium 端口: {default_port}')
    return None, default_port

@pytest.fixture(scope='module')
def log(package, device_id):
    device_logger = DeviceLogger(package, device_id)
    device_logger.run()
    yield device_logger
    device_logger.stop()


@pytest.fixture(scope='session')
def adb(request):
    return find_adb()


@pytest.fixture(scope='session')
def ios_version(request, device_id):
    info = pexpect.spawn(f'ideviceinfo -u {device_id}', timeout=300, encoding='utf-8')
    info.expect(pexpect.EOF)
    for line in info.before.split('\n'):
        if 'ProductVersion' in line:
            return line.split()[-1]
    logger.error('iOS ProductVersion not found.')
    return '14.0.0'

