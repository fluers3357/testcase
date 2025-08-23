#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import logging
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from collections import defaultdict
from urllib import parse
import mpium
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
from case.common_func import rename_result_file, mk_new_file, get_current_test_log, get_result_path
from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH
import monitor
from case.common_func import *
from util.process_phase_data import *
from env_config import *
import time
import gl
from util.nano_api import NanoAPI

class TestHarmonyStartup(BaseStartup):

    '''
        鸿蒙方向性能消息推送
    '''
    def resultMessage(self,filepath,group,message_receivers):
        message_receivers =  message_receivers if isinstance(message_receivers, list) else message_receivers.strip().split(',')
        fp_summary,ffp_summary = self.data_analysis(filepath)
        group_message = "对照组数据：" if group == BASE_GROUP else "实验组数据："
        if fp_summary['avg'] and ffp_summary['avg'] :
            message = f"{group_message}{list(fp_summary.keys())[0]}场景，FP平均值为:{fp_summary['avg'][0]},FFP平均值为:{ffp_summary['avg'][0]}，" \
                    f"FP每轮测试值记录:{fp_summary[list(fp_summary.keys())[0]]},FFP每轮测试值记录:{ffp_summary[list(ffp_summary.keys())[0]]}"
            print(message)
            send_message(message_receivers,message)
        else:
            if not fp_summary['avg'] and not ffp_summary['avg']:
                message = f"{group_message}FP/FFP平均值获取失败,未打开小程序页面，请查看链接是否正常、测试机是否正常、测试包是否正常"
                send_message(message_receivers, message)
            else:
                if not fp_summary['avg']:
                    messageFP = f"{group_message}FP平均值获取失败,请查看链接是否正常、测试机是否正常、测试包是否正常，"
                    msssageFFP = f"FFP平均值为:{ffp_summary['avg'][0]}，FFP每轮测试值记录:{ffp_summary[list(ffp_summary.keys())[0]]}"
                    scene = list(ffp_summary.keys())[0]
                else:
                    messageFFP = f"{group_message}FFP平均值获取失败,请查看链接是否正常、测试机是否正常"
                    msssageFP = f"FP平均值为:{fp_summary['avg'][0]}，FP每轮测试值记录:{fp_summary[list(fp_summary.keys())[0]]},"
                    scene = list(fp_summary.keys())[0]
                message =f"{group_message}{scene}场景，" + messageFP + msssageFFP
                send_message(message_receivers, message)



    '''
        鸿蒙方向性能打点分析
    '''
    def data_analysis(self,filepath):
        with open(filepath, 'r') as file:
            content = json.load(file)
        print(content)
        fp_summary = defaultdict(list)
        ffp_summary = defaultdict(list)
        # 去掉首个测试数据（目前判断和后面数据基本一致，待持续观察）
        for index, i in enumerate(content):
            if index == 0:
                continue
            if i["case"] != "test_env_config":
                if i["case"] != "test_env_config":
                    if i['FP'] != None and i['in_data_rate']:
                        fp_summary[i['scene']].append(i['FP'])
                    if i['FFP'] != None and i['in_data_rate']:
                        ffp_summary[i['scene']].append(i['FFP'])
        # for i in content:
        #     if i["case"] != "test_env_config":
        #         if i['FP'] != None and i['in_data_rate']:
        #             fp_summary[i['scene']].append(i['FP'])
        #         if i['FFP'] != None and i['in_data_rate']:
        #            ffp_summary[i['scene']].append(i['FFP'])
        fp_summary['avg'] = [round(sum(v) / len(v), 2) for v in fp_summary.values()]
        ffp_summary['avg'] = [round(sum(v) / len(v), 2) for v in ffp_summary.values()]

        return fp_summary,ffp_summary


    '''
        删除设备历史的性能文件
    '''
    def delete_log_file(self, filepath=None,deviceid=None):
        if filepath is not None:
            path = filepath
        else:
            path = "/data/app/el2/100/base/com.sankuai.hmeituan/temp/cips/common/msc_log/assets"
        result = os.system(f'hdc  -t {deviceid} shell rm -rf '+path)
        logging.info('删除日志文件结果：' + str(result))

    '''
        将性能打点数据从设备获取到本地
    '''
    def recevice_log_harmony(self, i=None, filepath=None, deviceid=None, group=None):
        # 最大重试次数
        MAX_RETRIES = 3
        
        if filepath is not None:
            path = filepath
        else:
            path = "/data/app/el2/100/base/com.sankuai.hmeituan/temp/cips/common/msc_log/assets/"
        
        # 创建日志目录
        full_log_path = f"{get_result_path()}/logs/{group}"
        os.makedirs(full_log_path, exist_ok=True)
        target_file = f"{full_log_path}/full_log_%02d.log" % i
        
        # 重试获取日志文件
        for retry in range(MAX_RETRIES):
            try:
                # 获取日志文件名
                command = f"hdc -t {deviceid} shell ls -lt {path} | awk 'NR==2{{print $NF}}' | tr -d '\r\n'"
                result = os.popen(command).read().strip()
                logger.info(f'第{retry+1}次尝试获取日志文件名：{result}')
                
                # 如果文件名为空，等待一下再重试
                if not result:
                    if retry < MAX_RETRIES - 1:
                        logger.warning(f"未获取到日志文件名，等待3秒后重试...")
                        time.sleep(3)
                        continue
                    else:
                        # 最后一次重试仍然失败
                        logger.error("多次尝试后仍未获取到日志文件名，创建空日志文件")
                        # 创建一个空的日志文件，以便后续处理
                        with open(target_file, 'w') as f:
                            f.write("# 无法获取设备日志文件\n")
                        return True  # 表示有错误
                
                # 构建完整的文件路径
                path_all = path + result
                
                # 执行文件接收命令
                commond2 = f"hdc -t {deviceid} file recv {path_all} {target_file}"
                cmd_result = os.system(commond2)
                logger.info(f"文件接收命令结果: {cmd_result}")
                
                # 验证文件是否成功接收
                if cmd_result == 0 and os.path.isfile(target_file) and os.path.getsize(target_file) > 0:
                    logger.info(f"成功接收日志文件到 {target_file}")
                    return False  # 成功，无错误
                else:
                    if retry < MAX_RETRIES - 1:
                        logger.warning(f"日志文件接收失败或文件为空，等待3秒后重试...")
                        time.sleep(3)
                    else:
                        # 最后一次重试仍然失败
                        logger.error("多次尝试后仍未成功接收日志文件")
                        # 确保文件存在，即使是空文件
                        if not os.path.exists(target_file):
                            with open(target_file, 'w') as f:
                                f.write("# 文件接收失败\n")
                        return True  # 表示有错误
            
            except Exception as e:
                # 捕获所有异常，确保脚本继续运行
                logger.error(f"接收日志文件时发生异常: {e}")
                if retry >= MAX_RETRIES - 1:
                    # 最后一次尝试仍然失败，创建空文件
                    with open(target_file, 'w') as f:
                        f.write(f"# 异常: {str(e)}\n")
                    return True  # 表示有错误
                time.sleep(3)  # 等待后重试
        
        # 如果执行到这里，说明所有重试都失败了
        return True  # 表示有错误

    '''
        将鸿蒙设备执行完成后的性能打点日志过滤，提取FFP、FP指标
    '''
    def analysis_log(self, filepath=None):
        pattern_FFP = r"\[MSC-I-perf\].*\"name\":\"FFP\".*"
        pattern_FP = r"\[MSC-I-perf\].*\"name\":\"FP\".*"

        if filepath is None:
            logger.error("日志文件路径为空")
            return None, None
            
        try:
            # 确保文件存在且可读
            if not os.path.exists(filepath):
                logger.error(f"日志文件不存在: {filepath}")
                return None, None
                
            if os.path.isdir(filepath):
                logger.error(f"指定的路径是目录而不是文件: {filepath}")
                return None, None
                
            # 检查文件大小
            if os.path.getsize(filepath) == 0:
                logger.error(f"日志文件为空: {filepath}")
                return None, None
                
            # 分析日志文件
            FP = self.analysis_pattern(pattern_FP, filepath)
            FFP = self.analysis_pattern(pattern_FFP, filepath)
            
            logger.info(f"FP:{FP}, FFP:{FFP}")
            return FP, FFP
            
        except Exception as e:
            logger.error(f"分析日志文件时发生异常: {e}")
            return None, None

    '''
        获取性能数据具体数值
    '''
    def analysis_pattern(self, pattern, filepath):
        if filepath is not None:
            path = filepath
            with open(path, 'r') as file:
                content = file.read()
            dur_match = re.findall(pattern, content)
            print(dur_match)
            if dur_match != []:
                log = json.loads(dur_match[-1].split("]")[1])
                dur_value = log.get('dur')
                print("dur:", dur_value)
                return dur_value
            else:
                return None
        return None

    def verify_app_installed(self, device_id, appPackage_Harmony, max_retries=3):
        """验证应用是否安装成功
        
        Args:
            device_id: 设备ID
            appPackage_Harmony: 应用包名
            max_retries: 最大重试次数
            
        Returns:
            bool: 安装成功返回True,否则返回False
        """
        for attempt in range(max_retries):
            try:
                # 查询已安装应用列表
                result = subprocess.check_output(
                    f'hdc -t {device_id} shell bm dump -n {appPackage_Harmony}', 
                    shell=True
                ).decode()
                
                if appPackage_Harmony in result:
                    logger.info(f"应用 {appPackage_Harmony} 已成功安装")
                    return True
                    
                logger.warning(f"第 {attempt + 1} 次验证: 未找到应用 {appPackage_Harmony}")
                time.sleep(2)
                
            except subprocess.CalledProcessError as e:
                logger.error(f"验证安装状态失败: {e}")
                time.sleep(2)
                
        logger.error(f"应用 {appPackage_Harmony} 安装验证失败")
        return False

    @pytest.fixture(scope='module', autouse=True)
    def pre_test(self, local_package, appPackage_Harmony, device_id):
        """安装应用前置步骤"""
        MAX_INSTALL_RETRIES = 3
        
        # 先卸载已有应用
        result_uninstall = os.system(f'hdc -t {device_id} uninstall {appPackage_Harmony}')
        if result_uninstall != 0:
            logger.warning(f'卸载应用失败: {appPackage_Harmony}')
        else:
            logger.info(f'卸载应用成功: {appPackage_Harmony}')
        
        # 重试安装
        for attempt in range(MAX_INSTALL_RETRIES):
            logger.info(f"开始第 {attempt + 1} 次安装尝试")
            try:
                result_install = os.system(f'hdc -t {device_id} install {local_package}')
                
                if result_install == 0 and self.verify_app_installed(device_id, appPackage_Harmony):
                    logger.info(f'应用安装成功: {appPackage_Harmony}')
                    return
                
                logger.warning(f"第 {attempt + 1} 次安装失败,等待重试...")
                time.sleep(3)
                
            except Exception as e:
                logger.error(f"安装过程发生异常: {e}")
                
        # 所有重试都失败
        error_msg = f"应用安装失败,已重试 {MAX_INSTALL_RETRIES} 次: {appPackage_Harmony}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)

    def start_full_log(self, log_cmd):
        obj = subprocess.Popen(log_cmd, bufsize=0, shell=True,
                            stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.log_process = obj
        time.sleep(1)

    def stop_full_log(self, log_path):
        re1 = r"key='msc.js.error.count'(.*?)value=1.0"
        re2 = "FATAL EXCEPTION"
        re3 = "[\d\s.:-]+\s+E\s+(.*)"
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

    '''
        判断url中是否存在mockId=123,mockUserId=123,mockGroupId=123中的任意一种，如果存在说明需要开启mock request功能
    '''
    @staticmethod
    def initEnableMockRequest(pre_launch_url, msc_bundle_url):
        mock_request_param_key = ['mockId', 'mockUserId', 'mockGroupId']
        # 解析 URL
        url_obj = parse.urlparse(msc_bundle_url)
        query_params = parse.parse_qs(url_obj.query)
        # 检查和获取 mock 参数
        mock_data = {}
        for mock_param_key in mock_request_param_key:
            if mock_param_key in query_params:
                mock_data[mock_param_key] = query_params[mock_param_key][0]
        # mock_data有值说明传入参数中有mock字段
        if mock_data:
            # 如果是空，说明不需要业务预热，直接等于msc_bundle_url
            if pre_launch_url is None:
                pre_launch_url = msc_bundle_url
            # 如果不是空，说明之前已经拼接上了 preloadBiz=true 字段，需要拼接上mock_data字段
            else:
                pre_launch_url_obj = parse.urlparse(pre_launch_url)
                pre_launch_query_params = parse.parse_qs(pre_launch_url_obj.query)
                # 将 mock_data 中的键值对添加到 pre_launch_query_params 中
                for key, value in mock_data.items():
                    pre_launch_query_params[key] = [value]
                # 构建新的查询字符串
                new_query_param_string = parse.urlencode(pre_launch_query_params, doseq=True)
                # 拼接新的 pre_launch_url
                pre_launch_url = f"{pre_launch_url_obj.scheme}://{pre_launch_url_obj.netloc}{pre_launch_url_obj.path}?{new_query_param_string}"
                if pre_launch_url_obj.fragment:
                    pre_launch_url += f"#{pre_launch_url_obj.fragment}"
        return pre_launch_url

    @staticmethod
    def init_device_log(device_id):
        commands = [
            f'hdc -t {device_id} shell clear Device Log',
            f'hdc -t {device_id} shell hilog -Q pidoff',
            f'hdc -t {device_id} shell hilog -G 16M',
        ]

        for command in commands:
            os.system(command)
    '''
        主要执行方法，接收参数后执行场景case
    '''
    def test_msc_start_up(self, package, test_count, sleep_time, msc_bundle_url, device_id, case_name, desc,
                          is_timer_mode, container_url, group):
        try:
            self.delete_log_file(deviceid=device_id)
            time.sleep(2)
            # 清除之前日志缓存，增加日志缓存
            self.init_device_log(device_id)
            # 刚开始直接替换掉，所有处理都在中间页做
            msc_bundle_url = msc_bundle_url.replace("imeituan://www.meituan.com/msc", "imeituan://www.meituan.com/msc/profiler", 1)
            app_id = get_target_query(msc_bundle_url, APP_ID_PARAM, '')
            def test_cold_start_pre_launch(url):
                '''冷启动'''
                # 冷启，禁用所有的预热逻辑
                return f'imeituan://www.meituan.com/msc/debug?preloadSpecificBase=true'

            def test_business_pre_hot_start_pre_launch(url):
                '''业务预热'''
                if 'preloadBiz=true' not in url:
                    url += '&preloadBiz=true'
                # 在业务白名单中增加本次测试的目标小程序
                return url

            def test_cache_render_command_start_pre_launch():
                '''业务预热'''
                # 在业务白名单中增加本次测试的目标小程序
                return f'imeituan://www.meituan.com/msc/debug?msc_perf_test=true&msc_render_cache_mode=true'

            pre_launch_url_action_dict = {
                'test_business_pre_hot_start': test_business_pre_hot_start_pre_launch,
                'test_cold_start': test_cold_start_pre_launch,
                'test_preload_shop_cold_start': test_cold_start_pre_launch,
                'test_cache_render_command_start': test_cache_render_command_start_pre_launch,
            }
            # 开启预热相关功能
            pre_launch_url = pre_launch_url_action_dict[
                case_name](msc_bundle_url) if case_name in pre_launch_url_action_dict else None
            # 开启mockRequest功能
            pre_launch_url = self.initEnableMockRequest(pre_launch_url, msc_bundle_url)
            print("pre_launch_url--------------------------------",pre_launch_url)
            # if not pre_launch_url:
            #     pre_launch_url = 'imeituan://www.meituan.com/msc/debug?preloadEngine=true'
            # elif pre_launch_url.endswith('&'):
            #     pre_launch_url += 'preloadEngine=true'
            # else:
            #     pre_launch_url += '&preloadEngine=true'
            # logger.info(f"pre_launch_url: {pre_launch_url}")
            pre_launch_case_dict = {
                'test_all_goods_cold_start': "test_all_goods_env_config",
                'test_all_goods_pre_hot_start': "test_all_goods_env_config"
            }
            # pre_launch_case = pre_launch_case_dict[
            #     case_name] if case_name in pre_launch_case_dict.keys() else "test_env_config"

            the_revised_dict = get_json_data("harmony", msc_bundle_url, device_id, pre_launch_url, desc, container_url)
            the_revised_dict["device_id"] = device_id
            use_mtwebview = get_target_query(msc_bundle_url, USE_MTWEBVIEW_PARAM, '')
            the_revised_dict["use_mtwebview"] = use_mtwebview
            write_json_data("harmony", the_revised_dict)
            args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
            message_receivers = args_info["message_receivers"]
            mk_new_file()
            tags = {}
            tags["device"] = deviceTypeForId(device_id)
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
            pre_launch_case_dict = {
                'test_all_goods_cold_start': "test_all_goods_env_config",
                'test_all_goods_pre_hot_start': "test_all_goods_env_config"
            }
            pre_launch_case = pre_launch_case_dict[
            case_name] if case_name in pre_launch_case_dict.keys() else "test_env_config"
            # 提交前恢复注释
            # cmd_result = os.system(
            #     f"PYTHONPATH={MPIUM_MODULE_PATH} python3 mpium/mpium/framework/loader.py  -m MSCTest.Performance.startupHarmony --case {pre_launch_case} -c perf_harmony_config.json -g")

            cmd_result = os.system(
                f"mpiumtest -m MSCTest.Performance.startupHarmony --case {pre_launch_case} -c perf_harmony_config.json -g")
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
                print(the_revised_dict)
                write_json_data("harmony", the_revised_dict)
                if is_timer_mode:
                    config = get_json_data2("harmony")
                    config[ENABLE_TIMER_MODE_KEY] = True
                    write_json_data("harmony", config)
                full_log_path = f"{get_result_path()}/logs/{group}/full_log_%02d.log" % i
                self.delete_log_file(deviceid=device_id)
                # 性能测试开始
                begin_time = int(round(time.time() * 1000))
                time.sleep(sleep_time)
                # 提交前恢复注释
                cmd_result = os.system(
                    f"PYTHONPATH={MPIUM_MODULE_PATH} ./python3Env/bin/python mpium/mpium/framework/loader.py -m MSCTest.Performance.startupHarmony --case {case_name} -c perf_harmony_config.json -g")
                # cmd_result = os.system(
                #     f"mpiumtest -m MSCTest.Performance.startupHarmony --case {case_name} -c perf_harmony_config.json -g")

                is_fatal = self.recevice_log_harmony(i=i,deviceid=device_id,group=group)

                if is_fatal:
                    os.remove(full_log_path)
                logger.info(f"第{i}轮is_fatal状态{is_fatal}")
                # 性能测试结束
                if is_timer_mode:
                    # 恢复配置文件，因为这个文件会被后面的测试复用
                    config = get_json_data2("harmony")
                    del (config[ENABLE_TIMER_MODE_KEY])
                    write_json_data("harmony", config)
                end_time = int(round(time.time() * 1000))
                duration = end_time - begin_time
                logger.info(f'第{i}轮测试完成')
                get_current_test_log(HARMONY_PLATFORM, group, i, case_name)
                logger.info(get_result_path())
                time.sleep(5)
                try:
                    FP, FFP = self.analysis_log(full_log_path)
                except Exception as e:
                    logger.error(f"分析日志文件时出现未捕获的异常: {e}")
                    FP, FFP = None, None
                test_log_data = loadJsonFromFile(get_result_path() + "/fp_fsp_result.json", [])
                if test_log_data and len(test_log_data) > 0:
                    current_round_data = test_log_data[-1]
                    current_round_data["FP"] = FP
                    current_round_data["FFP"] = FFP
                    current_round_data["appId"] = app_id
                    
                    # 处理错误情况
                    if is_fatal or FP is None or FFP is None:
                        current_round_data["success"] = False
                        
                        if is_fatal:
                            current_round_data["error_type"] = "fatal_exception"
                            error_message = "无法获取或接收日志文件"
                        elif FP is None and FFP is None:
                            current_round_data["error_type"] = "page_exception"
                            error_message = "MSC Page Not Open"
                        else:
                            current_round_data["error_type"] = "partial_metrics_missing"
                            error_message = "部分性能指标缺失"
                            
                        current_round_data['error_detail'] = {
                            'type': current_round_data["error_type"],
                            'message': error_message,
                            'stack': [error_message]
                        }
                        
                    # 保存数据
                    deal_trace_log(HARMONY_PLATFORM, group, current_round_data)
                    report_every_round_data(current_round_data, device_id)
                    dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
                    
                    # 报告测试状态
                    tags["os"] = "harmony"
                    tags["case_name"] = case_name
                    tags["status"] = "success" if current_round_data["success"] else "fail"
                    monitor.report_data_rate(tags,"harmony")
                    monitor.report_duration("execute_time", duration=duration)
                    time_manager.add_execute_time(duration)
                else:
                    logger.error("未找到当前轮次的测试数据记录")
                if current_round_data["success"] is False:
                    fail_count = fail_count + 1
                    group_desc = "对照组" if group == BASE_GROUP else "实验组"
                    error_type = current_round_data["error_type"] if "error_type" in current_round_data else "Unknown"
                    message_receivers = message_receivers if isinstance(message_receivers, list) else message_receivers.strip().split(',')
                    send_message(message_receivers, f'MSC 性能测试{group_desc}第{i}次执行失败❗️，已累计失败{fail_count}次，任务描述：{desc}，移动设备：{the_revised_dict["device_desc"]}。'
                                                    f'[日志信息|{args_info["build_url"] + "console"}]'
                                                    f'，错误类型：{error_type}')
        except Exception as e:
            logger.error(f"执行测试过程中出现异常: {e}", exc_info=True)
        finally:

            path = rename_result_file_harmony(group)
            self.resultMessage(path,group,message_receivers)
            gl.should_throw_exception()