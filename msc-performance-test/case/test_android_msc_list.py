#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os
import subprocess
import time
import json

import pytest
from appium import webdriver
import selenium
from MSCTest.Performance.util import get_target_query

from case.base_startup import BaseStartup
from constant import *
from util.device_logger import DeviceLogger
from util.json_helper import loadJsonFromFile
from util.perfetto import Perfetto
from util.test_logger import logger
from case.common_func import rename_result_file, mk_new_file, get_current_test_log, get_result_path, cal_result_list, cal_metrics_result,get_current_list_test_log,report_every_round_data
#from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH
#import monitor

from env_config import *
import time
import gl
import requests
import pkg_resources 


class TestAndroidStartup(BaseStartup):

    @pytest.fixture(scope='session')
    def driver(self, connect, device_id, appPackage, appActivity):
        _, port = connect
        logger.debug(f'开始配置 WebDriver，设备ID：{device_id}, 端口：{port}')
        
        # 输出版本信息
        try:
            appium_version = pkg_resources.get_distribution("appium-python-client").version
            logger.info(f"Appium-Python-Client version: {appium_version}")
        except Exception as e:
            logger.warning(f"无法获取 Appium-Python-Client 版本信息: {e}")
        logger.info(f"Selenium version: {selenium.__version__}")
        caps = {
            'platformName': 'Android',
            'platformVersion': '10',
            'deviceName': 'Android',
            'udid': device_id,
            'appPackage': appPackage,
            'appActivity': appActivity,
            'noReset': True,
            'androidInstallTimeout': DEFAULT_LONG_TIMEOUT,
            'adbExecTimeout': DEFAULT_SHORT_TIMEOUT,
            'newCommandTimeout': DEFAULT_SHORT_TIMEOUT,
            'autoLaunch': False,
            'optionalIntentArguments': ANDROID_MEITUAN_ENV
        }

        server_url = f'http://localhost:{port}/wd/hub'
        logger.debug(f'正在连接 Appium 服务器：{server_url}')

        max_retries = 3
        retry_count = 0
        last_exception = None

        while retry_count < max_retries:
            try:
                # 在创建会话前检查设备连接状态
                device_check_cmd = f"adb -s {device_id} get-state"
                device_state = subprocess.check_output(device_check_cmd, shell=True).decode().strip()
                if device_state != "device":
                    raise Exception(f"设备 {device_id} 未正确连接，状态: {device_state}")

                # 检查 Appium 服务器状态
                try:
                    response = requests.get(f"{server_url}/status", timeout=5)
                    if response.status_code != 200:
                        raise Exception(f"Appium 服务器状态异常: {response.status_code}")
                except requests.exceptions.RequestException as e:
                    raise Exception(f"无法连接到 Appium 服务器: {e}")

                logger.debug(f"第 {retry_count + 1} 次尝试创建 WebDriver...")
                driver = webdriver.Remote(
                    command_executor=server_url,
                    desired_capabilities=caps
                )
                logger.debug(f'WebDriver 创建成功，session_id: {driver.session_id}')

                set_webdriver_list_json(server_url, driver.session_id, appPackage)
                driver.implicitly_wait(5)

                yield driver

                logger.debug('测试会话结束，准备关闭 WebDriver')
                try:
                    driver.quit()
                    logger.debug('WebDriver 已成功关闭')
                except Exception as e:
                    logger.error(f'关闭 WebDriver 时出错：{e}', exc_info=True)
                break
                
            except Exception as e:
                last_exception = e
                retry_count += 1
                logger.error(f'第 {retry_count} 次创建 WebDriver 失败: {e}')

                # 在重试前等待一段时间
                time.sleep(20)

                # 如果是最后一次重试失败，则抛出异常
                if retry_count >= max_retries:
                    logger.error(f'创建 WebDriver 失败，已重试 {max_retries} 次', exc_info=True)
                    raise last_exception

    def grant_permission(self, device_id, adb, appPackage):
        for p in ANDROID_PERMISSIONS:
            cmd = [adb, '-s', device_id, 'shell', 'pm', 'grant', appPackage, p]
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                logger.info(f"Successfully granted permission: {p}")
            except subprocess.CalledProcessError as e:
                if "Unknown permission" in e.stderr:
                    logger.warning(f"Skipping unknown permission: {p}")
                else:
                    logger.error(f"Error granting permission {p}: {e.stderr}")

    @pytest.fixture(scope='module', autouse=True)
    def handle_package(self, driver, device_id,local_package, appPackage):
        try:
            driver.unlock()
            driver.remove_app(appPackage)
            logger.info(f'uninstall {appPackage}')
            self.force_install(driver, device_id, local_package, appPackage)
            yield
        finally:
            try:
                driver.remove_app(appPackage)
                logger.info(f'uninstall {appPackage}')
            except Exception as e:
                logger.error(f'Error during uninstallation: {e}', exc_info=True)

    @pytest.fixture(scope='module', autouse=True)
    def pre_test(self, handle_package, package, device_id, adb, driver, appPackage, is_test_demo_app):
        if is_test_demo_app:
            self.grant_permission(device_id, adb, appPackage)
            return
        for i in range(-3, 0):
            self.grant_permission(device_id, adb, appPackage)
            self.run(package, driver, i, device_id, 5, 20, '')
            subprocess.check_call([adb, '-s', device_id, 'shell', 'am', 'force-stop', appPackage])
            logger.info(f'pre test round: {i}')


    def test_msc_list(self, package, sleep_time, msc_bundle_url, device_id, case_name, desc, test_count, group):
        # perfetto = Perfetto(package, device_id, trace_duration)
        # device_logger = DeviceLogger(package, device_id)
        # device_logger.run()
        # del_result_file()
        pre_launch_url_dic = {
        }
        pre_launch_url = pre_launch_url_dic[case_name] if case_name in pre_launch_url_dic.keys() else None
        # 给所有的 pre_launch_url 都加上性能测试模式开关
        if not pre_launch_url:
            pre_launch_url = 'imeituan://www.meituan.com/msc/debug?msc_perf_test=true'
        elif pre_launch_url.endswith('&'):
            pre_launch_url += 'msc_perf_test=true'
        else:
            pre_launch_url += '&msc_perf_test=true'
        logger.info(f"pre_launch_url: {pre_launch_url}")
        mk_new_file()
        the_revised_dict = get_list_json_data("android", msc_bundle_url, device_id, pre_launch_url, -1)
        the_revised_dict["group"] = group
        write_list_json_data("android", the_revised_dict)
        try:
            if pre_launch_url is not None:
                os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case test_env_config -c list_android_config.json -g")
            if group == TEST_GROUP:
                os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case test_make_config -c list_android_config.json -g")

                # the_revised_dict = get_list_json_data("android", msc_bundle_url, device_id, pre_launch_url, -1)
                # if "base_bundle_url" in the_revised_dict.keys():
                #     the_revised_dict = get_list_json_data("android", , device_id, pre_launch_url, -1)
                #     logger.info(f"Base bundle the_revised_dict: {json.dumps(the_revised_dict, indent=2)}")
                #     write_list_json_data("android", the_revised_dict)

                #     with open('list_android_config.json', 'r') as f:
                #         logger.info(f"Config before test_make_config (base bundle): {json.dumps(json.load(f), indent=2)}")
                #     os.system(
                #         f"PYTHONPATH={MPIUM_MODULE_PATH} python3 mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case test_make_config -c list_android_config.json -g")

            for i in range(test_count):
                the_revised_dict = get_list_json_data("android", msc_bundle_url, device_id, pre_launch_url, i)
                the_revised_dict["group"] = group
                write_list_json_data("android", the_revised_dict)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case {case_name} -c list_android_config.json -g")

                get_current_list_test_log(ANDROID_PLATFORM, group, i+1, case_name)
                # 处理 metrics_result.json
                metrics_file = os.path.join(get_result_path(), "metrics_result.json")
                if os.path.exists(metrics_file):
                    # 读取当前的 metrics 数据
                    with open(metrics_file, 'r') as f:
                        metrics_data = json.load(f)

                    # 添加数据结构检查日志
                    logger.info(f"metrics_data 类型: {type(metrics_data)}")
                    logger.info(f"metrics_data 内容示例: {json.dumps(metrics_data, indent=2)[:200]}...")
                    if isinstance(metrics_data, list):
                        logger.info(f"metrics_data 是列表，长度: {len(metrics_data)}")
                        if len(metrics_data) > 0:
                            logger.info(f"第一个元素类型: {type(metrics_data[0])}")
                            logger.info(f"第一个元素内容: {metrics_data[0]}")

                    # 从 metrics_data 中直接提取性能指标
                    metrics_dict = metrics_data[0] if metrics_data and len(metrics_data) > 0 else {}
                    current_fps = metrics_dict.get('fps', 0)
                    current_scrollHitchRatio = metrics_dict.get('scrollHitchRatio', 0) * 1000
                    current_minFPS = metrics_dict.get('minFPS', 0)

                    logger.info(f"第 {i} 轮数据 - fps: {current_fps}, scrollHitchRatio: {current_scrollHitchRatio}, minFPS: {current_minFPS}")

                    if current_fps == 0:
                        logger.warning(f"第 {i} 轮未找到有效的 fps 数据")
                    # 为每个结果添加 round 字段
                    for result in metrics_data:
                        result['round'] = i
                    # 处理上报数据
                    log_path = f"nanolog/{group}_{i+1}/run.log"
                    screen_shot_path = f"images/{group}_{i+1}/teardown.png"
                    logcat_path = f"logs/{group}_{i+1}/container_time.log"

                    current_round_data = {
                        "screen_shot_path": screen_shot_path,
                        "logcat_path": logcat_path,
                        "log_path": log_path,
                        "FPS": current_fps,
                        "scrollHitchRatio": current_scrollHitchRatio,
                        "minFPS": current_minFPS,
                        "group": group,
                        "round": i+1,
                        "success": True
                    }
                    if cmd_result != 0:
                        current_round_data["success"] = False
                    try:
                        report_every_round_data(current_round_data, device_id)
                    except Exception as e:
                        logger.error(e, exc_info=True)
                    # 根据 group 确定目标文件名
                    target_file = os.path.join(get_result_path(), f"metrics_result_{group}.json")

                    try:
                        # 如果目标文件已存在，读取并追加数据
                        if os.path.exists(target_file):
                            with open(target_file, 'r') as f:
                                existing_data = json.load(f)
                            existing_data.extend(metrics_data)
                            metrics_data = existing_data
                        else:
                            # 如果目标文件不存在，直接使用当前数据
                            logger.info(f"创建新的结果文件: metrics_result_{group}.json")

                        # 写入目标文件
                        with open(target_file, 'w') as f:
                            json.dump(metrics_data, f, indent=4)

                    except Exception as e:
                        logger.error(f"处理结果文件失败: {e}")

                    # 清空原始 metrics_result.json
                    with open(metrics_file, 'w') as f:
                        json.dump([], f)

                    logger.info(f"已处理第 {i} 轮测试结果，保存到 metrics_result_{group}.json")

            # 性能测试结束
            # cal_result_list()
            # cal_metrics_result(group)
        except Exception as e:
            logger.error(e, exc_info=True)
        finally:
            rename_result_file(group)
            gl.should_throw_exception()
