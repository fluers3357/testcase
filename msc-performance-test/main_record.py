#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/8/22 3:42 下午
# @Author  : siyue
# @Site    : 
# @File    : main_record.py
# @Software: PyCharm
import re
import sys
import os
import argparse
import glob
import json
import os.path
import shutil
import sys
import time
import urllib.parse
import matplotlib.pyplot as plt
import openpyxl as pxl
import pytest
from pandas import DataFrame

from case.deal_video_helper import DealVideoHelper
from case.find_fsp_helper import findFSPHelper
from util.nano_api import NanoAPI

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
import gl
from urllib.parse import *

# 将mpium插入到搜索路径中
sys.path.insert(1, MPIUM_MODULE_PATH)


def test_with_retry(params):
    tries = 0
    ret = pytest.ExitCode.TESTS_FAILED
    while tries < 3:
        ret = pytest.main(params)
        if ret == pytest.ExitCode.OK:
            return ret
        else:
            logger.error(f'test failed. pytest return: {ret}, retry {tries + 1}')
        tries += 1
    if ret != pytest.ExitCode.OK and len(gl.ERROR_TYPE) == 0:
        gl.add_exception("pytest_fail", f'test failed. pytest return: {ret}')


def run_test(count, did, packages, enable_perfetto, sleep_time, trace_duration, case_name, test_demo_app, description, timer_mode, container_url):
    for i, (group, pack, bundle) in enumerate(packages):
        if i == 1 and not test_demo_app:
            logger.info("wait for 30 seconds after first package.")
            time.sleep(30)
        if pack.endswith('.apk'):
            args = ['-s', 'case/test_android_record.py', '--test-count', count, '--case-name', case_name,
                    '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                    sleep_time, '--group', group, '--desc', description, '--container-url', container_url]
            if enable_perfetto.lower() == 'true':
                args.extend('--trace-duration', trace_duration, '--android-perfetto')
            if test_demo_app:
                args.append('--test-demo-app')
            if timer_mode:
                args.append('--timer-mode')
            test_with_retry(args)
        elif pack.endswith('.ipa'):
            test_with_retry(['-s', 'case/test_ios_record.py', '--test-count', count, '--case-name', case_name,
                             '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                             sleep_time, '--group', group, '--desc', description, '--container-url',
                             container_url, '--ios-beta'])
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


def get_test_case_data(base_flag):
    project_path = os.path.abspath(os.path.dirname(__file__))
    case_log_path = project_path + "/outputs"
    try:
        shutil.copytree(case_log_path, project_path + "/result/outputs")
    except FileExistsError as e:
        print(e)
        print("文件夹已存在，无需创建")
    except Exception as e:
        print(e)


def main():
    try:
        time_manager = TimeManager()
        time_manager.init_time()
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
        parser.add_argument('--env', help='nano 环境', required=False, default='prod')
        parser.add_argument('--branch', help='执行分支', required=False, default="master")

        args = parser.parse_args()
        osType = ''
        test_name = "未知设备"
        if args.test_package_url.split(".")[-1] == "apk":
            osType = 'android'
            test_name = os.popen(
                "adb -s %s shell getprop ro.product.model" % args.device_id).read().strip().replace(" ", "-")
        else:
            osType = 'ios'
            info = os.popen(
                "tidevice --udid %s info" % args.device_id).readlines()
            for i in range(0, len(info)):
                if info[i].__contains__('MarketName'):
                    test_name = (info[i].split(':')[-1]).replace("\n", "").replace(" ", "")

        tags = {}
        tags["os"] = osType
        tags["device"] = deviceTypeForId(args.device_id)
        tags["case_name"] = args.case_name
        PerfAPI().init_perf(tags)

        if args.disable_transfer_url:
            # 不使用调试面板作为中间页
            data = None
            with open('perf_android_config.json', 'r') as fh:
                data = json.load(fh)
                if 'transfer_url' in data:
                    del (data['transfer_url'])
            with open('perf_android_config.json', 'w') as fh:
                json.dump(data, fh, indent=4)

        # 首次进入小程序由于包下载等因素导致数据差异较大，所以增加一次执行，抛弃首次数据
        abandon_first = False
        if args.case_name not in REMOVE_FIRST_ENTRY_CASE_BLOCK_LIST:
            args.count = str(int(args.count) + 1)
            abandon_first = True

        message_receivers = args.message_receivers.strip().split(',')

        ensure_dirs()
        base_flag = True
        if not args.base_package_url and not args.base_msc_bundle_url:
            base_flag = False
            packages = [(BASE_GROUP, args.test_package_url, args.test_msc_bundle_url)]
        else:
            packages = [(TEST_GROUP, args.test_package_url, args.test_msc_bundle_url),
                        (BASE_GROUP, args.base_package_url, args.base_msc_bundle_url)]
        versions = [j.split("/")[-1] for i, j, k in packages]
        deviceType = deviceTypeForId(args.device_id)
        test_name = deviceType + " " + test_name
        # nano 任务开始
        print("nanoJobId", args.nanoJobId)
        if args.nanoJobId:
            print("上报任务开始")
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_start()
        send_message(message_receivers, f'MSC 性能测试开始🕐，任务描述：{args.description}，移动设备：{test_name}。'
                                        f'[日志信息|{args.build_url + "console"}]')
        if args.test_package_url.split(".")[-1] == "apk":
            all_devices = os.popen("adb devices").read()
        elif args.test_package_url.split(".")[-1] == "ipa":
            all_devices = os.popen("tidevice list").read()
            if "resign" in args.test_package_url:
                print("执行test的包是重签名包")
            else:
                gl.add_exception("parameter_error", "执行test的包不是重签名包")
        else:
            gl.add_exception("parameter_error", "传包地址错误，地址应该以ipa或者apk结尾")
        if args.device_id in all_devices:
            print("设备在线", end=" ")
            print(args.device_id)
        else:
            gl.add_exception("device_offline", "测试设备不在线")
        if int(args.count) <= 0:
            gl.add_exception("parameter_error", "测试次数需要大于0")
        if not args.case_name:
            gl.add_exception("parameter_error", "没有获取到执行的case name")
        if args.case_name not in commonData.CASE_DICT.keys():
            gl.add_exception("parameter_error", "用例中没有当前case，请查看后提交")
        if not args.test_msc_bundle_url:
            gl.add_exception("parameter_error", "执行的test的MSC页面url为空")
        if base_flag:
            if not args.base_msc_bundle_url:
                gl.add_exception("parameter_error", "执行的base的MSC页面url为空")
            if args.base_package_url.split(".")[-1] == "apk":
                print("安卓base包ok")
            elif args.base_package_url.split(".")[-1] == "ipa":
                if "resign" in args.base_package_url:
                    print("iOS的base包是重签名包")
                else:
                    gl.add_exception("parameter_error", "执行base的包不是重签名包")
            else:
                gl.add_exception("parameter_error", "传包地址错误，地址应该以ipa或者apk结尾")
        if os.path.exists(os.path.abspath(os.path.dirname(__file__)) + "/outputs"):
            shutil.rmtree(os.path.abspath(os.path.dirname(__file__)) + "/outputs")
        run_test(args.count, args.device_id, packages, args.enable_perfetto, args.sleep_time, args.trace_duration,
                 args.case_name, args.test_demo_app, args.description, args.timer_mode,
                 args.container_url)
        get_fsp_time(args.test_package_url, args.base_package_url)



    except Exception as e:
        logger.error('error occurred during test.')
        print(e)
        if len(gl.ERROR_TYPE) == 0:
            gl.add_exception("unknown_error", "test finally failed.")
        else:
            raise SystemError
    finally:
        should_report = True
        report_key = ""
        tags = {}
        has_exception = len(gl.ERROR_TYPE) > 0
        if has_exception:
            should_report, report_key, detail = gl.should_report_exception()
            tags["status"] = "fail"
            print("执行失败:", gl.get_exception_desc(report_key))
        else:
            report_key = "success"
            tags["status"] = "success"
        if should_report:
            monitor.report_rate(tags)
        error_type_tags = {}
        error_type_tags["type"] = report_key
        monitor.report_error_type(error_type_tags)
        info = ""
        if len(gl.ERROR_TYPE) == 0:
            info = f'MSC 性能测试结束。执行成功🎉🎉，任务描述：{args.description}，移动设备：' + test_name + '。' \
                   + '[测试报告|' + args.build_url + 'artifact/result/report.html]'
        elif 'message_receivers' in vars().keys():
            info = f'MSC 性能测试结束。执行失败❌，任务描述：{args.description}，移动设备：' + test_name + '。' \
                   + '[日志信息|' + args.build_url + 'console]，错误信息：' + str(gl.get_exception_desc(report_key))
        else:
            message_receivers = ["cuimaiqin", "wangbo69", "dongxiaoyu02"]
            info = f'MSC 性能测试结束。执行失败❌，任务描述：{args.description}，移动设备：{test_name}，错误信息：' + str(
                gl.get_exception_desc(report_key))
        current_date = time.strftime("%m-%d-%H:%M", time.localtime())
        match_res = re.match(r".*/(.*)/[0-9]*/", args.build_url)
        job_name = unquote(match_res.group(1)) if match_res is not None else 'default'
        file_url = upload_result("result", f'{job_name}-{args.description}-{osType}-{deviceTypeForId(args.device_id)}-{args.build_number}-{current_date}', FileType.Directory)
        info = info + f'，[归档文件|{file_url}]'
        send_message(message_receivers, f'{info}')
        # nano 任务结束
        if args.nanoJobId:
            print("上报任务结束")
            task_success = True if tags["status"] == "success" else False
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_end({
                "status": 1 if task_success else 0,
                "reason": "执行成功" if task_success else str(gl.get_exception_desc(report_key)),
                "result": 1 if task_success else 0,
                "archiveUrl": file_url
            })


def get_fsp_time(test_package, base_package):
    print("get_fsp_time")

    dir_name = os.path.join(os.path.abspath((os.path.dirname(__file__))), 'result')
    if not os.path.exists(dir_name):
        os.makedirs(dir_name)
    record_path = os.path.join(os.path.abspath((os.path.dirname(__file__))), 'recordPath')
    record_result = os.path.join(os.path.abspath((os.path.dirname(__file__))), 'result/record_fsp_time_result.json')
    print(record_path)
    print(record_result)
    is_ios = False
    if os.path.exists(record_path):
        if test_package.endswith("apk"):
            name_prefix = "android"
        elif test_package.endswith("ipa"):
            name_prefix = "ios"
            is_ios = True
        else:
            return None

        name_str = test_package.split("/")[-1]
        arr = re.findall(r"\d*", name_str)
        l2 = sorted(set(arr), key=arr.index)
        test_flag = "_".join(l2)
        name_str = base_package.split("/")[-1]
        arr = re.findall(r"\d*", name_str)
        l2 = sorted(set(arr), key=arr.index)
        base_flag = "_".join(l2)
        video_files = glob.glob(os.path.join(record_path, name_prefix + '*.mp4'))
        find_helper = findFSPHelper()
        video_files.sort()
        data_site_base = []
        data_site_test = []
        for video in video_files:
            print(video)
            DealVideoHelper.split_video(video)
            result = find_helper.find_fsp(video.split(".")[0], is_ios)
            if base_flag == test_flag:
                print("包一样，按个数区分，前面是test，后面是base")
                if len(video_files) / 2 == len(data_site_test):
                    data_site_base.append(result)
                else:
                    data_site_test.append(result)
            else:
                print("不一样 按名字区分")
                if test_flag in video:
                    data_site_test.append(result)
                else:
                    data_site_base.append(result)
        print("test:", end="")
        print(data_site_test)
        print("base:", end="")
        print(data_site_base)
        result_data = []
        ave_test_time = 0.0
        for data in data_site_test:
            data['start_image'] = data['start_image'].replace(record_path, "")
            if float(data['fsp_time']) <= 0:
                continue
            data['fsp_image'] = data['fsp_image'].replace(record_path, "")
            ave_test_time += float(data['fsp_time'])
        ave_test_time = float(ave_test_time / len(data_site_test))
        ave_base_time = 0.0
        for data in data_site_base:
            data['start_image'] = data['start_image'].replace(record_path, "")
            if float(data['fsp_time']) <= 0:
                continue
            data['fsp_image'] = data['fsp_image'].replace(record_path, "")
            ave_base_time += float(data['fsp_time'])
        ave_base_time = float(ave_base_time / len(data_site_base))
        dict_data = {"ave_test_time": ave_test_time, "ave_base_time": ave_base_time, TEST_GROUP: data_site_test,
                     BASE_GROUP: data_site_base}
        result_data.append(dict_data)
        with open(record_result, 'w', encoding="utf-8") as fp:
            json.dump(result_data, fp, indent=4, ensure_ascii=False)
        fp.close()
        record_path_list = os.listdir(record_path)
        for rm_file in record_path_list:
            if os.path.isdir(record_path + "/" + rm_file):
                shutil.rmtree(record_path + "/" + rm_file)
        shutil.copytree(record_path, os.path.join(os.path.abspath((os.path.dirname(__file__))), 'result/recordPath'))
    else:
        print("record file no exist")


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
            logFile = get_result_file_path(round_data['logcat_path'])
            if 'round' in round_data.keys() and round_data['round']:
                destTraceFile = get_result_file_path('trace/' + group + ("/round%02d" % round_data['round']) + ".json")
                generate_trace_file(logFile, destTraceFile)
                if os.path.exists(destTraceFile):
                    round_data['trace_path'] = os.path.relpath(destTraceFile, get_result_path())
            else:
                print("round 数据异常")
        dumpJsonToFile(result_data, result_file)


def generate_perf_report():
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
            if round_data['canUseToAnalyze'] and 'round' in round_data.keys() and round_data['round']:
                logFiles[group].append(
                    get_result_file_path(group + ("/round%02d" % round_data['round']) + "/container_time.log"))
            else:
                print("generate_perf_report 未处理 log")


if __name__ == '__main__':
    print('执行参数: ' + ' '.join(['"' + x + '"' for x in sys.argv]))
    main()
    # generate_trace_files()
    # generate_perf_report()
