#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: cuimaiqin
"""
import os
import re
import subprocess
import time

import pexpect
import pytest
import wda

from case.base_startup import BaseStartup
from case.common_func import rename_result_file, mk_new_file, get_current_list_test_log, get_result_path, cal_result_list, cal_metrics_result, deal_list_trace_log, report_every_round_data,send_message_to_admin
from constant import *
from env_config import get_list_json_data, write_list_json_data
from util.helper import get_device_specific_port, result_path
from util.json_helper import loadJsonFromFile
from util.test_logger import logger
#from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH
#import monitor

import time
import gl
import json

class TestIOSStartup(BaseStartup):

    def uninstall(self, device_id, ios_bundle):
        logger.info(f"[WDA] 开始卸载应用，device_id: {device_id}, bundle: {ios_bundle}")
        try:
            uninstall = pexpect.spawn(f'ideviceinstaller -u {device_id} -U {ios_bundle}', timeout=300)
            uninstall.expect('Complete')
            logger.info(f"[WDA] 应用卸载完成: {ios_bundle}")
        except Exception as e:
            logger.error(f"卸载应用失败: {e}")
            send_message_to_admin(device_id, '卸载应用失败')
            gl.add_exception("device_offline", "测试设备掉线")
            raise


    def install(self, device_id, local_package):
        logger.info(f"[安装] 开始安装应用: {os.path.basename(local_package)}")
        try:
            install = pexpect.spawn(f'ios-deploy -i {device_id} -b {local_package}', timeout=300)
            install.expect('Installed package')
            logger.info(f'{local_package} installed successfully.')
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

        if major_version >= 18:
            # iOS 18+ 使用 go-ios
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
            # iOS 17 及以下使用 tidevice
            logger.info(f"[WDA] 检测到 iOS {ios_version}，使用 tidevice 启动 WDA")
            start_wda = subprocess.Popen([
                'tidevice', '-u', device_id, 'wdaproxy',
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
    def pre_test(self, handle_package, package, ios_bundle, device_id):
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
        cmd = "tidevice"
        if device_id:
            cmd += " -u %s" % device_id
        cmd += " applist"
        output = os.popen(cmd).read()
        lines = output.split("\n")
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

    def test_msc_list(self, pre_test, package, sleep_time, msc_bundle_url, device_id, case_name, desc, test_count, group):
        pre_launch_url_dic = {
        }
        pre_launch_url = pre_launch_url_dic[case_name] if case_name in pre_launch_url_dic.keys() else None
        logger.info(f"pre_launch_url {pre_launch_url}")
        the_revised_dict = get_list_json_data("ios", msc_bundle_url, device_id, pre_launch_url, -1) 
        the_revised_dict["group"] = group
        write_list_json_data("ios", the_revised_dict)
        mk_new_file()
        try:
            if pre_launch_url is not None:
                os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.startup --case test_env_config -c list_ios_config.json -g")
            if group == TEST_GROUP:
                os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case test_make_config -c list_ios_config.json -g")
                the_revised_dict = get_list_json_data("ios", msc_bundle_url, device_id, pre_launch_url, -1)
                # if "base_bundle_url" in the_revised_dict.keys():
                #     the_revised_dict = get_list_json_data("ios", the_revised_dict["base_bundle_url"], device_id, pre_launch_url, -1)
                #     write_list_json_data("ios", the_revised_dict)
                #     os.system(
                #     f"PYTHONPATH={MPIUM_MODULE_PATH} python3 mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case test_make_config -c list_ios_config.json -g")

            for i in range(test_count):
                the_revised_dict = get_list_json_data("ios", msc_bundle_url, device_id, pre_launch_url, i)
                the_revised_dict["group"] = group
                write_list_json_data("ios", the_revised_dict)
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.MSCList --case {case_name} -c list_ios_config.json -g")
                
                get_current_list_test_log(IOS_PLATFORM, group, i+1, case_name)
                # 注释掉trace日志生成，F指标生成日志过大，trace生成速度极慢，可以考虑本地执行脚本生成
                # deal_list_trace_log(IOS_PLATFORM, group, i+1)
                # report_every_round_data(current_round_data, device_id)
                
                fps, scrollHitchRatio,minFPS,status = self.deal_result_data(group, i+1)
                scrollHitchRatio = scrollHitchRatio * 1000
                # dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")

                # 处理 metrics_result.json  metrics_result保存的是当前轮次的测试结果->追加到metrics_all_result文件&删除metrics_result数据
                

                # 处理上报数据
                log_path = f"nanolog/{group}_{i+1}/run.log"
                screen_shot_path = f"images/{group}_{i+1}/teardown.png"
                logcat_path = f"logs/{group}_{i+1}/container_time.log"
                
                current_round_data = {
                    "screen_shot_path": screen_shot_path,
                    "logcat_path": logcat_path,
                    "log_path": log_path,
                    "FPS": fps,
                    "scrollHitchRatio": scrollHitchRatio,
                    "minFPS": minFPS,
                    "group": group,
                    "round": i+1,
                    "success": status=="success"
                }
                try:
                    report_every_round_data(current_round_data, device_id)
                except Exception as e:
                    logger.error(e, exc_info=True)


            # 所有轮次完成后，处理 all_result 文件生成最终结果
            # try:
            #     all_result_file = os.path.join(get_result_path(), f"metrics_all_result_{group}.json")
            #     target_file = os.path.join(get_result_path(), f"metrics_result_{group}.json")
                
            #     if os.path.exists(all_result_file):
            #         with open(all_result_file, 'r') as f:
            #             all_data = json.load(f)
                        
            #         processed_data = self.process_metrics_data(all_data) 
                    
            #         # 保存处理后的数据，使用 target_file 指定完整路径
            #         with open(target_file, 'w') as f:
            #             json.dump(processed_data, f, indent=4)
            #         logger.info(f"已完成所有数据处理，最终结果保存到 {target_file}")
                
            # except Exception as e:
            #     logger.error(f"处理最终结果文件失败: {e}")

            # 性能测试结束
            # cal_result_list()
            # cal_metrics_result(group)
        except Exception as e:
            logger.error(e, exc_info=True)
        finally:
            rename_result_file(group)
            gl.should_throw_exception()

    def deal_result_data(self, group, i):
        metrics_file = os.path.join(get_result_path(), "metrics_result.json")
        if not os.path.exists(metrics_file):
            return None, None
            
        # 读取当前的 metrics 数据
        with open(metrics_file, 'r') as f:
            metrics_data = json.load(f)
        
        # 为每个结果添加 round 字段
        for result in metrics_data:
            metrics_data[0]['round'] = i
            
        # 处理当前轮次数据，获取 fps 和 scrollHitchRatio，同时构建结果数据
        current_fps = 0
        current_scrollHitchRatio = 0
        processed_results = []
        # logger.info(f"metrics_data: {metrics_data}")
        # if len(metrics_data) > 0:
        #     logger.info(f"metrics_data[0]: {metrics_data[0]}")
        # 注意应该使用 metrics_data[0]['datas'] 而不是 metrics_data[0]
        # metrics_data 本身就是列表，直接遍历
        try:
            # 默认结果字典（兜底数据）
            result = {
                "scrollWallTime": 0,
                "frameCount": 0,
                "slowTimeRatio": 0,
                "scrollNormalFrameTime": 0,
                "frameCountNew": 0,
                "scrollHitchRatio": 0,
                "frameDurationAvg": 0,
                "criticalSlowTimeRatio": 0,
                "fps": 0,
                "normalFrameCostNanos": 16666667,
                "longestJankTime": 0,
                "minFPS": 0,
                "round": i,
                "FP": None,
                "status": "fail"
            }
            
            # 尝试获取并处理数据
            if metrics_data and len(metrics_data) > 0 and 'datas' in metrics_data[0]:
                for data in metrics_data[0]['datas']:
                    if data.get('type') == 'mobile.fps.scroll.avg.v2.n':
                        details = data.get('details', {})
                        # 更新结果字典中的值
                        result.update({
                            "frameCount": details.get('totalFrameCount', 0),
                            "slowTimeRatio": details.get('slowDownFrameRate', 0),
                            "frameCountNew": details.get('totalFrameCount', 0),
                            "scrollHitchRatio": details.get('scrollHitchRatio', 0),
                            "criticalSlowTimeRatio": details.get('criticalSlowDownFrameRate', 0),
                            "fps": details.get('fps', 0),
                            "longestJankTime": details.get('longestLostFrame', 0),
                            "minFPS": details.get('minFPS', 0),
                            "status": "success"
                        })
                        logger.info(f"第 {i} 轮数据处理完成 - fps: {result['fps']}, scrollHitchRatio: {result['scrollHitchRatio']}, minFPS:{result['minFPS']}")
                        break
                else:
                    # 如果没有找到匹配的数据类型
                    logger.warning(f"第 {i} 轮未找到 mobile.fps.scroll.avg.v2.n 类型的数据，使用默认值")
            else:
                # 如果metrics_data结构不符合预期
                logger.warning(f"第 {i} 轮metrics_data结构不符合预期，使用默认值")
        except Exception as e:
            # 捕获所有可能的异常，确保程序不会中断
            logger.error(f"处理第 {i} 轮数据时出错: {str(e)}")

        # 无论哪种情况，都添加结果到列表
        processed_results.append(result)
        
        if result['fps'] == 0:
            logger.warning(f"第 {i} 轮未找到有效的 fps 数据")
        
        try:
            # 保存处理后的数据
            target_file = os.path.join(get_result_path(), f"metrics_result_{group}.json")
            if os.path.exists(target_file):
                with open(target_file, 'r') as f:
                    existing_results = json.load(f)
                existing_results.extend(processed_results)
                processed_results = existing_results
                
            with open(target_file, 'w') as f:
                json.dump(processed_results, f, indent=4)
            logger.info(f"已保存第 {i} 轮处理结果到 {target_file}")
            
        except Exception as e:
            logger.error(f"处理结果文件失败: {e}")
            
        # 清空原始文件
        with open(metrics_file, 'w') as f:
            json.dump([], f)
            
        return result['fps'], result['scrollHitchRatio'],result['minFPS'],result['status']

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