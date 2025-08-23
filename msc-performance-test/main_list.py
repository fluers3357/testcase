#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: cuimaiqin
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
import urllib.parse
import matplotlib.pyplot as plt
import openpyxl as pxl
import pytest
from pandas import DataFrame
from urllib.parse import *
from constant import *
#import monitor
from util.dx_message import send_message
from util.helper import log_file_path, package_info, result_path, up
from util.http_client import HttpClient
from util.log_parser import Parser
from util.task_analysis import TaskAnalysis
from util.test_logger import logger
#from time_manager import TimeManager
from constant import MPIUM_MODULE_PATH
import gl
from case.common_func import *
import re
from util.nano_api import NanoAPI
from env_config import set_base_bundle_url, write_list_json_data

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


def run_test(did, packages, enable_perfetto, sleep_time, trace_duration, case_name, description, test_count, container_url):
    for i, (group, pack, bundle) in enumerate(packages):
        if i == 1:
            logger.info("wait for 30 seconds after first package.")
            time.sleep(30)
        if pack.endswith('.apk'):
            args = ['-s', 'case/test_android_msc_list.py', '--case-name', case_name,
                    '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                    sleep_time, '--group', group, '--desc', description, '--test-count', test_count, '--container-url', container_url]
            if enable_perfetto.lower() == 'true':
                args.extend('--trace-duration', trace_duration, '--android-perfetto')
            test_with_retry(args)
        elif pack.endswith('.ipa'):
            test_with_retry(['-s', 'case/test_ios_msc_list.py', '--case-name', case_name,
                            '--package', pack, '--msc-bundle-url', bundle, '--device-id', did, '--sleep-time',
                            sleep_time, '--group', group, '--ios-beta', '--desc', description, '--test-count', test_count, '--container-url', container_url])
        else:
            logger.error(f'{sys.argv} parameter invalid')
            gl.add_exception("parameter_error", "parameter invalid.")
        gl.should_throw_exception()

def analyze_data(did, versions, packages, all_result_path, build_url, count):
    images = []
    csv = []
    firstly_title = ['设备名称', '设备分级', '设备ID', '启动阶段', '数据']
    workbook = pxl.Workbook()
    sheet1 = workbook.active
    sheet1.title = 'Test Result'
    for i in range(0, 5):
        sheet1.merge_cells(start_row=1, start_column=i + 1, end_row=2, end_column=i + 1)
        sheet1.cell(1, i + 1).value = str(firstly_title[i])
    sheet1.merge_cells(start_row=1, start_column=6, end_row=1, end_column=5 + len(versions))
    sheet1.cell(1, 6).value = '版本'
    for ver in range(0, len(versions)):
        sheet1.cell(row=2, column=6 + ver, value=versions[ver])
    data_frames = {}
    all_data_frames = {}
    info = None
    for pack in packages:
        info = package_info(pack)
        log = log_file_path(info, did)
        try:
            TaskAnalysis(info, did, log).run()
        except Exception as e:
            logger.error(f'数据分析过程出现异常 {e}')
        parser = Parser(info, did, 'startup', log, count)
        csv.append(f'{build_url}artifact/result/{urllib.parse.quote(os.path.basename(log))}.csv')
        all_data_frames[info['name']], data_frames[info['name']] = parser.run()

    df_length = []
    for v, df in data_frames.items():
        df_length.append(len(df.index))
    min_length = min(df_length)

    result = []
    keys = ANDROID_KEYS if info['type'] == DEVICE_TYPE_ANDROID else IOS_KEYS
    # sheet
    sheet1.merge_cells(start_row=3, start_column=3,
                       end_row=2 * len(keys) + 2, end_column=3)
    sheet1.cell(3, 3).value = did
    device_name = f'{DID[did]}'
    sheet1.merge_cells(start_row=3, start_column=1,
                       end_row=2 * len(keys) + 2, end_column=1)
    sheet1.cell(3, 1).value = device_name
    device_level = f'{DEVICE_LEVEL[did]}'
    sheet1.merge_cells(start_row=3, start_column=2,
                       end_row=2 * len(keys) + 2, end_column=2)
    sheet1.cell(3, 2).value = device_level
    for i in range(0, len(keys)):
        sheet1.cell(3 + 2 * i, 5).value = '平均值'
        sheet1.cell(4 + 2 * i, 5).value = '标准差'
    kk = 0
    for k in keys:

        sheet1.merge_cells(start_row=kk * 2 + 3, start_column=4,
                           end_row=kk * 2 + 4, end_column=4)
        sheet1.cell(kk * 2 + 3, 4).value = k
        logger.info(k)
        title = f'{DID[did]} - {k}'

        # Line
        ax = None
        legend = []
        for v, df in all_data_frames.items():
            if not ax:
                ax = df.plot(y=[k], grid=True, kind='line', figsize=(10, 5), title=title,
                            xlabel='Round', ylabel='Time(ms)')
            else:
                df.plot(y=[k], grid=True, kind='line', figsize=(10, 5), title=title, xlabel='Round',
                        ylabel='Time(ms)', ax=ax)
            legend.append(f'{v} - {k}')
        ax.legend(legend)
        fig = ax.get_figure()
        plt.gca().set_ylim(bottom=0)
        fig.savefig(os.path.join(result_path(), f'Line_{title}.png'))
        images.append(f'{build_url}artifact/result/Line_{urllib.parse.quote(title)}.png')
        plt.close(fig)

        # Bar
        df_max = DataFrame()
        vv = 0
        for v, df in data_frames.items():
            df_max[v] = df.head(n=min_length)[k].values
            df2 = df_max[v].describe().round(decimals=2)
            sheet1.cell(3 + kk * 2, 6 + vv).value = df2[1]
            sheet1.cell(4 + kk * 2, 6 + vv).value = df2[2]
            vv = vv + 1
        kk = kk + 1
        df_bar = df_max.describe().round(decimals=2)
        logger.info(df_bar.to_string())
        ax = df_bar.loc[['mean', 'std']].plot(kind='bar', rot=0, figsize=(10, 5), title=title)
        if df_bar.iat[1, 0]:
            ax.text(-0.175, df_bar.iat[1, 0] * 1.005, str(df_bar.iat[1, 0]))
        if df_bar.iat[1, 0]:
            ax.text(0.0625, df_bar.iat[1, 1] * 1.005, str(df_bar.iat[1, 1]))
        if df_bar.iat[1, 0]:
            ax.text(0.85, df_bar.iat[2, 0] * 1.005, str(df_bar.iat[2, 0]))
        if df_bar.iat[1, 0]:
            ax.text(1.082, df_bar.iat[2, 1] * 1.005, str(df_bar.iat[2, 1]))
        fig = ax.get_figure()
        fig.savefig(os.path.join(result_path(), f'Bar_{title}.png'))
        images.append(f'{build_url}artifact/result/Bar_{urllib.parse.quote(title)}.png')
        plt.close(fig)
        if k == 'T1':
            ret = df_bar.iloc[1, 1] - df_bar.iloc[1, 0]
            result.append(round(ret, 2))
        elif k == 'T2':
            ret = df_bar.iloc[1, 1] - df_bar.iloc[1, 0]
            result.append(round(ret, 2))
        elif k == 'T2 End':
            ret = df_bar.iloc[1, 1] - df_bar.iloc[1, 0]
            result.append(round(ret, 2))
        else:
            pass

    logger.info(f'T1, T2, T2End result: {str(result)}')
    if not result:
        raise SystemError
    xlsx = f'{DID[did]}-' + did + '-result.xlsx'
    workbook.save(os.path.join(result_path(), xlsx))
    csv.append(f'{build_url}artifact/result/{urllib.parse.quote(xlsx)}')
    ret_dict = {'result': result[-1], 'images': images, 'csv': csv}
    logger.info(json.dumps(ret_dict))
    ret_file = os.path.join(all_result_path, f'{DID[did]}-{did}.json')
    with open(ret_file, 'w') as f:
        json.dump(ret_dict, f)
    if not os.path.exists(ret_file):
        logger.error(f'{ret_file} not exists.')
        send_message([], f'{build_url} {ret_file} not exists.')
    return result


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


def callback(callback_id, build_url, result, images, csv):
    if int(callback_id) == 0:
        return
    data = {
        "id": int(callback_id),
        "resultStatus": result,
        "issueUrl": {"crashCount": 0, "crashDetails": "[]"},
        "reportUrl": build_url,
        "ext_info": {
            "taskDesc": "启动速度性能测试",
            "result": {
                "csv": csv,
                "images": images
            },
            "time": {
                "startTime": "2021-06-29 17:10:00",
                "stopTime": "2021-06-29 17:22:00",
                "runTime": 1
            }
        }
    }
    url = 'https://zerox.sankuai.com/zerox/api/resultCallBack'
    resp = HttpClient.post(url=url, headers={'Content-type': 'application/json'}, data=data)
    logger.debug(json.dumps(resp))
    if resp['code'] != '200':
        send_message([], f'ZeroX回调异常:{json.dumps(resp)}, [Build|{build_url}]')


def send_result(ret, did, versions, notifiers, build_url, message):
    stage = []
    for r in ret:
        if r > 0:
            diff = f'增加了{abs(r)}ms'
        else:
            diff = f'减少了{abs(r)}ms'
        stage.append(diff)
    send_message(notifiers,
                f'{message}-启动性能测试结果:\n在移动设备{DID[did]}上，与{versions[0]}相比，{versions[1]}\n'
                f'T1阶段启动耗时{stage[0]}；\n'
                f'T2阶段启动耗时{stage[1]}；\n'
                f'T2结束点启动耗时{stage[2]}。\n'
                f'[详细结果|{build_url + "artifact/result/"}]')


def ensure_dirs():
    shutil.rmtree('result', ignore_errors=True)
    # 将报告文件拷贝到 result 目录中
    shutil.copytree('msc-report-list/build', 'result')

def main():
    try:
        parser = argparse.ArgumentParser(description='run list performance test')
        parser.add_argument('--count', help='test count', default='1', required=True)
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
        parser.add_argument('--description', help='description', required=False)
        parser.add_argument('--container-url', help='description', required=False)
        parser.add_argument('--pageType', help='description', required=False)
        parser.add_argument('--nanoJobId', help='同步 nano 任务状态', required=False)
        parser.add_argument('--env', help='nano 环境', required=False, default="prod")
        parser.add_argument('--branch', help='执行分支', required=False, default="master")
        parser.add_argument('--platform', help='系统', required=False)
        parser.add_argument('--task-type', help='任务类型', default="normal", required=False)
        parser.add_argument('--scheduler-job-id', help='定时任务id', required=False, default='')

        args = parser.parse_args()
        ensure_dirs()
        save_params_file(args)
        message_receivers = args.message_receivers.strip().split(',')

        # 添加缺失的逻辑来处理包URL和MSC bundle URL的互相赋值
        if (not args.base_package_url or not args.test_package_url) and args.base_msc_bundle_url and args.test_msc_bundle_url:
            args.base_package_url = args.test_package_url = args.test_package_url if args.test_package_url else args.base_package_url
        elif (not args.base_msc_bundle_url or not args.test_msc_bundle_url) and args.base_package_url and args.test_package_url:
            args.base_msc_bundle_url = args.test_msc_bundle_url = args.test_msc_bundle_url if args.test_msc_bundle_url else args.base_msc_bundle_url

        osType = ''
        if args.platform:
            osType = args.platform
        else:
            if args.device_id in ANDROID_DEVICE_TYPE_DIC.keys():
                osType = ANDROID_PLATFORM
            else:
                osType = IOS_PLATFORM

        base_flag = True
        if not args.base_package_url and not args.base_msc_bundle_url:
            base_flag = False
            packages = [(TEST_GROUP, args.test_package_url, args.test_msc_bundle_url)]
        else:
            packages = [(TEST_GROUP, args.test_package_url, args.test_msc_bundle_url),
            (BASE_GROUP, args.base_package_url, args.base_msc_bundle_url)]
        versions = [j.split("/")[-1] for i, j, k in packages]
        test_name = "未知设备"
        if osType == ANDROID_PLATFORM:
            test_name = os.popen(
                "adb -s %s shell getprop ro.product.model" % args.device_id).read().strip().replace(" ", "-")
        else:
            info = os.popen(
                "tidevice --udid %s info" % args.device_id).readlines()
            for i in range(0, len(info)):
                if info[i].__contains__('MarketName'):
                    test_name = (info[i].split(':')[-1]).replace("\n", "").replace(" ", "")
        # nano 任务开始
        if args.nanoJobId:
            logger.info("上报任务开始")
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_start()
        send_message(message_receivers, f'MSC 性能测试开始，移动设备：{test_name}，对比测试的版本：{"，".join(versions)}。'
                    f'[日志信息|{args.build_url + "console"}]')
        if osType == ANDROID_PLATFORM:
            all_devices = os.popen("adb devices").read()
            if args.test_package_url.endswith(".apk") is False:
                gl.add_exception("parameter_error", "参数错误，实验包不是 apk 链接")
            if base_flag:
                the_revised_dict = set_base_bundle_url("android", args.base_msc_bundle_url)
                write_list_json_data("android", the_revised_dict)
        else:
            all_devices = os.popen("idevice_id -l").read()
            if "resign" not in args.test_package_url:
                gl.add_exception("parameter_error", "参数错误，实验包不是重签名包")
            if args.test_package_url.endswith(".ipa") is False:
                gl.add_exception("parameter_error", "参数错误，实验包不是 ipa 链接")
            if base_flag:
                the_revised_dict = set_base_bundle_url("ios", args.base_msc_bundle_url)
                write_list_json_data("ios", the_revised_dict)
        if args.device_id in all_devices:
            logger.info(f"设备在线 {args.device_id}")
        else:
            gl.add_exception("device_offline", "测试设备不在线")
        if not args.case_name:
            gl.add_exception("parameter_error", "没有获取到执行的case name")
        if not args.test_msc_bundle_url:
            gl.add_exception("parameter_error", "执行的test的MSC页面url为空")
        if base_flag:
            if osType == ANDROID_PLATFORM:
                if args.base_package_url.endswith(".apk") is False:
                    gl.add_exception("parameter_error", "参数错误，对照包不是 apk 链接")
            else:
                if "resign" not in args.base_package_url:
                    gl.add_exception("parameter_error", "参数错误，对照包不是重签名包")
                if args.base_package_url.endswith(".ipa") is False:
                    gl.add_exception("parameter_error", "参数错误，对照包不是 ipa 链接")
        if os.path.exists(os.path.abspath(os.path.dirname(__file__)) + "/images"):
            shutil.rmtree(os.path.abspath(os.path.dirname(__file__)) + "/images")
        if os.path.exists(os.path.abspath(os.path.dirname(__file__)) + "/logs"):
            shutil.rmtree(os.path.abspath(os.path.dirname(__file__)) + "/logs")
        run_test(args.device_id, packages, args.enable_perfetto, args.sleep_time, args.trace_duration,
                args.case_name, args.description, args.count, args.container_url)
        #测试未停止才做处理数据的工作
        gl.should_throw_exception()
        metrics_result_path = os.path.join("result", "metrics_result.json")
        if os.path.exists(metrics_result_path):
            try:
                os.remove(metrics_result_path)
                logger.info(f"成功清除 {metrics_result_path}")
            except Exception as e:
                logger.error(f"清除 {metrics_result_path} 失败: {e}")

        '''Todo:数据处理
        cal_result()
        tags = {}
        tags["device"] = args.device_id
        base_logs = ','.join(get_all_files(get_project_path() + BASE_RESULT_FILE_PATH, [], LOG_FILE_NAME))
        test_logs = ','.join(get_all_files(get_project_path() + TEST_RESULT_FILE_PATH, [], LOG_FILE_NAME))
        base_logs = base_logs if base_logs else "null"
        test_logs = test_logs if test_logs else "null"
        os.system("node msc-report/report-generator/index.js %s/result/" % (
        get_project_path(), base_logs, test_logs, LOG_FILE_NAME))

        time_manager.report_time(tags)

        print("test data rate", gl.TEST_DATA_RATE)
        min_data_rate = gl.TEST_DATA_RATE
        if base_flag:
            print("base data rate", gl.BASE_DATA_RATE)
            if gl.BASE_DATA_RATE < min_data_rate:
                min_data_rate = gl.BASE_DATA_RATE
        if base_flag:
            print("data rate: 对照组:", gl.BASE_DATA_RATE, " 实验组:", gl.TEST_DATA_RATE)
        else:
            print("data rate: 实验组:", gl.TEST_DATA_RATE)
        if min_data_rate < 0.9:
            gl.add_exception("data_rate_lower", "fail in data rate less 90%.")
        '''

        # single_ret = analyze_data(args.device_id, versions, packages, all_result_path, args.build_url, args.count)
        # send_result(single_ret, args.device_id, versions, message_receivers, args.build_url, message)
        # result_list, result, images, csv = final_result(all_result_path)
        # if args.enable_perfetto.lower() == 'true':
        #    analyze_trace(packages)
    except Exception as e:
        logger.error(f'长列表测试出现异常 {e}')
        if len(gl.ERROR_TYPE) == 0:
            gl.add_exception("unknown_error", "test finally failed.")
        else:
            raise SystemError
    finally:
        '''
        should_report = True
        report_key = ""
        tags = {}
        has_exception = len(gl.ERROR_TYPE) > 0
        if has_exception:
            should_report, report_key = gl.should_report_exception()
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
        '''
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
        file_url = upload_result("result", f'{job_name}-{args.description}-{osType}-{deviceTypeForId(args.device_id)}-{args.build_number}-{current_date}', FileType.Directory)
        try:
            # 只删除 result 目录下的 images 和 logs 文件夹
            for sub_dir in ['images', 'logs']:
                    dir_to_delete = os.path.join("result", sub_dir)
                    if os.path.exists(dir_to_delete):
                        shutil.rmtree(dir_to_delete)
                        logger.info("成功删除 '%s' 文件夹", dir_to_delete)
            logger.info("成功清理 'result' 目录下的 images 和 logs 文件夹")
        except Exception as e:
            logger.error("删除 'result' 目录下的 images 和 logs 文件夹失败: %s", e)
        success = True
        info = ""
        if len(gl.ERROR_TYPE) == 0:
            info = 'MSC 性能测试结束。执行成功🎉🎉，移动设备：' + test_name + '，对比测试的版本：' + "，".join(versions) + '。'
        elif 'message_receivers' in vars().keys():
            success = False
            info = 'MSC 性能测试结束。执行失败❌，移动设备：' + test_name + '，对比测试的版本：' + "，".join(versions) + '。' \
                    + '[日志信息|' + args.build_url + 'console]'
        else:
            success = False
            message_receivers = ["cuimaiqin", "wangbo69", "dongxiaoyu02"]
            info = 'MSC 性能测试结束。执行失败❌'
        if args.nanoJobId:
            logger.info("上报任务结束")
            NanoAPI(args.env, int(args.nanoJobId), args.device_id, args.build_url).task_end({
                "status" : 1 if success else 0,
                "reason": "执行成功" if success else "执行失败",
                "result": 1 if success else 0,
                "archiveUrl": file_url
            })
        info = info + f'[归档文件|{file_url}]'
        logger.info(f"大象通知：{info}")
        send_message(message_receivers, f'{info}')
        '''
        # 对于不上报的错误类型，仍触发任务失败
        if has_exception and (gl.should_interrupt_exception(report_key) is False):
            raise gl.ERROR_TYPE[report_key]
        '''

if __name__ == '__main__':
    print('执行参数: ' + ' '.join(['"' + x + '"' for x in sys.argv]))
    main()
