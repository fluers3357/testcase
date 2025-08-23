#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import os
import re
import shutil
import signal
import subprocess
import threading
import time

import pytest
from appium import webdriver
from MSCTest.Performance.util import get_target_query
from util.dx_message import send_message
from case.base_startup import BaseStartup
from constant import *
from util.device_logger import DeviceLogger
from util.json_helper import loadJsonFromFile, dumpJsonToFile
from util.perfetto import Perfetto
from util.test_logger import logger
from case.common_func import rename_result_file, mk_new_file, get_current_test_log, get_result_path,send_message_to_admin
from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH
import monitor
from case.common_func import *
from util.process_phase_data import *
from env_config import *
import time
import gl
from util.nano_api import NanoAPI
import requests

# 在文件开头添加版本检查
# import selenium
# import appium
# logger.info(f"Selenium version: {selenium.__version__}")
# logger.info(f"Appium-Python-Client version: {appium.version}")

# 检查是否有新版本的UiAutomator2Options
# try:
#     from appium.options.android import UiAutomator2Options
#     logger.info("支持新版本API (UiAutomator2Options)")
# except ImportError:
#     logger.info("使用旧版本API (desired_capabilities)")

class TestAndroidStartup(BaseStartup):

    @pytest.fixture(scope='session')
    def driver(self, connect, device_id, appPackage, appActivity):
        _, port = connect
        logger.debug(f'开始配置 WebDriver，设备ID：{device_id}, 端口：{port}')
        
        # 🎯 修改：使用新版本API格式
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
                logger.debug("使用旧版本API创建WebDriver成功")
                
                logger.debug(f'WebDriver 创建成功，session_id: {driver.session_id}')
                
                # 读取现有配置
                with open('perf_android_config.json', 'r') as f:
                    config = json.load(f)
                # 添加 desired_caps 到配置中
                config['desired_caps'] = caps
                # 保存更新后的配置
                with open('perf_android_config.json', 'w') as f:
                    json.dump(config, f)
                set_webdriver_2_json(server_url, driver.session_id, appPackage)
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
                    send_message_to_admin(device_id,'不在线')
                    gl.add_exception("device_offline", "测试设备掉线")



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

    def start_full_log(self, log_cmd):
        obj = subprocess.Popen(log_cmd, bufsize=0, shell=True,
                               stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.log_process = obj
        time.sleep(1)

    def stop_full_log(self, log_path):
        re1 = r"key='msc.js.error.count'(.*?)value=1.0"
        re2 = "FATAL EXCEPTION"
        re3 = r"[\d\s.:-]+\s+E\s+(.*)"
        re4 = "Crash GUID"
        miui_process = "com.miui.dmregservice"
        if self.log_process:
            self.log_process.send_signal(signal.SIGINT)
        time.sleep(1)
        start_exception_detail = False
        self.error_detail = ""
        start_crash_detail = False
        crash_line_count = 30
        with open(log_path, "r", errors="ignore") as obj:
            for line in obj.readlines():
                if len(line.strip()) == 0:
                    continue
                if start_exception_detail:
                    if miui_process in line:
                        start_exception_detail = False
                        self.error_detail = ""
                    elif re.search(re3, line):
                        self.error_detail += line
                    else:
                        start_exception_detail = False
                        obj.close()
                        return True
                if start_crash_detail:
                    if crash_line_count == 0:
                        start_crash_detail = False
                        obj.close()
                        return True
                    else:
                        crash_line_count -= 1
                        self.error_detail += line
                if re.search(re1, line):
                    self.error_detail = "js_error"
                    obj.close()
                    return True
                if re2 in line:
                    self.error_detail += line
                    start_exception_detail = True
                if re4 in line:
                    self.error_detail += line
                    start_crash_detail = True
        obj.close()
        return False

    def test_msc_start_up(self, local_package, test_count, sleep_time, msc_bundle_url, device_id, case_name, desc,
                          is_timer_mode, container_url, group):
        try:
            # perfetto = Perfetto(package, device_id, trace_duration)
            # device_logger = DeviceLogger(package, device_id)
            # device_logger.run()
            # del_result_file()
            app_id = get_target_query(msc_bundle_url, APP_ID_PARAM, '')

            def test_cold_start_pre_launch():
                '''冷启动'''
                # 冷启，禁用所有的预热逻辑
                return f'imeituan://www.meituan.com/msc/debug?msc_test_disable_pre_load=true'

            def test_business_pre_hot_start_pre_launch():
                '''业务预热'''
                # 在业务白名单中增加本次测试的目标小程序
                return f'imeituan://www.meituan.com/msc/debug?msc_test_mock_horn=%5B%7B%22type%22%3A%22msc_preload%22%2C%22key%22%3A%22appWhiteList%22%2C%22value%22%3A%5B%22{app_id}%22%5D%7D%5D'

            def test_cache_render_command_start_pre_launch():
                '''业务预热'''
                # 在业务白名单中增加本次测试的目标小程序
                return f'imeituan://www.meituan.com/msc/debug?msc_perf_test=true&msc_render_cache_mode=true'

            pre_launch_url_action_dict = {
                'test_business_pre_hot_start': test_business_pre_hot_start_pre_launch,
                'test_cold_start': test_cold_start_pre_launch,
                'test_cache_render_command_start': test_cache_render_command_start_pre_launch,
            }
            pre_launch_url = pre_launch_url_action_dict[
                case_name]() if case_name in pre_launch_url_action_dict else None
            # 给所有的 pre_launch_url 都加上性能测试模式开关
            if not pre_launch_url:
                pre_launch_url = 'imeituan://www.meituan.com/msc/debug?msc_perf_test=true'
            elif pre_launch_url.endswith('&'):
                pre_launch_url += 'msc_perf_test=true'
            else:
                pre_launch_url += '&msc_perf_test=true'
            logger.info(f"pre_launch_url: {pre_launch_url}")
            # pre_launch_case_dict用于配置预执行case
            pre_launch_case_dict = {
                'test_all_goods_cold_start': "test_all_goods_env_config",
            }
            pre_launch_case = pre_launch_case_dict[
                case_name] if case_name in pre_launch_case_dict.keys() else "test_env_config"
            the_revised_dict = get_json_data("android", msc_bundle_url, device_id, pre_launch_url, desc, container_url, local_package)
            the_revised_dict["device_id"] = device_id
            use_mtwebview = get_target_query(msc_bundle_url, USE_MTWEBVIEW_PARAM, '')
            the_revised_dict["use_mtwebview"] = use_mtwebview
            write_json_data("android", the_revised_dict)
            args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
            message_receivers = args_info["message_receivers"]
            mk_new_file()
            tags = {}
            tags["device"] = device_id
            time_manager = TimeManager()
        except Exception as e:
            logger.error(f"准备预启动环境报错 {e}", exc_info=True)
            gl.add_exception("pre_test_env_fail", "准备预启动环境报错")
        try:
            fail_count = 0
            # test_env_config
            target_file = "./result/log/env_config_base.log"
            if os.path.exists(target_file):
                os.remove(target_file)
            target_file = "./result/log/env_config_test.log"
            if os.path.exists(target_file):
                os.remove(target_file)
            if pre_launch_url is not None:
                the_revised_dict["group"] = "pre_launch"
                the_revised_dict["round"] = -1
                write_json_data("android", the_revised_dict)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case {pre_launch_case} -c perf_android_config.json -g")
                get_current_test_log(ANDROID_PLATFORM, PRE_LAUNCH_GROUP, -1, case_name)
                if cmd_result != 0:
                    gl.add_exception("mpium_fail", "mpium执行预启动case异常")
        except Exception as e:
            logger.error(f"预启动测试执行报错: {e}", exc_info=True)
            gl.add_exception("pre_test_fail", "预启动测试执行失败")
        try:
            for i in range(test_count):
                logger.info(f'第{i}轮开始执行')
                the_revised_dict["group"] = group
                the_revised_dict["round"] = i
                write_json_data("android", the_revised_dict)
                if is_timer_mode:
                    config = get_json_data2("android")
                    config[ENABLE_TIMER_MODE_KEY] = True
                    write_json_data("android", config)
                full_log_path = f"{get_result_path()}/full_log_{i}.log"
                self.start_full_log(f"adb -s {device_id} logcat > {full_log_path}")
                # 性能测试开始
                begin_time = int(round(time.time() * 1000))
                time.sleep(sleep_time)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case {case_name} -c perf_android_config.json -g")
                is_fatal = self.stop_full_log(full_log_path)
                if not is_fatal:
                    os.remove(full_log_path)
                logger.info(f"第{i}轮is_fatal状态{is_fatal}")
                # 性能测试结束
                if is_timer_mode:
                    # 恢复配置文件，因为这个文件会被后面的测试复用
                    config = get_json_data2("android")
                    del (config[ENABLE_TIMER_MODE_KEY])
                    write_json_data("android", config)
                end_time = int(round(time.time() * 1000))
                duration = end_time - begin_time
                monitor.report_duration("execute_time", duration=duration)
                time_manager.add_execute_time(duration)
                logger.info(f'第{i}轮测试完成')
                get_current_test_log(ANDROID_PLATFORM, group, i, case_name)
                test_log_data = loadJsonFromFile(get_result_path() + "/fp_fsp_result.json", [])
                current_round_data = test_log_data[-1]
                handleJSONTrace = True if get_target_query(msc_bundle_url, 'generateChromeJson', '').lower() == 'true' else None
                deal_trace_log(ANDROID_PLATFORM, group, current_round_data, handleJSONTrace=handleJSONTrace)
                report_every_round_data(current_round_data, device_id)
                if is_fatal:
                    current_round_data["success"] = False
                    current_round_data["error_type"] = "fatal_exception"
                    current_round_data['error_message'] = self.error_detail
                    error_messages = self.error_detail.split('\n')
                    current_round_data['error_detail'] = {
                        'type': "fatal_exception",
                        'message': error_messages[0],
                        'stack': error_messages
                    }
                    gl.add_exception("fatal_fail", "执行case中出现fatal异常")
                if cmd_result != 0:
                    current_round_data["success"] = False
                    current_round_data["error_type"] = "mpium_fail"
                    gl.add_exception("fatal_fail", "mpium执行case异常")
                dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
                if current_round_data["success"] is False:
                    fail_count = fail_count + 1
                    group_desc = "对照组" if group == BASE_GROUP else "实验组"
                    error_type = current_round_data["error_type"] if "error_type" in current_round_data else "Unknown"
                    message_receivers = message_receivers if isinstance(message_receivers, list) else message_receivers.strip().split(',')
                    send_message(message_receivers, f'MSC 性能测试{group_desc}第{i}次执行失败❗️，已累计失败{fail_count}次，任务描述：{desc}，移动设备：{the_revised_dict["device_desc"]}。'
                                                    f'[日志信息|{args_info["build_url"] + "console"}]'
                                                    f'，错误类型：{error_type}')
        except Exception as e:
            logger.error(f"页面加载耗时用例执行异常 {e}", exc_info=True)
        finally:
            rename_result_file(group)
            gl.should_throw_exception()
