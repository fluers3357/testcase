#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Cuimaiqin <cuimaiqin@meituan.com>
"""
import os
import re
import shutil
import signal
from threading import Thread
from util.nano_api import NanoAPI
from tidevice._usbmux import Usbmux
from tidevice._device import Device
import subprocess
import time
import sys
import pexpect
import pytest
import wda
from util.dx_message import send_message
from case.base_startup import BaseStartup
from case.common_func import rename_result_file, mk_new_file, get_current_test_log, get_result_path,send_message_to_admin
from constant import *
from env_config import get_json_data, write_json_data
from util.helper import get_device_specific_port, result_path
from util.json_helper import loadJsonFromFile, dumpJsonToFile
from util.test_logger import logger
from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH, PYTHON_INTERPRETER
import monitor
from util.nano_api import NanoAPI
from util.process_phase_data import *
import time
import gl
import urllib.parse
from case.common_func import *
import traceback


class TestIOSStartup(BaseStartup):

    def uninstall(self, device_id, ios_bundle):
        logger.info(f"[WDA] 开始卸载应用，device_id: {device_id}, bundle: {ios_bundle}")
        try:
            # 使用 tidevice 替换 ideviceinstaller
            cmd = [PYTHON_INTERPRETER, '-m', 'tidevice', '-u', device_id, 'uninstall', ios_bundle]
            logger.info(f"[WDA] 执行卸载命令: {' '.join(cmd)}")
            
            result = subprocess.run(cmd, 
                                  capture_output=True, 
                                  text=True, 
                                  timeout=300)
            
            if result.returncode == 0:
                logger.info(f"[WDA] 应用卸载完成: {ios_bundle}")
            else:
                logger.warning(f"[WDA] 卸载可能失败，但继续执行: {result.stderr}")
                
        except Exception as e:
            logger.error(f"卸载应用失败: {e}")
            send_message_to_admin(device_id, '卸载应用失败')
            gl.add_exception("device_offline", "测试设备掉线")
            raise

    def install(self, device_id, local_package):
        logger.info(f"[安装] 开始安装应用: {os.path.basename(local_package)}")
        
        try:
            cmd = [PYTHON_INTERPRETER, '-m', 'tidevice', '-u', device_id, 'install', local_package]
            logger.info(f"[安装] 执行安装命令: {' '.join(cmd)}")
            
            # 使用 Popen 实时输出
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # 将stderr重定向到stdout
                text=True,
                bufsize=1,  # 行缓冲
                universal_newlines=True
            )
            
            # 实时读取并输出
            output_lines = []
            while True:
                output = process.stdout.readline()
                if output == '' and process.poll() is not None:
                    break
                if output:
                    output_line = output.strip()
                    logger.info(f"[tidevice] {output_line}")
                    output_lines.append(output_line)
                    
                    # 检查特定的成功/失败标志
                    if "InstallationSuccessful" in output_line:
                        logger.info("检测到安装成功标志")
                    elif "InstallationFailed" in output_line:
                        logger.error("检测到安装失败标志")
            
            # 等待进程结束
            return_code = process.poll()
            
            if return_code == 0:
                logger.info(f'{local_package} installed successfully.')
            else:
                full_output = '\n'.join(output_lines)
                logger.error(f"安装失败，返回码: {return_code}")
                logger.error(f"完整输出: {full_output}")
                raise Exception(f"安装失败: {full_output}")
                
        except Exception as e:
            logger.error(f"安装应用失败: {e}")
            send_message_to_admin(device_id, '安装应用失败')
            gl.add_exception("device_offline", "测试设备掉线")
            raise

    @pytest.fixture(scope='module', autouse=True)
    def port(self, device_id, ios_bundle):
        # 显示清理前的当前设备的 WDA 进程
        try:
            before_processes = subprocess.check_output(
                ['pgrep', '-fl', f'WebDriverAgent.*{device_id}|tidevice.*{device_id}.*wdaproxy'],
                text=True
            )
            if before_processes:
                logger.info(f"[WDA] 清理前发现的进程:\n{before_processes}")
        except subprocess.CalledProcessError:
            logger.info(f"[WDA] 设备 {device_id} 清理前未发现进程")

        # 只清理当前设备的进程
        try:
            subprocess.run(
                ['pkill', '-f', f'WebDriverAgent.*{device_id}|tidevice.*{device_id}.*wdaproxy'],
                capture_output=True
            )
            time.sleep(2)  # 等待进程完全退出


            # 确认清理结果
            remaining = subprocess.check_output(
                ['pgrep', '-fl', f'WebDriverAgent.*{device_id}|tidevice.*{device_id}.*wdaproxy'],
                text=True,
                stderr=subprocess.STDOUT
            )
            if remaining:
                logger.warning(f"[WDA] 清理后仍存在进程:\n{remaining}")
            else:
                logger.info(f"[WDA] 设备 {device_id} 的进程已清理完成")


        except subprocess.CalledProcessError:
            # pgrep 找不到进程时会返回错误，这是正常的
            logger.info(f"[WDA] 设备 {device_id} 所有进程已清理完成")
        except Exception as e:
            logger.warning(f"[WDA] 清理设备 {device_id} 进程时出错: {e}")

        port = get_device_specific_port(device_id)
        logger.info(f'find available port: {port}')

        # 获取 iOS 版本
        ios_version = self.get_ios_version(device_id)
        major_version = int(ios_version.split('.')[0]) if ios_version else 0

        if major_version >= 17:
            # iOS 17+ 使用 go-ios
            logger.info(f"[WDA] 检测到 iOS {ios_version}，使用 go-ios 启动 WDA")
            try:
                # 1. 检查 tunnel 状态
                self.check_tunnel_status()

                # 2. 启动 WDA
                wda_bundle_id = self.get_wda_bundle_id(device_id)
                logger.info(f"[WDA] 使用 go-ios 启动 WDA，bundle id: {wda_bundle_id}")

                start_wda = subprocess.Popen([
                    'ios', 'runwda',
                    '--bundleid', wda_bundle_id,
                    '--testrunnerbundleid', wda_bundle_id,
                    '--xctestconfig', 'WebDriverAgentRunner.xctest',
                    '--udid', device_id
                ], stdout=subprocess.PIPE)



            except Exception as e:
                logger.error(f"[WDA] go-ios 启动失败: {e}")
                raise
        else:
            # iOS 16 及以下使用 tidevice
            logger.info(f"[WDA] 检测到 iOS {ios_version}，使用 tidevice 启动 WDA")
            start_wda = subprocess.Popen([
                sys.executable, '-m', 'tidevice', 
                '-u', device_id, 'wdaproxy',
                '-B', self.get_wda_bundle_id(device_id),
                '--port', str(port)
            ], stdout=subprocess.PIPE)

        logger.info("[WDA] 等待 WDA 启动中...")
        time.sleep(10)  # 初步等待，让 Runner 和设备握手

        # 多次检查 WDA 是否真的就绪
        check_retry = 3
        for i in range(check_retry):
            try:
                client = wda.USBClient(device_id, wda_bundle_id=self.get_wda_bundle_id(device_id))
                # 调用简单接口验证是否可用
                _ = client.status()    # 等价 /status
                _ = client.locked()    # 等价 /wda/locked


                logger.info(f"[WDA] 多次检查成功, 第 {i+1}/{check_retry} 次就绪")
                client.close()  # 检查完关掉
                break          # 整个循环结束
            except Exception as e:
                logger.warning(
                    f"[WDA] 第 {i+1}/{check_retry} 次检查失败: {e}"
                )
                if i < check_retry - 1:
                    time.sleep(5)  # 冷静期后再试
                else:
                    logger.error("[WDA] 多次检查后依然不可用，后面测试可能失败")

        yield start_wda

        if start_wda:
            start_wda.terminate()
            logger.info(f'[WDA]测试结束，终止设备 {device_id} 的 WDA 进程')

    @pytest.fixture(scope='module', autouse=True)
    def handle_package(self, local_package, device_id, ios_bundle):
        self.uninstall(device_id, ios_bundle)
        self.install(device_id, local_package)
        yield
        self.uninstall(device_id, ios_bundle)



    def _screenshot(self, client, package, test_round, device_id):
        if test_round < 0:
            file_name = f'screenshot_{device_id}_PRE_TEST_round_{test_round}.png'
        elif test_round % 10 == 0:
            file_name = f'screenshot_{device_id}_test_round_{test_round}.png'
        else:
            return
        try:
            client.screenshot(f'{result_path()}/{file_name}')
        except Exception as e:
            logger.error(e, exc_info=True)

    def _run(self, device_id, ios_bundle, wait_for_start, wait_for_close, test_round, package, custom_env=None):
        client = None
        for i in range(0, 3):
            try:
                # 1. 初始化 USBClient
                client = wda.USBClient(device_id, wda_bundle_id=self.get_wda_bundle_id(device_id))

                # 2. 额外检查 /status
                for _ in range(3):
                    try:
                        client.status()
                        logger.info("WDA client.status() 成功！")
                        break
                    except Exception as e:
                        logger.warning(f"WDA尚未完全就绪，等待后再次检查: {e}")
                        time.sleep(3)
                break
            except Exception as e:
                logger.error(f"wda 启动失败出现{i+1}次, 等待{wait_for_start}秒后重试 {e}")
                time.sleep(wait_for_start)

        if client is None:
            send_message_to_admin(device_id,'wda启动失败')
            gl.add_exception("device_offline", "wda启动失败，client is None 退出测试")

        # 使用自定义环境变量或默认环境变量
        env = custom_env if custom_env is not None else IOS_MEITUAN_ENV
        if custom_env is not None:
            logger.info(f"使用自定义环境变量: {env}")
        
        time.sleep(wait_for_start)
        client.app_launch(ios_bundle, environment=env)
        client.alert.DEFAULT_ACCEPT_BUTTONS.extend(['允许跟踪', '更改为始终允许', '始终允许', '稍后提醒我', '允许'])
        logger.info('=====处理弹窗=====')
        with client.alert.watch_and_click(interval=2.0):
            if test_round < 0:
                try:
                    client(text='同意').click_exists(timeout=5.0)  
                    client(text='快速开启定位').click_exists(timeout=5.0)  
                    client(text='允许').click_exists(timeout=5.0)
                    client(text='开启').click_exists(timeout=5.0)
                    client(text='使用App时允许').click_exists(timeout=5.0) 
                except Exception as e:
                    logger.error(f"点击按钮失败: {str(e)}")
            time.sleep(wait_for_close)
        self._screenshot(client, package, test_round, device_id)
        time.sleep(1)
        client.app_terminate(ios_bundle)
        client.close()

    @pytest.fixture(scope='module')
    def pre_test(self, package, ios_bundle, device_id):
        for i in range(-3, 0):
            self._run(device_id, ios_bundle, 5, 10, i, package)
            logger.info(f'pre test round: {i}')
            
        # 第四次预热测试，添加env_urlScheme参数
        # 创建一个新的环境变量字典，包含原始IOS_MEITUAN_ENV的所有键值对，再添加新参数
        enhanced_env = IOS_MEITUAN_ENV.copy()
        enhanced_env['env_urlScheme'] = 'imeituan://www.meituan.com/mapchannel?mapsource=puremap&pagetype=puremap'
        
        # 第四次运行，使用增强的环境变量
        logger.info('pre test round: -1 (additional with enhanced env)')
        logger.info(f'Enhanced environment with env_urlScheme: {enhanced_env}')
        
        # 使用修改后的_run方法并传入自定义环境变量
        self._run(device_id, ios_bundle, 5, 10, -1, package, custom_env=enhanced_env)

    @staticmethod
    def get_wda_bundle_id(device_id):
        """
        如果没有传入wda_bundle, 可以通过applist识别可能的bundle id
        """
        from constant import PYTHON_INTERPRETER
        import subprocess
        
        try:
            cmd = [PYTHON_INTERPRETER, '-m', 'tidevice']
            if device_id:
                cmd.extend(['-u', device_id])
            cmd.append('applist')
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                logger.error(f"获取应用列表失败: {result.stderr}")
                return WDA
                
            lines = result.stdout.split("\n")
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    re_match = re.match(r"(\S+)\s(.*)", line)
                except Exception as e:
                    logger.error(f"match line {line}, exception: {e}")
                if not re_match:
                    continue
                bundle, name = re_match.groups()
                if bundle == WDA:
                    return WDA
                if re.match(r"com\..*\.xctrunner", bundle):  # com.*.xctrunner
                    return bundle
                if name.find("WebDriverAgentRunner") >= 0:
                    return bundle
            return WDA
        except Exception as e:
            logger.error(f"获取WDA bundle ID失败: {e}")
            return WDA

    def stop_ios_log(self):
        self.logging_ios = False
        time.sleep(1)

    def start_ios_log(self, device_id, log_file_name):
        p = Thread(target=self.listen_ios_log, args=(device_id, log_file_name))
        p.start()
        self.log_thread = p

    def listen_ios_log(self, udid, logFile):
        self.logging_ios = True
        self.IS_JS_ERROR = False
        um = Usbmux()
        device = Device(usbmux=um, udid=udid)
        logger.info("init usbmux and device ok")

        # 监听日志，重试 4 次
        retryTimes = 0
        socket = None
        serviceStartError = None
        while socket is None and retryTimes < 5:
            try:
                retryTimes += 1
                socket = device.start_service("com.apple.syslog_relay")
                logger.info(f"handshake ok: com.apple.syslog_relay")
            except Exception as e:
                logger.warning(f"handshake error: com.apple.syslog_relay")
                serviceStartError = e
                time.sleep(1)
        if socket is None:
            logger.error('listen log failed')
            raise serviceStartError
        # 创建文件
        try:
            file = open(logFile, 'ab')
            logger.info(f"create file ok: {logFile}")
        except:
            logger.error(f'open file {logFile} failed')
            raise
        else:
            with file:
                try:
                    while True:
                        # 如果已经被标记为结束了，就关闭连接，flush cache
                        if not self.logging_ios:
                            socket.close()
                            file.flush()
                            return
                        recvedBytes = socket.psock.recv()
                        if recvedBytes == 0 or recvedBytes == b'':
                            file.write(b"----------get device syslog EOF------\n")
                            logger.warning("----------get device syslog EOF------")
                            socket = device.start_service("com.apple.syslog_relay")
                            continue
                        try:
                            line_str = recvedBytes.decode('utf-8')
                        except:
                            logger.warning("decode ios log failed")
                        if "msc.js.error.count, value: 1".strip() in line_str.strip():
                            self.IS_JS_ERROR = True
                        file.write(recvedBytes)
                except (BrokenPipeError, IOError) as e:
                    logger.error("----------get device syslog ERROR------")

    def test_msc_start_up(self, package, test_count, sleep_time, msc_bundle_url, device_id,
                          case_name, desc, container_url, group):
        logger.info(f"test_msc_start_up: {package}, {test_count}, {sleep_time}, {msc_bundle_url}, {device_id}, {case_name}, {desc}, {container_url}, {group}")
        try:
            pre_hot_url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?operationList=saveResponse,transfer&transferUrl=" + urllib.parse.quote(
                msc_bundle_url)
            pre_launch_url_dic = {
                "test_pre_hot_start_warn": pre_hot_url,
                "test_cold_start": 'imeituan://www.meituan.com/mscPerfTestEnvConfig',
                "test_pre_hot_start": 'imeituan://www.meituan.com/mscPerfTestEnvConfig',
                "test_native_start": 'imeituan://www.meituan.com/mscPerfTestEnvConfig'
            }
            pre_launch_url = pre_launch_url_dic[case_name] if case_name in pre_launch_url_dic.keys() else None
            logger.info(f"预启动环境准备链接 {pre_launch_url}")
            pre_launch_case_dict = {
                'test_native_start': "test_native_env_config"
            }
            pre_launch_case = pre_launch_case_dict[
                case_name] if case_name in pre_launch_case_dict.keys() else "test_env_config"
            the_revised_dict = get_json_data("ios", msc_bundle_url, device_id, pre_launch_url, desc, container_url)
            the_revised_dict["device_id"] = device_id
            write_json_data("ios", the_revised_dict)
            args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
            message_receivers = args_info["message_receivers"]
            mk_new_file()
            tags = {}
            tags["device"] = device_id
            time_manager = TimeManager()
        except Exception as e:
            logger.error(f"准备预启动环境报错 {e}", exc_info=True)
            gl.add_exception("pre_test_env_fail", "准备预启动环境报错")
        fail_count = 0
        # 根据传参，如果有传预启动 url，则执行
        try:
            if pre_launch_url is not None:
                the_revised_dict["group"] = "pre_launch"
                the_revised_dict["round"] = -1
                write_json_data("ios", the_revised_dict)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} {PYTHON_INTERPRETER} mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case {pre_launch_case} -c perf_ios_config.json -g")
                get_current_test_log(IOS_PLATFORM, PRE_LAUNCH_GROUP, -1, case_name)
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
                write_json_data("ios", the_revised_dict)
                full_log_path = f"{get_result_path()}/full_log_{i}.log"
                self.start_ios_log(device_id, full_log_path)
                # 性能测试开始
                begin_time = int(round(time.time() * 1000))
                time.sleep(sleep_time)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} {PYTHON_INTERPRETER} mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case {case_name} -c perf_ios_config.json -g")
                # 性能测试结束
                self.stop_ios_log()
                if not self.IS_JS_ERROR:
                    os.remove(full_log_path)
                else:
                    try:
                        res = subprocess.getoutput(f"cat {full_log_path} | unvis")
                        rewrite_file(full_log_path, res)
                    except Exception as e:
                        logger.warning(f"unvis log error {e}")
                end_time = int(round(time.time() * 1000))
                duration = end_time - begin_time
                monitor.report_duration("execute_time", duration=duration)
                time_manager.add_execute_time(duration)
                logger.info(f'第{i}轮测试完成')
                get_current_test_log(IOS_PLATFORM, group, i, case_name)
                test_log_data = loadJsonFromFile(get_result_path() + "/fp_fsp_result.json", [])
                if not test_log_data:
                    logger.error(f"第{i}轮测试数据为空，可能是测试框架启动失败")
                    current_round_data = {
                        "success": False,
                        "error_type": "framework_startup_failed",
                        "round": i
                    }
                else:
                    current_round_data = test_log_data[-1]
                if self.IS_JS_ERROR:
                    pass
                    # current_round_data["success"] = False
                    # current_round_data["error_type"] = "js_error"
                    # gl.add_exception("fatal_fail", "执行case中出现fatal异常")
                if cmd_result != 0:
                    current_round_data["success"] = False
                    current_round_data["error_type"] = "mpium_fail"
                    gl.add_exception("fatal_fail", "mpium执行case异常")
                deal_trace_log(IOS_PLATFORM, group, current_round_data)
                report_every_round_data(current_round_data, device_id)
                dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
                if current_round_data["success"] is False:
                    fail_count = fail_count + 1
                    group_desc = "对照组" if group == BASE_GROUP else "实验组"
                    error_type = current_round_data["error_type"] if "error_type" in current_round_data else "Unknown"
                    message_receivers = message_receivers if isinstance(message_receivers, list) else message_receivers.strip().split(',')
                    send_message(message_receivers,
                                 f'MSC 性能测试{group_desc}第{i}次执行失败❗️，已累计失败{fail_count}次，任务描述：{desc}，移动设备：{the_revised_dict["device_desc"]}。'
                                 f'[日志信息|{args_info["build_url"] + "console"}]'
                                 f'，错误类型：{error_type}')
        except Exception as e:
            logger.error(f"页面加载耗时用例执行异常 {e}", exc_info=True)
        finally:
            rename_result_file(group)
            gl.should_throw_exception()

    def get_ios_version(self, device_id):
        """获取 iOS 设备版本号"""
        try:
            result = subprocess.run(
                ["ideviceinfo", "-u", device_id, "-k", "ProductVersion"],
                capture_output=True,
                text=True,
                check=True
            )
            version = result.stdout.strip()
            logger.info(f"设备 {device_id} 的 iOS 版本: {version}")
            return version
        except Exception as e:
            logger.error(f"获取 iOS 版本失败: {e}")
            return None

    def check_tunnel_status(self):
        """检查 tunnel 状态，不自动启动"""
        try:
            tunnel_check = subprocess.run(
                ['ios', 'tunnel', 'ls'],
                capture_output=True,
                text=True
            )
            if "not running" in tunnel_check.stderr:
                logger.error("[WDA] iOS tunnel 未运行，请确保已启动 tunnel 服务")
                raise Exception("Tunnel service not running")
            else:
                logger.info("[WDA] iOS tunnel 正常运行")
                return True
        except Exception as e:
            logger.error(f"[WDA] tunnel 状态检查失败: {e}")
            raise