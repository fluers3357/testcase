#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import sys
import os
import argparse
import glob
import json
import os.path
import shutil
import sys
import time
import pytest
from util.nano_api import NanoAPI
import re
from MSCTest.Performance.common_data import commonData
from MSCTest.Performance.generate_trace_file import generate_trace_file
from constant import *
import monitor
from util.dx_message import send_message
from util.helper import log_file_path, package_info, result_path, up
from util.http_client import HttpClient
from util.json_helper import dumpJsonToFile, loadJsonFromFile
from util.log_parser import Parser
from util.task_analysis import TaskAnalysis
from util.test_logger import logger
from case.common_func import *
from time_manager import TimeManager
from util.perf_api import PerfAPI
from constant import MPIUM_MODULE_PATH
from urllib.parse import *
from MSCTest.Performance.util import get_target_query
import gl

# 将mpium插入到搜索路径中
sys.path.insert(1, MPIUM_MODULE_PATH)

# 在文件顶部添加导入
from constant import PYTHON_INTERPRETER


def test_with_retry(params):
    ret = pytest.main(params)
    if ret != pytest.ExitCode.OK and len(gl.ERROR_TYPE) == 0:
        gl.add_exception("pytest_fail", f'test failed. pytest return: {ret}')
    return ret

def run_test(count, did, packages, enable_perfetto, sleep_time, trace_duration, case_name, test_demo_app, description, timer_mode, container_url, message_receivers, build_url):
    for i, (group, pack, bundle) in enumerate(packages):
        if i == 1 and not test_demo_app:
            logger.info("wait for 30 seconds after first package.")
            time.sleep(30)
        if pack.endswith('.apk'):
            args = ['-s', 'case/test_android_msc.py', '--test-count', count, '--case-name', case_name,
                    '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                    sleep_time, '--desc', description, '--container-url', container_url, '--group', group]
            if enable_perfetto.lower() == 'true':
                args.extend('--trace-duration', trace_duration, '--android-perfetto')
            if test_demo_app:
                args.append('--test-demo-app')
            if timer_mode:
                args.append('--timer-mode')
            ## 使用ADB重启设备
            # logger.info(f"正在重启设备 {did}...")
            # try:
            #     subprocess.run(['adb', '-s', did, 'reboot'], check=True)
                
            #     # 等待设备重启并上线
            #     logger.info("等待设备重启完成...")
            #     device_online = False
            #     max_wait_time = 300  # 最大等待时间，单位秒
            #     start_time = time.time()
                
            #     while not device_online and (time.time() - start_time) < max_wait_time:
            #         time.sleep(10)  # 每5秒检查一次
            #         try:
            #             # 检查设备是否在线
            #             result = subprocess.run(['adb', '-s', did, 'get-state'], 
            #                                    stdout=subprocess.PIPE, 
            #                                    stderr=subprocess.PIPE, 
            #                                    text=True, 
            #                                    check=False)
                        
            #             if "device" in result.stdout:
            #                 # 检查设备是否完全启动
            #                 boot_completed = subprocess.run(['adb', '-s', did, 'shell', 'getprop', 'sys.boot_completed'], 
            #                                               stdout=subprocess.PIPE, 
            #                                               stderr=subprocess.PIPE, 
            #                                               text=True, 
            #                                               check=False)
                            
            #                 if "1" in boot_completed.stdout:
            #                     logger.info(f"设备 {did} 已经重启完成并准备就绪")
            #                     device_online = True
                                
            #                     # 等待额外时间确保设备完全就绪
            #                     logger.info("等待额外30秒确保设备稳定...")
            #                     time.sleep(30)
            #                 else:
            #                     logger.info("设备已连接但未完全启动，继续等待...")
            #             else:
            #                 elapsed = int(time.time() - start_time)
            #                 logger.info(f"设备仍在重启中，已等待 {elapsed} 秒...")
            #         except Exception as e:
            #             logger.info(f"检查设备状态时出错: {e}")
                
            #     if not device_online:
            #         logger.error(f"设备 {did} 在 {max_wait_time} 秒内未能重启完成")
            #         raise Exception("设备重启超时")
                    
            # except Exception as e:
            #     logger.error(f"重启设备时出错: {e}")
            #     logger.info("请手动重启设备，然后按回车键继续...")
            #     input("按回车键继续...")
            
            # logger.info("继续执行测试...")
            test_with_retry(args)
        elif pack.endswith('.ipa'):
            test_with_retry(['-s', 'case/test_ios_msc.py', '--test-count', count, '--case-name', case_name,
                                '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                                sleep_time, '--desc', description, '--container-url', container_url, '--group', group, '--ios-beta'])
        elif pack.endswith('.hap'):
            args = ['-s', 'case/test_harmony_msc.py', '--test-count', count, '--case-name', case_name,
                    '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                    sleep_time, '--desc', description, '--container-url', container_url, '--group', group]
            test_with_retry(args)
        else:
            logger.error(f'{sys.argv} parameter invalid')
            gl.add_exception("parameter_error", "parameter invalid.")
        gl.should_throw_exception()

def analyze_trace(packages):
    os.chdir(result_path())
    txt_files = []
    for pack in packages:
        name = package_info(pack)["name"]
        txt = f'analyze_trace_result_{name}.txt'
        txt_files.append(txt)
        if os.path.exists(txt):
            os.system(f'java -jar ../met_per_analyzer/SystraceAssistant.jar --analyze {txt} > summary_{txt}.csv')
    if len(txt_files) == 2:
        os.system(
            f'java -jar ../met_per_analyzer/SystraceAssistant.jar --compare summary_{txt_files[0]}.csv summary_{txt_files[1]}.csv > trace_compare_result.csv')
    os.chdir('..')


def final_result(all_result_path):
    json_ret = []
    json_files = glob.glob(os.path.join(all_result_path, '*.json'))
    for f in json_files:
        j = json.load(open(f, 'r'))
        json_ret.append(j)
        logger.info(json.dumps(j))
    result_list = []
    csv = []
    images = []
    for r in json_ret:
        result_list.append(r['result'])
        csv.extend(r['csv'])
        images.extend(r['images'])
    ret = all(better(i) for i in result_list)
    result = 1 if ret else 8
    return result_list, result, images, csv

def better(ret):
    return ret < 0 or abs(ret) < TEST_THRESHOLD

def ensure_dirs():
    shutil.rmtree('result', ignore_errors=True)
    # 将报告文件拷贝到 result 目录中
    shutil.copytree('msc-report/build', 'result')

def get_argument(argv, key_name):
    """从参数字符串中解析JSON格式的参数"""
    arg_str = argv.split(key_name)[1]
    arg_json = json.loads(arg_str)
    logger.info(key_name)
    logger.info(arg_json)
    return arg_json


def parse_system_args():
    """解析系统调用的参数并转换为标准参数格式"""
    # 默认参数配置
    default_config = {
        # 固定的默认参数
        'message-receivers': 'it_nano@meituan.com',
        'sleep-time': '10',
        'enable-perfetto': 'false',
        'trace-duration': '5',
        'base-package-url': '',
        'test-demo-app': False,
        'disable-transfer-url': False,
        'timer-mode': False,
        'container-url': '',
        'extra-info': '',
        'branch': 'master',
        'task-type': 'normal',
        'scheduler-job-id': '',
        
        # 固定的MSC Bundle URL - 根据您的需求设置
        'test-msc-bundle-url': 'imeituan://www.meituan.com/msc?checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2Ffb145a0bfce4af761876c7d894b462d2.json&reload=true&targetPath=%2Fpages%2Forder%2Findex&appId=003f9bc374244937',
        'base-msc-bundle-url': 'imeituan://www.meituan.com/msc?checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2Ffb145a0bfce4af761876c7d894b462d2.json&reload=true&targetPath=%2Fpages%2Forder%2Findex&appId=003f9bc374244937',
        
        # 固定的Case Name - 根据您的需求设置
        'case-name': 'test_hot_start',
        
        # 固定的描述和构建URL模板
        'description': 'MSC性能测试',
        'build-url': 'http://localhost:8080/job/msc_performance_test/1/',
    }
    
    # 从系统参数中解析的变量
    parsed_params = {}
    
    logger.info("***********performance test start***********")
    logger.info("***********1. get params***********")
    
    for i in range(len(sys.argv)):
        print(sys.argv[i])
        if sys.argv[i].find('--appium.info') > -1:
            appium_json = get_argument(sys.argv[i], '--appium.info=')
            port = appium_json.get('port')
            udid = appium_json.get('udid')
            local_port = appium_json.get('port')
            if 'webdriveragent-port' in appium_json:
                local_port = appium_json.get('webdriveragent-port')
            parsed_params['appium_info'] = appium_json
            
            # 🎯 关键修改：设置环境变量，让conftest.py知道要使用已有的Appium
            os.environ['APPIUM_PORT'] = str(port)
            os.environ['APPIUM_HOST'] = appium_json.get('host', 'localhost')
            os.environ['USE_EXISTING_APPIUM'] = 'true'
            logger.info(f'设置环境变量 APPIUM_PORT={port}, USE_EXISTING_APPIUM=true')
            
        elif sys.argv[i].find('--device.info') > -1:
            device_json = get_argument(sys.argv[i], '--device.info=')
            parsed_params['device-id'] = device_json.get('serialNumber')
            # 如果device.info中没有platform字段，默认设置为Android
            parsed_params['platform'] = device_json.get('platform', 'android')
        elif sys.argv[i].find('--udid') > -1:
            parsed_params['device-id'] = sys.argv[i].split('--udid=')[1]
        elif sys.argv[i].find('--job_id') > -1:
            parsed_params['job_id'] = sys.argv[i].split('--job_id=')[1]
            # 使用job_id作为nanoJobId
            parsed_params['nanoJobId'] = sys.argv[i].split('--job_id=')[1]
        elif sys.argv[i].find('--count') > -1:
            parsed_params['count'] = sys.argv[i].split('--count=')[1]
        elif sys.argv[i].find('--callback_id') > -1:
            parsed_params['callback_id'] = sys.argv[i].split('--callback_id=')[1]
        elif sys.argv[i].find('--mis') > -1:
            parsed_params['mis'] = sys.argv[i].split('--mis=')[1]
        elif sys.argv[i].find('--env') > -1:
            parsed_params['env'] = sys.argv[i].split('--env=')[1]
        elif sys.argv[i].find('--tag') > -1:
            parsed_params['tag'] = sys.argv[i].split('--tag=')[1]
        elif sys.argv[i].find('--trace') > -1:
            enable_trace = sys.argv[i].split('--trace=')[1]
            if int(enable_trace) == 1:
                parsed_params['enable-perfetto'] = 'true'
        elif sys.argv[i].find('--packageUrl') > -1:
            parsed_params['test-package-url'] = sys.argv[i].split('--packageUrl=')[1]
    
    # 合并默认配置和解析的参数
    final_config = default_config.copy()
    final_config.update(parsed_params)
    
    # 根据job_id生成build_number和build_url
    if 'job_id' in parsed_params:
        final_config['build-number'] = parsed_params['job_id']
        final_config['build-url'] = f"http://localhost:8080/job/msc_performance_test/{parsed_params['job_id']}/"
    
    logger.info(f'从云测获取到的参数：Parsed params: mis={final_config.get("mis", "")}, env={final_config.get("env", "")}, '
                f'package={final_config.get("test-package-url", "")}, job_id={final_config.get("job_id", "")}, '
                f'device_id={final_config.get("device-id", "")}, count={final_config.get("count", "")}, '
                f'tag={final_config.get("tag", "")}')
    
    return final_config


def create_args_from_config(config):
    """从配置字典创建args对象，模拟argparse.parse_args()的结果"""
    class Args:
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                # 将破折号转换为下划线格式的属性名（argparse的标准格式）
                attr_name = key.replace('-', '_')
                setattr(self, attr_name, value)
    
    return Args(**config)


def main():
    # 检查是否是系统调用模式（包含特殊参数）
    is_system_call = any('--appium.info' in arg or '--device.info' in arg for arg in sys.argv)
    
    if is_system_call:
        # 系统调用模式：解析系统参数并转换为标准格式
        logger.info("检测到系统调用模式，解析系统参数...")
        config = parse_system_args()
        args = create_args_from_config(config)
    else:
        # 标准模式：使用argparse解析参数
        logger.info("使用标准参数解析模式...")
        parser = argparse.ArgumentParser(description='run performance test')
        parser.add_argument('--count', help='launch count', default='1', required=True)
        parser.add_argument('--message-receivers', help='dx message receivers', default='wangbo69', required=True)
        parser.add_argument('--device-id', help='device id', required=True)
        parser.add_argument('--build-url', help='build url of jenkins job', required=True)
        parser.add_argument('--build-number', help='build number of jenkins job', required=True)
        parser.add_argument('--sleep-time', help='sleep time after start app', default='5', required=True)
        parser.add_argument('--enable-perfetto', help='enable perfetto or systrace or caseium', default='false')
        parser.add_argument('--trace-duration', help='trace duration', default='5')
        parser.add_argument('--base-package-url', help='url of base version', default='')
        parser.add_argument('--test-package-url', help='url of test version', required=True)
        parser.add_argument('--base-msc-bundle-url', help='msc base bundle url', default='')
        parser.add_argument('--test-msc-bundle-url', help='msc test bundle url', required=True)
        parser.add_argument('--case-name', help='msc test case name', required=True)
        parser.add_argument('--test-demo-app', help='test msc demo app', action="store_true")
        # 该功能在11.20.400版本上线后可删掉
        parser.add_argument('--disable-transfer-url', help='使用调试面板做中间页', action="store_true")
        parser.add_argument('--timer-mode', help='开启计时器模式，设备中会打开一个计时器，且第二条数据会被录屏并打印FSP和FP的值用于比对', action="store_true")
        parser.add_argument('--description', help='description', required=False)
        parser.add_argument('--nanoJobId', help='同步 nano 任务状态', required=False)
        parser.add_argument('--container-url', help='widget容器', required=False)
        parser.add_argument('--extra-info', help='额外信息', required=False)
        parser.add_argument('--env', help='nano 环境', required=False, default="prod")
        parser.add_argument('--branch', help='执行分支', required=False, default="master")
        parser.add_argument('--platform', help='系统', required=False)
        parser.add_argument('--task-type', help='任务类型', default="normal", required=False)
        parser.add_argument('--scheduler-job-id', help='定时任务id', required=False)
        args = parser.parse_args()
        #打印所有的参数
        logger.info(f'所有的参数: {args}')
        logger.info(f'要操作的设备是device_id: {args.device_id}')
        #打印设备信息
        logger.info(f'原来设置的设备系统: {args.platform}')

        #强制设置platform为android
        args.platform = 'android'
        logger.info(f'强制设置platform为android: {args.platform}')
    # 执行主要的测试逻辑
    try:
        time_manager = TimeManager()
        time_manager.init_time()
        ensure_dirs()
        save_params_file(args)
        resultData = None
        osType = ''
        csvArr = {}
        if args.platform:
            osType = args.platform
        else:
            logger.info(f'test_package_url: {args.test_package_url}')    
            # 优先检查包文件类型来判断平台
            if hasattr(args, 'test_package_url') and args.test_package_url:
                if '.apk' in args.test_package_url:
                    osType = ANDROID_PLATFORM
                elif '.hap' in args.test_package_url:
                    osType = HARMONY_PLATFORM
                elif '.ipa' in args.test_package_url:
                    osType = IOS_PLATFORM
                else:
                    # 如果包文件类型不明确，再检查设备字典
                    if args.device_id in ANDROID_DEVICE_TYPE_DIC.keys():
                        osType = ANDROID_PLATFORM
                    elif args.device_id in HARMONY_DEVICE_TYPE_DIC.keys():
                        osType = HARMONY_PLATFORM
                    else:
                        osType = IOS_PLATFORM
            else:
                # 没有包URL时，检查设备字典
                if args.device_id in ANDROID_DEVICE_TYPE_DIC.keys() or '.apk' in args.base_package_url:
                    osType = ANDROID_PLATFORM
                elif args.device_id in HARMONY_DEVICE_TYPE_DIC.keys() or '.hap' in args.base_package_url:
                    osType = HARMONY_PLATFORM
                else:
                    osType = IOS_PLATFORM
        logger.info(f'最终设置的设备系统: {osType}')
        logger.info(f'最终设置的设备id: {args.device_id}')
        if osType != 'android':
            osType = 'android'
            logger.info(f'强制设置osType为android: {osType}')
        # 设置Android测试环境下执行adb操作的默认设备id
        if osType == ANDROID_PLATFORM:
            os.environ['ANDROID_SERIAL'] = args.device_id
            logger.info(f'adb 的默认操作设备设置为: {args.device_id}')

        # 获取设备型号
        test_name = "未知设备"
        if args.test_package_url.split(".")[-1] == "apk":
            test_name = os.popen(
                "adb -s %s shell getprop ro.product.model" % args.device_id).read().strip().replace(" ", "-")
        elif args.test_package_url.split(".")[-1] == "hap":
            test_name = os.popen(
            "hdc -t %s shell 'param get const.product.software.version'" % args.device_id).read().split()[0]
        else:
            # 修改获取设备信息的代码（约在第357行）
            import subprocess

            def get_device_info(device_id):
                try:
                    cmd = [PYTHON_INTERPRETER, '-m', 'tidevice', '--udid', device_id, 'info']
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                    if result.returncode == 0:
                        return result.stdout.split('\n')
                    else:
                        logger.error(f"获取设备信息失败: {result.stderr}")
                        return []
                except Exception as e:
                    logger.error(f"执行tidevice命令失败: {e}")
                    return []

            info = get_device_info(args.device_id)
            for line in info:
                if 'MarketName' in line:
                    test_name = (line.split(':')[-1]).replace("\n", "").replace(" ", "")
        tags = {}
        tags["os"] = osType
        tags["device"] = deviceTypeForId(args.device_id)
        tags["case_name"] = args.case_name
        tags["env"] = args.env
        PerfAPI().init_perf(tags)
        if args.disable_transfer_url:
            # 不使用调试面板作为中间页
            data = None
            with open('perf_android_config.json', 'r') as fh:
                data = json.load(fh)
                if 'transfer_url' in data:
                    del(data['transfer_url'])
            with open('perf_android_config.json', 'w') as fh:
                json.dump(data, fh, indent=4)

        # 首次进入小程序由于包下载等因素导致数据差异较大，所以增加一次执行，抛弃首次数据
        abandon_first = False
        if args.case_name not in REMOVE_FIRST_ENTRY_CASE_BLOCK_LIST:
            args.count = str(int(args.count) + 1)
            abandon_first = True
    #
        message_receivers = args.message_receivers.strip().split(',')

        if (not args.base_package_url or not args.test_package_url) and args.base_msc_bundle_url and args.test_msc_bundle_url:
            args.base_package_url = args.test_package_url = args.test_package_url if args.test_package_url else args.base_package_url
        elif (not args.base_msc_bundle_url or not args.test_msc_bundle_url) and args.base_package_url and args.test_package_url:
            args.base_msc_bundle_url = args.test_msc_bundle_url = args.test_msc_bundle_url if args.test_msc_bundle_url else args.base_msc_bundle_url

        base_flag = True
        if not args.base_package_url and not args.base_msc_bundle_url:
            base_flag = False
            packages = [(TEST_GROUP, args.test_package_url, args.test_msc_bundle_url)]
        else:
            packages = [(TEST_GROUP, args.test_package_url, args.test_msc_bundle_url),
            (BASE_GROUP, args.base_package_url, args.base_msc_bundle_url)]
        versions = [j.split("/")[-1] for i, j, k in packages]
        deviceType = deviceTypeForId(args.device_id)
        test_name = deviceType + " " + test_name
        # nano 任务开始
        if args.nanoJobId:
            logger.info("上报任务开始")
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_start()

        send_message(message_receivers, f'MSC 性能测试开始🕐，任务描述：{args.description}，移动设备：{test_name}。'
                    f'[日志信息|{args.build_url + "console"}]')
        
        if osType == ANDROID_PLATFORM:
            all_devices = os.popen("adb devices").read()
            if args.test_package_url.endswith(".apk") is False:
                gl.add_exception("parameter_error", "参数错误，实验包不是 apk 链接")
            # if args.device_id not in ANDROID_DEVICE_TYPE_DIC.keys():
            #     gl.add_exception("parameter_error", "参数错误，设备不存在，请选择正确的设备")
        elif osType == HARMONY_PLATFORM:
            all_devices = os.popen("hdc list targets").read()
            if args.test_package_url.endswith(".hap") is False:
                gl.add_exception("parameter_error", "参数错误，实验包不是 hap 链接")
            if args.device_id not in HARMONY_DEVICE_TYPE_DIC.keys():
                gl.add_exception("parameter_error", "参数错误，设备不存在，请选择正确的设备")
        else:
            all_devices = os.popen("idevice_id -l").read()
            if "resign" not in args.test_package_url:
                gl.add_exception("parameter_error", "参数错误，实验包不是重签名包")
            if args.test_package_url.endswith(".ipa") is False:
                gl.add_exception("parameter_error", "参数错误，实验包不是 ipa 链接")
            if args.device_id not in IOS_DEVICE_TYPE_DIC.keys():
                gl.add_exception("parameter_error", "参数错误，设备不存在，请选择正确的设备")
        if args.device_id in all_devices:
            logger.info(f"设备在线 {args.device_id}")
        else:
            info = f'❌❌❌移动设备{args.device_id}不在线❌❌❌。执行失败❌，任务描述：{args.description}。[日志信息|{args.build_url + "console"}]'
            send_message(["liushuai90"], info)
            gl.add_exception("device_offline", "测试设备不在线")
        if int(args.count) <= 0 or int(args.count) > 101:
            gl.add_exception("parameter_error", "测试次数需要大于 0, 小于等于 100")
        if not args.case_name:
            gl.add_exception("parameter_error", "没有获取到执行的 case name")
        if args.case_name not in commonData.CASE_DICT.keys():
            gl.add_exception("parameter_error", "不支持当前 case，请检查后提交")
        if not args.test_msc_bundle_url:
            gl.add_exception("parameter_error", "实验组页面 url 不可为空")
        if base_flag:
            if not args.base_msc_bundle_url:
                gl.add_exception("parameter_error", "对照组MSC页面url为空")
            if osType == ANDROID_PLATFORM:
                if args.base_package_url.endswith(".apk") is False:
                    gl.add_exception("parameter_error", "参数错误，对照包不是 apk 链接")
            elif osType == HARMONY_PLATFORM:
                if args.base_package_url.endswith(".hap") is False:
                    gl.add_exception("parameter_error", "参数错误，对照包不是 hap 链接")
            else:
                if "resign" not in args.base_package_url:
                    gl.add_exception("parameter_error", "参数错误，对照包不是重签名包")
                if args.base_package_url.endswith(".ipa") is False:
                    gl.add_exception("parameter_error", "参数错误，对照包不是 ipa 链接")
        if os.path.exists(os.path.abspath(os.path.dirname(__file__)) + "/outputs"):
            shutil.rmtree(os.path.abspath(os.path.dirname(__file__)) + "/outputs")

        # 执行自动化测试
        run_test(args.count, args.device_id, packages, args.enable_perfetto, args.sleep_time, args.trace_duration,
                 args.case_name, args.test_demo_app, args.description, args.timer_mode, args.container_url, args.message_receivers, args.build_url)
    #     #测试未停止才做处理数据的工作
        gl.should_throw_exception()

        resultData = cal_result(abandon_first)

        upload_data(deviceTypeForId(args.device_id), args.env)

        # 分析性能打点，出性能报告
        csvArr = generate_perf_report(args)

        # 上报性能数据
        if args.task_type == "weekly":
            tags = {}
            tags["os"] = osType
            tags["case_name"] = CASE_NAME_DICT[args.case_name]
            tags["device"] = deviceTypeForId(args.device_id)
            appId = get_target_query(args.test_msc_bundle_url, APP_ID_PARAM, '')
            pagePath = get_target_query(args.test_msc_bundle_url, PAGE_PATH_PARAM, '').split("?")[0]
            if "%2Fpages%2Fstore%2Findex%3Fpoi_id%3D1018574240163671" in args.test_msc_bundle_url:
                tags["page"] = "闪购商家页迭代版"
            elif "%2Fpages%2Fstore%2Findex%3Fpoi_id%3D1108948942003295" in args.test_msc_bundle_url:
                tags["page"] = "闪购商家页实验版"
            elif appId in PAGE_DESC.keys() and pagePath in PAGE_DESC[appId].keys():
                tags["page"] = PAGE_DESC[appId][pagePath]
            else:
                tags["page"] = "未知页面"
            for group_key in resultData.keys():
                for perf_key in resultData[group_key]:
                    if resultData[group_key][perf_key] > 0:
                        monitor.report_perf_data({**tags, **{"data_type": perf_key}}, resultData[group_key][perf_key])

        time_manager.report_time()

        min_data_rate = gl.TEST_DATA_RATE
        if base_flag:
            if gl.BASE_DATA_RATE < min_data_rate:
                min_data_rate = gl.BASE_DATA_RATE
        if base_flag:
            logger.info(f"data rate: 对照组: {gl.BASE_DATA_RATE} 实验组: {gl.TEST_DATA_RATE}")
        else:
            logger.info(f"data rate: 实验组: {gl.TEST_DATA_RATE}")
        if min_data_rate < 0.9:
            gl.add_exception("data_rate_lower", "fail in data rate less 90%.")

        # 在任务结束后，如果是周任务且有scheduler_job_id，则上报启动数据
        if (args.task_type == "weekly" and 
            hasattr(args, 'scheduler_job_id') and 
            args.scheduler_job_id is not None and 
            args.scheduler_job_id != "" and
            resultData is not None):
            
            logger.info("开始上报周任务启动数据")
            try:
                # 上报启动数据
                report_startup_data_to_scheduler(args, resultData, osType)
            except Exception as e:
                logger.error(f"上报启动数据失败: {e}")

    except Exception as e:
        logger.error(f'任务执行过程出现异常 {e}')
        if len(gl.ERROR_TYPE) == 0:
            gl.add_exception("unknown_error", "test finally failed.")
        else:
            raise SystemError
    finally:
        # 将test_log.log复制到result目录，用于压缩上传
        try:
            test_log_source = "test_log.log"
            test_log_dest = os.path.join("result", "test_log.log")
            if os.path.exists(test_log_source):
                shutil.copy2(test_log_source, test_log_dest)
                logger.info(f"已将 {test_log_source} 复制到 result 目录")
            else:
                logger.warning(f"脚本执行日志文件 {test_log_source} 不存在，跳过复制")
        except Exception as e:
            logger.error(f"复制 test_log.log 到 result 目录失败: {e}")
        
        current_date = time.strftime("%m-%d-%H:%M", time.localtime())
        match_res = re.match(r".*/(.*)/[0-9]*/", args.build_url)
        job_name = unquote(match_res.group(1)) if match_res is not None else 'default'
        file_name = f'{job_name}-{args.description}-{osType}-{deviceTypeForId(args.device_id)}-{args.build_number}-{current_date}'
        file_url = upload_result("result", file_name, FileType.Directory)
        should_report = True
        report_key = ""
        detail = ""
        tags = {}
        has_exception = len(gl.ERROR_TYPE) > 0
        if has_exception:
            should_report, report_key, detail = gl.should_report_exception()
            if gl.should_interrupt_exception(report_key):
                tags["status"] = "fail"
            else:
                tags["status"] = "success"
            logger.error(f"执行失败: {detail}")
        else:
            report_key = "success"
            tags["status"] = "success"
        if args.extra_info:
            tags["type"] = "PR_TEST"
        else:
            tags["type"] = "Normal"
        if should_report:
            monitor.report_rate(tags)
        task_success = True if tags["status"] == "success" else False
        error_type_tags = {}
        error_type_tags["type"] = report_key
        monitor.report_error_type(error_type_tags)
        message_receivers = [*message_receivers, "cuimaiqin", "wangbo69", "dongxiaoyu02"]
        info = ""
        report_url = args.build_url + 'artifact/result/report.html'
        report_link = report_url
        if args.nanoJobId:
            if args.env == "prod":
                report_link = 'https://nano.sankuai.com/mscTask/mscTaskDetail/' + args.nanoJobId
            else:
                report_link = 'http://nano.fe.test.sankuai.com/mscTask/mscTaskDetail/' + args.nanoJobId
        if task_success:
            info = f'MSC 性能测试结束。执行成功🎉🎉，任务描述：{args.description}，移动设备：' + test_name + '。' \
                    + '[测试报告|' + report_link + ']'
        elif 'message_receivers' in vars().keys():
            info = f'MSC 性能测试结束。执行失败❌，任务描述：{args.description}，移动设备：' + test_name + '。' \
                    + '[日志信息|' + args.build_url + 'console]，错误信息：' + detail \
                    + '。 [测试报告|' + report_link + ']'
        else:
            info = f'MSC 性能测试结束。执行失败❌，任务描述：{args.description}，移动设备：{test_name}，错误信息：' + detail \
                + '。 [测试报告|' + report_link + '], ' + '[日志信息|' + args.build_url + 'console]'
        result = loadJsonFromFile(PARAMS_FILE_PATH, {})
        result["upload_url"] = file_url
        result["report_url"] = report_url
        dumpJsonToFile(result, PARAMS_FILE_PATH)
        info = info + f'，[归档文件|{file_url}]'
        info = modifyNotiInfo(args, file_name, base_flag, resultData, args.extra_info, info)
        # 提交前恢复注释
        PerfAPI().report()
        # nano 任务结束
        if args.nanoJobId:
            logger.info(f"上报任务结束 device_id:{args.device_id} nanoJobId:{args.nanoJobId}")
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_end({
                "status" : 1 if task_success else 0,
                "reason": "执行成功" if task_success else detail,
                "result": 1 if task_success else 0,
                "archiveUrl": file_url,
                "csvArr": json.dumps(csvArr)
            })
        logger.info(f"大象通知：{info}")
        send_message(message_receivers, info)

def modifyNotiInfo(args, file_name, base_flag, resultData, extraInfo, info):
    if extraInfo is None or len(extraInfo) <= 0:
        return info
    extraInfo = transferStrToJson(extraInfo)
    info = info + "\n"
    info = info + '源分支：' + extraInfo["fromBranch"] + ','
    info = info + '目标分支：' + extraInfo["toBranch"] + ','
    info = info + '发起人：' + extraInfo["user"] + ","
    if base_flag:
        baseData = resultData[BASE_GROUP]
        info = info + '对照包FP：' + str(baseData["FP"]) + ","
        info = info + '对照包FSP：' + str(baseData["FSP"]) + ","
        info = info + '对照包FFP：' + str(baseData["FFP"]) + ","

    testData = resultData[TEST_GROUP]
    case_name = args.case_name
    info = info + '实验包FP：' + str(testData["FP"]) + ","
    info = info + '实验包FSP：' + str(testData["FSP"]) + ","
    info = info + '实验包FFP：' + str(testData["FFP"])

    if base_flag:
        info = info + ","
        info = info + 'FP变化：' + str(testData["FP"] - baseData["FP"]) + ","
        info = info + 'FSP变化：' + str(testData["FSP"] - baseData["FSP"]) + ","
        info = info + 'FFP变化：' + str(testData["FFP"] - baseData["FFP"])
    tags = {}
    tags["case_name"] = case_name
    tags["branch"] = extraInfo["toBranch"]
    tags["task_name"] = file_name
    tags["extra"] = extraInfo
    monitor.report_repo_perf_data({**tags, **{"load_type":"FP"}}, testData["FP"])
    monitor.report_repo_perf_data({**tags, **{"load_type":"FSP"}}, testData["FSP"])
    monitor.report_repo_perf_data({**tags, **{"load_type":"FFP"}}, testData["FFP"])
    return info

def generate_trace_files():
    for group in (TEST_GROUP, BASE_GROUP):
        result_file_name = TEST_RESULT_FILE_NAME if group == 'test' else BASE_RESULT_FILE_NAME
        result_file = get_result_file_path(result_file_name)
        if not os.path.exists(result_file):
            continue
        result_data = loadJsonFromFile(result_file, None)
        if not result_data:
            continue
        for round_data in result_data:
            if len(round_data['logcat_path']) <= 0:
                continue
            if 'round' in round_data.keys() and round_data['round'] is not None and round_data['round'] >= 0:
                destTraceFile = get_result_file_path('trace/' + group + ("/round%02d" % round_data['round']) + ".json")
                if 'traceLogFile' in round_data:
                    logFile = get_result_file_path(round_data['traceLogFile'])
                    generate_trace_file(logFile, destTraceFile, perLogTag=None)
                else:
                    logFile = get_result_file_path(round_data['logcat_path'])
                    generate_trace_file(logFile, destTraceFile)
                if os.path.exists(destTraceFile):
                    round_data['trace_path'] = os.path.relpath(destTraceFile, get_result_path())
            else:
                logger.error(f"round 数据异常 {round_data}")
        dumpJsonToFile(result_data, result_file)


def generate_perf_report(args):
    csvArr = {}
    logFiles = {}
    for group in (TEST_GROUP, BASE_GROUP):
        logFiles[group] = []
        result_file_name = TEST_RESULT_FILE_NAME if group == 'test' else BASE_RESULT_FILE_NAME
        result_file = get_result_file_path(result_file_name)
        if not os.path.exists(result_file):
            continue
        result_data = loadJsonFromFile(result_file, None)
        if not result_data:
            continue
        for round_data in result_data:
            if round_data['canUseToAnalyze']:
                if 'round' in round_data.keys() and round_data['round'] is not None and round_data['round'] >= 0:
                    logFiles[group].append(get_result_file_path(group + ("/round%02d" % round_data['round']) + "/container_time.log"))
                else:
                    logger.error(f"generate_perf_report 未处理 log, data {round_data}")
            else:
                logger.info(f"异常数据不处理 generate_perf_report, data {round_data}")
    base_logs = ','.join(logFiles['base'])
    test_logs = ','.join(logFiles['test'])
    base_logs = base_logs if base_logs else "null"
    test_logs = test_logs if test_logs else "null"

    cmd = "node msc-perf-report-gen.js %s/result/ %s %s" % (
        get_project_path(), base_logs, test_logs)
    logger.info(f"分析性能数据...\n执行命令: {cmd}")
    os.system(cmd)

    cmd = "node --experimental-modules msc-report/report-generator/index.js %s/result/" % (
    get_project_path())
    logger.info(f"生成 FP-FSP 报表 \n执行命令: {cmd}")
    os.system(cmd)

    for root, ds, fs in os.walk(get_result_file_path("report/event")):
        for file in fs:
            file_name = os.path.basename(file).split('.')[0]
            file_path = os.path.join(root, file)
            total_size = os.path.getsize(file_path)
            if total_size > 0:
                csvArr[file_name] = upload_result(file_path, f'{args.nanoJobId}-{args.description}-{args.build_number}-{deviceTypeForId(args.device_id)}-{file_name}', FileType.File)
    for root, ds, fs in os.walk(get_result_file_path("report/task")):
        for file in fs:
            file_name = os.path.basename(file).split('.')[0]
            file_path = os.path.join(root, file)
            total_size = os.path.getsize(file_path)
            if total_size > 0:
                csvArr[file_name] = upload_result(file_path, f'{args.nanoJobId}-{args.description}-{args.build_number}-{deviceTypeForId(args.device_id)}-{file_name}', FileType.File)
    return csvArr

def report_startup_data_to_scheduler(args, resultData, osType):
    """上报启动数据到定时任务系统"""
    startup_metrics = ['FP', 'FSP', 'FFP']  # 需要上报的启动指标
    
    for group_key in resultData.keys():
        group_data = resultData[group_key]
        for metric in startup_metrics:
            if metric in group_data and group_data[metric] is not None and group_data[metric] > 0:
                report_data = {
                    "nanoJobId": int(args.nanoJobId) if args.nanoJobId else None,
                    "deviceId": args.device_id,
                    "schedulerJobId": args.scheduler_job_id,
                    "platform": osType,
                    "startupName": metric,
                    "startupTime": float(group_data[metric]),
                    "caseName": args.case_name,
                    "testPackageUrl": args.test_package_url if group_key == TEST_GROUP else args.base_package_url
                }
                
                try:
                    NanoAPI(args.env).report_script_startup_data(report_data)
                    logger.info(f"成功上报启动数据: {group_key}-{metric} = {group_data[metric]}")
                except Exception as e:
                    logger.error(f"上报启动数据失败 {group_key}-{metric}: {e}")

if __name__ == '__main__':
    print('执行参数: ' + ' '.join(['"' + x + '"' for x in sys.argv]))
    main()
    # generate_trace_files()
    # generate_perf_report()
