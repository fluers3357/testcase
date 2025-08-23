# !/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/4/11 8:30 下午
# @Author  : siyue
# @Site    : 
# @File    : common_func.py
# @Software: PyCharm
import logging
from functools import reduce
import os
import math
import subprocess
import requests
import re
from MSCTest.Performance.common_data import commonData
from constant import *
import shutil
from util.json_helper import loadJsonFromFile, dumpJsonToFile
from monitor import *
import numpy as np
import gl
from util.test_logger import logger
from util.s3_service import *
import json
from util.process_phase_data import *
from util.nano_api import NanoAPI
import traceback
from MSCTest.Performance.generate_trace_file import generate_trace_file
from util.dx_message import send_message


def calculatePhaseValues(phaseConfig, variables):
    phaseList = {}
    for item, title in phaseConfig.items():
        parts = item.split(' ')
        parts = list(filter(None, parts))
        value = 0
        is_valid = False
        method = "plus"
        for part in parts:
            if part in variables:
                if method == "plus":
                    try:
                        value += float(variables[part])
                        is_valid = True
                    except:
                        pass
                elif method == "sub":
                    try:
                        value -= float(variables[part])
                        is_valid = True
                    except:
                        pass
                elif method == "divide":
                    try:
                        value /= float(variables[part])
                        is_valid = True
                    except:
                        pass
                elif method == "multiply":
                    try:
                        value *= float(variables[part])
                        is_valid = True
                    except:
                        pass
            elif part == '+':
                method = "plus"
            elif part == '-':
                method = "sub"
            elif part == '/':
                method = "divide"
            elif part == '*':
                method = "multiply"
        if is_valid:
            phaseList[title] = value
    return phaseList

def rewrite_file(file_path, content):
    if os.path.exists(file_path) is False:
        logger.warning(f"rewrite_file fail file_path:{file_path} not exist")
        return False
    try:
        file = open(file_path, 'w')
        file.write(content)
    except Exception as e:
        logger.warning(f"rewrite_file exception:{e}, file_path:{file_path}")
    finally:
        file.close()
    return True

def param_valid(param):
    if param and len(param) > 0:
        return True
    return False

def transferStrToJson(str):
    if isinstance(str, dict):
        return str
    if param_valid(str) is False:
        return None
    try:
        return json.loads(str)
    except Exception as e:
        raise Exception("json 解析出错", e)

def upload_result(file_path, name, fileType):
    file_url = upload_file(file_path, name, fileType)
    return file_url

def calculateMetricsStatData(data):
    newData = [x for x in data if x]
    if len(newData) <= 0:
        return {
            'avg': 0,
            'cv': 0,
            'count': 0,
            'data': []
        }
    avg = reduce(lambda acc, cur: acc + cur, newData, 0) / len(newData)
    cv = math.sqrt(reduce(lambda acc, cur: acc + math.pow(cur - avg, 2), newData, 0) / len(newData)) / avg
    return {
        'avg': avg,
        'cv': cv,
        'count': len(data),
        'data': newData
    }

def addValueToDic(dic, key, value, sep=","):
    if key in dic.keys():
        dic[key] = dic[key] + sep + value
    else:
        dic[key] = value
    return dic

def get_case_id(case_name):
    case_id_dic = {
        "test_cold_start" : 0,
        "test_hot_start": 1,
        "test_pre_hot_start": 2,
        "test_business_pre_hot_start": 3,
        "test_native_start": 4,
        "test_preload_shop_hot_start": 5,
        "test_preload_shop_cold_start": 6,
        "test_msc_list" : 7,
        "test_pre_hot_start_warn" : 8
    }
    return case_id_dic[case_name]

def deviceTypeForId(device_id):
    deviceType = ''
    if device_id in IOS_DEVICE_TYPE_DIC.keys():
        deviceType = IOS_DEVICE_TYPE_DIC[device_id]
    if not deviceType and device_id in ANDROID_DEVICE_TYPE_DIC.keys():
        deviceType = getAndroidDeviceType(device_id)
    if device_id in HARMONY_DEVICE_TYPE_DIC.keys():
        deviceType = HARMONY_DEVICE_TYPE_DIC[device_id]
    return deviceType

def get_project_path():
    return os.path.abspath(os.path.dirname(os.path.dirname(__file__)))

def recevice_log(round=None, filepath=None):
    if filepath is not None:
        path = filepath
    else:
        path = "/data/app/el2/100/base/com.sankuai.hmeituan/temp/cips/common/msc_log/assets/"
    command = "hdc shell ls -lt "+path+" | awk 'NR==2{print $NF}' | tr -d '\r\n'"
    result = os.popen(command).read().strip()
    logger.info('日志文件名：'+result)
    path_all = path+result
    if round == None:
        i = "default"
    else:
        i = round
    f"{get_result_path()}/full_log_{i}.log"
    commond2 = f"hdc file recv {path_all} {get_result_path()}/full_log_{i}.log"
    result = os.system(commond2)
    logging.info(result)
    return result == 0

def get_result_path():
    return os.path.join(os.path.abspath(os.path.dirname(os.path.dirname(__file__))), 'result')

def get_result_file_path(relative_file_path):
    return os.path.join(get_result_path(), relative_file_path)

def get_current_test_log(platform, group, count, case_name):
    crash_count = 0
    try:
        project_path = get_project_path()
        case_log_path = project_path + "/outputs"
        
        # 检查 outputs 目录是否存在
        if not os.path.exists(case_log_path):
            logger.warning(f"outputs 目录不存在: {case_log_path}")
            os.makedirs(case_log_path, exist_ok=True)
            logger.info(f"已创建 outputs 目录: {case_log_path}")
            return 0
            
        file_list = os.listdir(case_log_path) # 获取 outputs 下的所有文件
        file_list.sort()
        del file_list[-7:] # 去掉非执行日志，比如一些 css、js 资源文件
        last_time_path = ""
        for case_path in file_list:
            if os.path.isdir(os.path.join(case_log_path, case_path)) is False:
                continue
            if last_time_path == "":
                last_time_path = case_path
            try:
                if int(case_path) > int(last_time_path):
                    last_time_path = case_path
            except ValueError as e:
                logger.error(f"output 比较日期异常 {e}")
                continue
        all_case_path = case_log_path + "/" + last_time_path
        # 默认先做的是base 后做的是test
        base_path = project_path + BASE_RESULT_FILE_PATH
        test_path = project_path + TEST_RESULT_FILE_PATH
        result_path = None
        if group == PRE_LAUNCH_GROUP:
            result_path = project_path + PRE_LAUNCH_RESULT_FILE_PATH
        else:
            result_path = base_path if group == BASE_GROUP else test_path
        if os.path.exists(result_path) is False:
            os.makedirs(result_path, exist_ok=True)
        os.makedirs(result_path + "/round%02d" % count, exist_ok=True)
        list_all_case_path = os.listdir(all_case_path)
        if list_all_case_path.__contains__("launch_miniprogram_fail.png"):
            shutil.copy(all_case_path + "/" + "launch_miniprogram_fail.png", result_path + "/round%02d" % count)
        if list_all_case_path.__contains__("start_app_fail.png"):
            shutil.copy(all_case_path + "/" + "start_app_fail.png", result_path + "/round%02d" % count)
        # 启动App失败
        if list_all_case_path.__contains__("start_app_fail.json") and group != PRE_LAUNCH_GROUP:
            # 可能是建立连接失败  也可能是启动App失败
            current_crash_data = loadJsonFromFile(all_case_path + "/" + "start_app_fail.json")
            test_log_data = loadJsonFromFile(get_result_path() + "/fp_fsp_result.json", [])
            result = {'round': count, 'FP': None, 'FSP': None, 'FFP': None, 'group': group,
                      "appId": "", 'case': case_name, 'scene': commonData.CASE_DICT[case_name],
                      "success": False, "logcat_path": "",
                      "screen_shot_path": "", "log_path": "", "appVersion": "",
                      "appBuildNum": "", "msiSDKVersion": "", "containerSDKVersion": ""}
            if 'is_app_crash' in current_crash_data.keys():
                if current_crash_data['is_app_crash']:
                    logger.error("启动失败")
                    result['crash_type'] = "App start crash"
                    result['in_data_rate'] = False
                    result['crash_detail'] = current_crash_data['app_crash_info']
                    crash_count += 1
                else:
                    r = requests.get("http://mpium-server.sankuai.com/monitor/alive")
                    logger.info(f"连接结果 {r.status_code}")
                    if r.status_code == 200:
                        if r.json()['alive']:
                            result['error_type'] = "package connect fail"
                            result['in_data_rate'] = False
                        else:
                            result['error_type'] = "mpium connect fail"
                            result['in_data_rate'] = True
                    else:
                        result['error_type'] = "mpium connect fail"
                        result['in_data_rate'] = True
                    crash_count += 1
            else:
                result['error_type'] = "unknown reason"
                result['in_data_rate'] = True
                crash_count += 1
            test_log_data.append(result)
            dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
        else:
            for path in list_all_case_path:
                if os.path.isdir(os.path.join(all_case_path, path)):
                    case_data = os.listdir(os.path.join(all_case_path, path))
                    for log in case_data:
                        log_image_paths = []
                        for root, ds, fs in os.walk(os.path.join(all_case_path, path, log, "images")):
                            for file in fs:
                                file_path = os.path.join(root, file)
                                log_image_paths.append(file_path)
                        execute_log_path = os.path.join(all_case_path, path, log, "logcat", LOG_FILE_NAME)
                        log_json_path = os.path.join(all_case_path, path, log, "result.json")
                        log_path = os.path.join(all_case_path, path, log, "run.log")
                        for file_path in [*log_image_paths, execute_log_path, log_json_path, log_path]:
                            if os.path.exists(file_path):
                                if file_path.endswith(LOG_FILE_NAME) and platform == IOS_PLATFORM:
                                    res = subprocess.getoutput(f"cat {file_path} | unvis")
                                    rewrite_file(file_path, res)
                                shutil.copy(file_path, result_path + "/round%02d" % count)
                            else:
                                logger.warning(f"文件不存在 {file_path}")
                        if group == PRE_LAUNCH_GROUP:
                            # 预启动的数据不存储到 result 里面
                            return 0
                        if os.path.exists(log_json_path):
                            test_log_data = loadJsonFromFile(get_result_path() + "/fp_fsp_result.json", [])
                            current_crash_data = loadJsonFromFile(log_json_path)
                            # 没有log也没有图片 认为是case一开始就执行出错 需要在文件中追加 否则就在最后一次结果记录中添加
                            if len(log_image_paths) < 1 and not os.path.exists(execute_log_path):
                                if os.path.exists(log_path):
                                    shutil.copy(log_path, result_path + "/round%02d" % count)
                                if current_crash_data['is_error']:
                                    logger.error(f"执行出错，兜底空文件, data {test_log_data}")
                                    result = {'round': count, "error_type": current_crash_data['error_type'],
                                              "errors": current_crash_data['errors'], 'FP': None, 'FSP': None,
                                              'FFP': None, 'group': group,
                                              "appId": "", 'case': case_name, 'scene': commonData.CASE_DICT[case_name],
                                              "success": False, 'in_data_rate': True, "logcat_path": "",
                                              "screen_shot_path": "", "log_path": "", "appVersion": "",
                                              "appBuildNum": "", "msiSDKVersion": "", "containerSDKVersion": ""}
                                    test_log_data.append(result)
                                    dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
                            else:
                                if "'round': %d" % count not in str(test_log_data):
                                    logger.error(f"未成功记录第{count}次执行结果，兜底空文件, data {test_log_data}")
                                    result = {'round': count, 'FP': None, 'FSP': None, 'FFP': None, 'group': group,
                                              "appId": "", 'case': case_name,
                                              'scene': commonData.CASE_DICT[case_name],
                                              "success": False, 'in_data_rate': True, "logcat_path": "",
                                              "screen_shot_path": "", "log_path": "", "appVersion": "",
                                              "appBuildNum": "", "msiSDKVersion": "", "containerSDKVersion": ""}
                                    test_log_data.append(result)
                                if 'is_app_crash' in current_crash_data.keys() and current_crash_data[
                                        'is_app_crash']:
                                    result = {'crash_type': 'crash',
                                              'crash_detail': current_crash_data['app_crash_infos']}
                                    test_log_data[-1]['crash_info'] = result
                                    test_log_data[-1]['in_data_rate'] = False
                                    crash_count += 1
                                if 'is_error' in current_crash_data.keys() and current_crash_data['is_error']:
                                    test_log_data[-1]["error_type"] = current_crash_data['error_type']
                                    test_log_data[-1]["errors"] = current_crash_data['errors']
                                dumpJsonToFile(test_log_data, get_result_path() + "/fp_fsp_result.json")
    except Exception as e:
        logger.error(f"处理测试数据出现异常: {e}")
        traceback.print_exc()
    finally:
        return crash_count
    

def get_current_list_test_log(platform, group, count, case_name):
    try:
        project_path = get_project_path()
        
        # 构建新的nanolog路径
        log_type = "base" if group == BASE_GROUP else "test"
        nano_log_dir = os.path.join(project_path, f"result/nanolog/{log_type}_{count}")
        os.makedirs(nano_log_dir, exist_ok=True)

        # 获取outputs目录下最新的日志目录（保留原始逻辑）
        case_log_path = os.path.join(project_path, "outputs")
        file_list = os.listdir(case_log_path)
        file_list.sort()
        del file_list[-7:]  # 移除最后7个非日志项
        
        # 寻找最新日志目录
        latest_log_dir = ""
        for dir_name in file_list:
            dir_path = os.path.join(case_log_path, dir_name)
            if not os.path.isdir(dir_path):
                continue
            try:
                if not latest_log_dir or int(dir_name) > int(latest_log_dir):
                    latest_log_dir = dir_name
            except ValueError as e:
                logger.error(f"目录名转换数字异常: {e}")
                continue
                
        if not latest_log_dir:
            logger.error("未找到有效日志目录")
            return 0

        # 在最新目录中查找run.log
        src_log_dir = os.path.join(case_log_path, latest_log_dir)
        found_run_log = False
        
        # 递归搜索run.log文件
        for root, dirs, files in os.walk(src_log_dir):
            if "run.log" in files:
                src_run_log = os.path.join(root, "run.log")
                
                # 处理iOS日志
                if platform == IOS_PLATFORM:
                    try:
                        res = subprocess.getoutput(f"cat {src_run_log} | unvis")
                        rewrite_file(src_run_log, res)
                    except Exception as e:
                        logger.error(f"iOS日志处理失败: {e}")
                
                # 复制到目标路径
                try:
                    shutil.copy(src_run_log, nano_log_dir)
                    logger.info(f"成功复制run.log到 {nano_log_dir}")
                    found_run_log = True
                except Exception as e:
                    logger.error(f"文件复制失败: {e}")
                
        if not found_run_log:
            logger.warning(f"在 {src_log_dir} 中未找到run.log")

    except Exception as e:
        logger.error(f"处理日志出现未预期异常: {traceback.format_exc()}")
    
    return 0

def getAndroidDeviceType(device_id):
    return ANDROID_DEVICE_TYPE_DIC[device_id] if device_id in ANDROID_DEVICE_TYPE_DIC else "Unknown"

def save_params_file(args):
    data = vars(args)
    if args.test_package_url.split(".")[-1] == "apk":
        data["device_info"] = "Android " + getAndroidDeviceType(args.device_id) + " " + str(args.device_id)
    elif args.test_package_url.split(".")[-1] == "hap":
        data["device_info"] = "Harmony " + HARMONY_DEVICE_TYPE_DIC[args.device_id] + " " + str(args.device_id)
    else:
        data["device_info"] = "iOS " + IOS_DEVICE_TYPE_DIC[args.device_id] + " " + str(args.device_id)
    data["case_desc"] = data["case_name"] + " " + CASE_NAME_DICT[data["case_name"]]
    with open(PARAMS_FILE_PATH, 'a+', encoding="utf-8") as fp:
        json.dump(data, fp, indent=4, ensure_ascii=False)

def mk_new_file():
    fp = open("./result/fp_fsp_result.json", "a+", encoding="utf-8")
    fp.close()

def rename_result_file(group):
    logger.info(f'重命名 fp_fsp_result.json 文件')
    project_path = get_project_path()
    test_data_path = project_path + "/result/"
    original_file_path = test_data_path + "fp_fsp_result.json"
    if not os.path.exists(original_file_path):
        logger.error(f'没找到 fp_fsp_result.json 文件')
        mk_new_file()

    if group == BASE_GROUP:
        os.rename(original_file_path, test_data_path + BASE_RESULT_FILE_NAME)
    else:
        os.rename(original_file_path, test_data_path + TEST_RESULT_FILE_NAME)

def rename_result_file_harmony(group):
    logger.info(f'重命名 fp_fsp_result.json 文件')
    project_path = get_project_path()
    test_data_path = project_path + "/result/"
    original_file_path = test_data_path + "fp_fsp_result.json"
    if not os.path.exists(original_file_path):
        logger.error(f'没找到 fp_fsp_result.json 文件')
        mk_new_file()

    if group == BASE_GROUP:
        os.rename(original_file_path, test_data_path + BASE_RESULT_FILE_NAME)
        return test_data_path + BASE_RESULT_FILE_NAME
    else:
        os.rename(original_file_path, test_data_path + TEST_RESULT_FILE_NAME)
        return test_data_path + TEST_RESULT_FILE_NAME


def get_all_files(path, full_path_list, contain_str=""):
    """
    获取指定路径下多层目录内的所有文件全路径及文件名称
    :param path: 需获取文件的指定路径
    :return: 类型：list<str> ：多层目录下的，全部文件全路径
    """
    if not os.path.exists(path):
        return []
    all_file_list = os.listdir(path)
    all_file_list.sort()
    # 遍历该文件夹下的所有目录或文件
    for file in all_file_list:
        file_path = os.path.join(path, file)
        # 如果是文件夹，递归调用当前函数
        if os.path.isdir(file_path):
            full_path_list = get_all_files(file_path, full_path_list, contain_str)
        # 如果不是文件夹，保存文件路径及文件名
        elif os.path.isfile(file_path) and contain_str in file_path:
            full_path_list.append(file_path)
    return full_path_list


def rejectAbnormalData(originData):
    logger.info(f"原始数据共 {len(originData)} 个\n {originData}")
    if len(originData) <= 0:
        return set()
    percentile = np.percentile(originData, (25, 50, 75), interpolation='midpoint')
    logger.info(f"分位数：{percentile}")
    # 以下为箱线图的五个特征值
    Q1 = percentile[0]  # 上四分位数
    Q3 = percentile[2]  # 下四分位数
    IQR = Q3 - Q1  # 四分位距
    ulim = Q3 + 1.5 * IQR  # 上限 非异常范围内的最大值
    llim = Q1 - 1.5 * IQR  # 下限 非异常范围内的最小值
    logger.info(f"剔除异常数据上限 {ulim} 下限 {llim}")
    newData = []
    indexes = set()
    index = 0
    for i in range(len(originData)):
        if originData[i] is None or (llim < originData[i] and originData[i] < ulim):
            newData.append(originData[i])
            indexes.add(index)
        index = index + 1
    logger.info(f"清洗后数据共 {len(newData)} 个\n {newData}")
    if len(newData) <= 0:
        logger.info(f"使用原数据 {len(originData)} 个\n {originData}")
        return set(list(range(0, len(originData))))
    return indexes

def report_every_round_data(current_round_data, device_id):
    args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
    if "nanoJobId" not in args_info.keys() or args_info["nanoJobId"] == "":
        return
    perf_data = []
    duration_data = []
    round_index = current_round_data["round"]
    screenshotUrl = ""
    logcatUrl = ""
    logUrl = ""
    if len(current_round_data["screen_shot_path"]) > 0:
        screenshotUrl = upload_result(
            os.path.join(get_result_path(), current_round_data["screen_shot_path"]),
            f'{args_info["nanoJobId"]}-{deviceTypeForId(device_id)}-{current_round_data["group"]}-{round_index}-screenshot-{args_info["build_number"]}', FileType.File)
    if len(current_round_data["logcat_path"]) > 0:
        logcatUrl = upload_result(os.path.join(get_result_path(), current_round_data["logcat_path"]),
                                  f'{args_info["nanoJobId"]}-{deviceTypeForId(device_id)}-{current_round_data["group"]}-{round_index}-deviceLog--{args_info["build_number"]}', FileType.File)
    if len(current_round_data["log_path"]) > 0:
        logUrl = upload_result(os.path.join(get_result_path(), current_round_data["log_path"]),
                               f'{args_info["nanoJobId"]}-{deviceTypeForId(device_id)}-{current_round_data["group"]}-{round_index}-log-{args_info["build_number"]}', FileType.File)
    for perf_data_name in ["FP", "FSP", "FFP","FPS","scrollHitchRatio","minFPS"]:
        value = current_round_data.get(perf_data_name)
        if value is None:
            continue
        perf_data.append({
            "jobId": int(args_info["nanoJobId"]),
            "round": round_index,
            "deviceId": device_id,
            "groupType": current_round_data["group"],
            "startupName": perf_data_name,
            "startupTime": current_round_data[perf_data_name],
            "screenshotUrl": screenshotUrl,
            "logcatUrl": logcatUrl,
            "logUrl": logUrl,
            "status": 1 if current_round_data["success"] else 0,
            "isCount": 1
        })
    durationList = []
    if "trace_path" in current_round_data.keys():
        durationList = process_data(os.path.join(get_result_path(), current_round_data["trace_path"]))
    for duration in durationList:
        duration_data.append({
            "jobId": int(args_info["nanoJobId"]),
            "round": round_index,
            "deviceId": device_id,
            "groupType": current_round_data["group"],
            "taskName": duration["name"],
            "taskTime": duration["dur"],
            "batchName": duration["stage"]
        })
    if "nanoJobId" in args_info.keys():
        NanoAPI(args_info["env"]).upload_perf_data(perf_data)
        NanoAPI(args_info["env"]).upload_phase_data(duration_data)

def deal_trace_log(platform, group, round_data, handleJSONTrace=None):
    if 'round' in round_data.keys() and round_data['round'] is not None and round_data['round'] >= 0:
        destTraceFile = get_result_file_path('trace/' + group + ("/round%02d" % round_data['round']) + ".json")
        if platform == ANDROID_PLATFORM:
            # 处理JSON格式的Trace，这一操作比较耗时，需要选项控制
            if handleJSONTrace is True or 'perfettoTraceFile' not in round_data or not round_data['perfettoTraceFile']:
                # Perfetto Trace不存在的时候才生成 Chrome Json Trace
                if 'traceLogFile' in round_data and round_data['traceLogFile']:
                    logFile = get_result_file_path(round_data['traceLogFile'])
                    generate_trace_file(logFile, destTraceFile, perLogTag=None)
        elif platform == HARMONY_PLATFORM:
            logFile = f"{get_result_path()}/logs/{group}/full_log_%02d.log" % round_data['round']
            generate_trace_file(logFile, destTraceFile)
        else:
            logFile = get_result_file_path(round_data['logcat_path'])
            generate_trace_file(logFile, destTraceFile)
        if os.path.exists(destTraceFile):
            round_data['trace_path'] = os.path.relpath(destTraceFile, get_result_path())
        else:
            logger.warning(f"trace_path 不存在")
    else:
        logger.error(f"round 数据异常 {round_data}")


def deal_list_trace_log(platform, group, count):
    """
    处理列表测试的 trace 日志
    Args:
        platform: 平台类型 (android/ios)
        group: 组别 (base/test)
        count: 轮次计数
    """
    project_path = get_project_path()
    log_type = "base" if group == BASE_GROUP else "test"
    
    # 构建日志和trace目录路径
    log_dir = os.path.join(project_path, f"result/logs/{log_type}_{count}")
    trace_dir = os.path.join(project_path, f"result/trace/{log_type}_{count}")
    
    if not os.path.exists(log_dir):
        logger.error(f"日志目录不存在: {log_dir}")
        return
        
    # 确保trace目录存在
    os.makedirs(trace_dir, exist_ok=True)
    
    # 查找日志文件
    log_file = os.path.join(log_dir, "container_time.log")
    if not os.path.exists(log_file):
        logger.error(f"日志文件不存在: {log_file}")
        return
        
    # 生成目标trace文件路径
    dest_trace_file = os.path.join(trace_dir, "trace.json")
    
    # 根据平台选择不同的日志标记
    perf_log_tag = None if platform == ANDROID_PLATFORM else "MSC-I-perf"
    
    # 生成trace文件
    if generate_trace_file(log_file, dest_trace_file, perf_log_tag):
        logger.info(f"成功生成 trace 文件: {dest_trace_file}")
    else:
        logger.warning(f"生成 trace 文件失败")

def upload_result_from(deviceType, env="prod", filepath=""):
    if not os.path.exists(filepath):
        return
    result_data = loadJsonFromFile(filepath, None)
    if result_data is None or len(result_data) <= 0:
        return
    params = loadJsonFromFile(get_result_path() + "/params.json", {})
    perf_data = []
    for data in result_data:
        round_index = data["round"]
        for perf_data_name in ["FP", "FSP", "FFP"]:
            if data[perf_data_name] is None:
                continue
            perf_data.append({
                "jobId": int(params["nanoJobId"]),
                "round": round_index,
                "deviceId": params["device_id"],
                "groupType": data["group"],
                "startupName": perf_data_name,
                "isCount": 1 if data["canUseToAnalyze"] else 0
            })
    if "nanoJobId" in params.keys():
        NanoAPI(env).update_perf_data(perf_data)

def upload_data(deviceType, env="prod"):
    params = loadJsonFromFile(get_result_path() + "/params.json", {})
    if "nanoJobId" not in params.keys() or len(params["nanoJobId"]) <= 0:
        return
    upload_result_from(deviceType, env, get_result_file_path(BASE_RESULT_FILE_NAME))
    upload_result_from(deviceType, env, get_result_file_path(TEST_RESULT_FILE_NAME))

# 剔除会导致变异系数大的数据
def mark_valid_record(group, indexes, abandon_first_data=True, cv_threshold=0.15):
    result_file_name = TEST_RESULT_FILE_NAME if group == 'test' else BASE_RESULT_FILE_NAME
    result_file = get_result_file_path(result_file_name)
    if not os.path.exists(result_file):
        return
    result_data = loadJsonFromFile(result_file, None)
    if not result_data:
        return

    for round_data in result_data:
        round_data['canUseToAnalyze'] = round_data['success']
        round_data['effectCV'] = False

    # 剔除第一条数据
    if abandon_first_data and len(result_data) > 0:
        result_data[0]['canUseToAnalyze'] = False

    for i, round_data in enumerate(result_data):
        modify_index = i
        if abandon_first_data:
            modify_index = modify_index - 1
        if modify_index not in indexes:
            round_data['canUseToAnalyze'] = False

    # 剔除变异系数过大的数据
    for metrics_key in ('FP', 'FSP', 'FFP'):
        data = [(x[metrics_key], i) for i, x in enumerate(result_data) if x['canUseToAnalyze'] and x[metrics_key]]
        if len(data) <= 0:
            continue

        metricsStatData = calculateMetricsStatData([x for x, i in data])
        currentCV = metricsStatData['cv']
        while currentCV > cv_threshold:
            # 剔除一个最大值和一个最小值求看看哪个影响的值低
            maxValue = max(data)[0]
            minValue = min(data)[0]
            cvRemovedMaxValue = (calculateMetricsStatData([x for x, i in data if x != maxValue])['cv'], maxValue)
            cvRemovedMinValue = (calculateMetricsStatData([x for x, i in data if x != minValue])['cv'], minValue)
            (currentCV, toRemoveValue) = min((cvRemovedMaxValue, cvRemovedMinValue))
            data = [x for x in data if x[0] != toRemoveValue]

        # 修改这一轮数据的标志
        validIndexes = [i for x, i in data]
        for i, round_data in enumerate(result_data):
            if i not in validIndexes:
                round_data['effectCV'] = True
    dumpJsonToFile(result_data, result_file)

def rejectData(FP, FSP, FFP, indexes, group, abandon_first):
    newFP = []
    newFSP = []
    newFFP = []
    newIndexes = []

    FP_indexes = rejectAbnormalData(FP)
    FSP_indexes = rejectAbnormalData(FSP)
    FFP_indexes = rejectAbnormalData(FFP)
    result_indexes = set()
    common_count = len(FP_indexes & FSP_indexes & FFP_indexes)
    if common_count == len(indexes) or common_count > len(indexes) / 2:
        result_indexes = FP_indexes & FSP_indexes & FFP_indexes
    elif len(FP_indexes & FSP_indexes) < len(FFP_indexes) / 2:
        result_indexes = FFP_indexes
    else:
        result_indexes = FP_indexes & FSP_indexes

    for index in result_indexes:
        if index < len(FP):
            newFP.append(FP[index])
        if index < len(FSP):
            newFSP.append(FSP[index])
        if index < len(FFP):
            newFFP.append(FFP[index])
        newIndexes.append(indexes[index])
    mark_valid_record(group, newIndexes, abandon_first)
    return newFP, newFSP, newFFP

def cal_result(abandon_first):
    test_data_path = get_project_path() + "/result/"
    files = os.listdir(test_data_path)
    resultData = {
        BASE_GROUP: {},
        TEST_GROUP: {},
    }
    for file in files:
        if file == BASE_RESULT_FILE_NAME or file == TEST_RESULT_FILE_NAME:
            FP = []
            FSP = []
            FFP = []
            indexes = []
            count = 0
            success_count = 0
            data = loadJsonFromFile(test_data_path + file, [])
            group_name = "对照组" if file == BASE_RESULT_FILE_NAME else "实验组"
            logger.info(f"=== {group_name} 数据成功获取率计算过程 ===")
            
            if len(data) >= 1 and abandon_first:
                logger.info(f"统计数据时，丢弃第一条数据: {data[0]}")
                data = data[1:]
            
            logger.info(f"🔔🔔🔔开始统计 {group_name} 数据，共有 {len(data)} 轮数据🔔🔔🔔")
            
            # 对同一轮次的数据进行去重，只保留最后一次记录
            round_data_map = {}
            duplicate_count = 0
            
            for index, item in enumerate(data):
                round_num = item.get("round", "未知")
                if round_num in round_data_map:
                    duplicate_count += 1
                    prev_item = round_data_map[round_num]
                    logger.info(f"  发现第{round_num}轮重复数据，丢弃前一次结果:")
                    logger.info(f"    丢弃: {'成功' if prev_item['success'] else '失败'}")
                    logger.info(f"    保留: {'成功' if item['success'] else '失败'}")
                
                round_data_map[round_num] = item
            
            if duplicate_count > 0:
                logger.info(f"共发现 {duplicate_count} 条重复数据，已去重处理")
            
            # 按轮次排序，确保统计顺序正确
            unique_data = []
            for round_num in sorted(round_data_map.keys()):
                if isinstance(round_num, int) and round_num >= 0:  # 只处理有效轮次
                    unique_data.append(round_data_map[round_num])
            
            logger.info(f"去重后实际统计 {len(unique_data)} 轮数据")
            
            # 使用去重后的数据进行统计
            for index, item in enumerate(unique_data):
                round_num = item.get("round", "未知")
                is_success = item["success"]
                in_data_rate = item.get("in_data_rate", False)
                
                # 记录性能数据
                if is_success:
                    if item["FP"] is not None:
                        FP.append(item["FP"])
                    if item["FSP"] is not None:
                        FSP.append(item["FSP"])
                    if item["FFP"] is not None:
                        FFP.append(item["FFP"])
                    indexes.append(index)
                
                # 统计数据成功获取率
                if in_data_rate and round_num >= 0:
                    count += 1
                    status_text = "成功" if is_success else "失败"
                    error_info = ""
                    if not is_success and "error_type" in item:
                        error_info = f" (错误类型: {item['error_type']})"
                    elif not is_success and "error_detail" in item and "type" in item["error_detail"]:
                        error_info = f" (错误类型: {item['error_detail']['type']})"
                    
                    logger.info(f"  第{round_num}轮: {status_text}{error_info} - 已统计进数据获取率")
                    
                    if is_success:
                        success_count += 1
                else:
                    if round_num >= 0:
                        logger.info(f"  第{round_num}轮: 不统计进数据获取率 (in_data_rate=False)")
                    else:
                        logger.info(f"  预启动轮次(round={round_num}): 不统计进数据获取率")
                
                # 错误统计逻辑
                if "error_type" in item.keys():
                    for item_error in item["error_type"].split(","):
                        if file == BASE_RESULT_FILE_NAME:
                            if item_error in gl.BASE_CASE_ERROR.keys():
                                gl.BASE_CASE_ERROR[item_error] += 1
                            else:
                                gl.BASE_CASE_ERROR[item_error] = 1
                        else:
                            if item_error in gl.TEST_CASE_ERROR.keys():
                                gl.TEST_CASE_ERROR[item_error] += 1
                            else:
                                gl.TEST_CASE_ERROR[item_error] = 1
                                
                if "error_detail" in item.keys() and "type" in item["error_detail"].keys():
                    item_error = item["error_detail"]["type"]
                    if file == BASE_RESULT_FILE_NAME:
                        if item_error in gl.BASE_CASE_ERROR.keys():
                            gl.BASE_CASE_ERROR[item_error] += 1
                        else:
                            gl.BASE_CASE_ERROR[item_error] = 1
                    else:
                        if item_error in gl.TEST_CASE_ERROR.keys():
                            gl.TEST_CASE_ERROR[item_error] += 1
                        else:
                            gl.TEST_CASE_ERROR[item_error] = 1
            
            # 计算并输出数据成功获取率统计结果
            logger.info(f"=== {group_name} 数据获取率统计结果 ===")
            logger.info(f"成功轮次数: {success_count}")
            logger.info(f"总统计轮次数: {count}")
            
            
            group = ''
            if file == BASE_RESULT_FILE_NAME:
                group = 'base'
                if count == 0:
                    gl.BASE_DATA_RATE = 1.0
                    logger.info(f"对照组数据获取率: 100.000% (无有效统计数据，默认为100%)")
                else:
                    gl.BASE_DATA_RATE = float('{:.3f}'.format(float(success_count) / count))
                    percentage = gl.BASE_DATA_RATE * 100
                    logger.info(f"对照组数据获取率: {percentage:.1f}% ({success_count}/{count})")
            else:
                group = 'test'
                if count == 0:
                    gl.TEST_DATA_RATE = 1.0
                    logger.info(f"实验组数据获取率: 100.000% (无有效统计数据，默认为100%)")
                else:
                    gl.TEST_DATA_RATE = float('{:.3f}'.format(float(success_count) / count))
                    percentage = gl.TEST_DATA_RATE * 100
                    logger.info(f"实验组数据获取率: {percentage:.1f}% ({success_count}/{count})")
            
            logger.info(f"=== {group_name} 数据获取率计算完成 ===\n")


            FP, FSP, FFP = rejectData(FP, FSP, FFP, indexes, group, abandon_first)
            A = np.average(FP, axis=0) if len(FP) > 0 else float("nan")
            resultData[group]["FP"] = A
            S = np.std(FP, axis=0) if len(FP) > 0 else 0
            V = S / A
            FP_cv = '{:.3f}'.format(V)
            A = np.average(FSP, axis=0) if len(FSP) > 0 else float("nan")
            resultData[group]["FSP"] = A
            S = np.std(FSP, axis=0) if len(FSP) > 0 else 0
            V = S / A
            FSP_cv = '{:.3f}'.format(V)
            A = np.average(FFP, axis=0) if len(FFP) > 0 else float("nan")
            resultData[group]["FFP"] = A
            S = np.std(FFP, axis=0) if len(FFP) > 0 else 0
            V = S / A
            FFP_cv = '{:.3f}'.format(V)
            if len(FP) > 0:
                report_cv(FP_cv, "FP", len(FP))
            if len(FSP) > 0:
                report_cv(FSP_cv, "FSP", len(FSP))
            if len(FFP) > 0:
                report_cv(FFP_cv, "FFP", len(FFP))
            if float(FP_cv) > 0.15 or float(FSP_cv) > 0.15 or float(FFP_cv) > 0.15:
                error_str = ""
                if file == BASE_RESULT_FILE_NAME:
                    error_str = "对照组变异系数大于15%"
                else:
                    error_str = "实验组变异系数大于15%"
                error_str += ", FP变异系数为" + str(FP_cv) + ", FSP变异系数为" + str(FSP_cv) + ", FFP变异系数为" + str(FFP_cv)
                gl.add_exception("CV_higher", error_str)
    return resultData

def cal_result_list():
    result_file = get_result_path()
    test_filename = os.path.join(result_file, "result_test.json")
    filename = os.path.join(result_file, "fp_fsp_result.json")
    if os.path.exists(test_filename):
        cal_list_avg(filename, BASE_GROUP)
    else:
        cal_list_avg(filename, TEST_GROUP)
    
def cal_list_avg(filename, type):
    with open(filename, 'rb') as f:
        params = json.load(f)
    f.close()
    avg_data = []
    result_avg_item = {}
    for item_para in params:
        item = {}
        item["round"] = item_para[0]["round"]
        item["avg"] = item_para[0]["avg"]
        avg_data.append(item)
        for item_velocity in item["avg"].keys():
            if item_velocity == "all":
                continue
            if item_velocity in result_avg_item.keys():
                result_avg_item[item_velocity]["FPS_sum"] += item["avg"][item_velocity]["FPS_avg"] * item["avg"][item_velocity]["FPS_count"] 
                result_avg_item[item_velocity]["FPS_count"] += item["avg"][item_velocity]["FPS_count"]
                result_avg_item[item_velocity]["jsFPS_sum"] += item["avg"][item_velocity]["jsFPS_avg"] * item["avg"][item_velocity]["jsFPS_count"] 
                result_avg_item[item_velocity]["jsFPS_count"] += item["avg"][item_velocity]["jsFPS_count"]
                result_avg_item[item_velocity]["shadowFPS_sum"] += item["avg"][item_velocity]["shadowFPS_avg"] * item["avg"][item_velocity]["shadowFPS_count"] 
                result_avg_item[item_velocity]["shadowFPS_count"] += item["avg"][item_velocity]["shadowFPS_count"]
            else:
                result_avg_item[item_velocity] = {}
                result_avg_item[item_velocity]["FPS_sum"] = item["avg"][item_velocity]["FPS_avg"] * item["avg"][item_velocity]["FPS_count"] 
                result_avg_item[item_velocity]["FPS_count"] = item["avg"][item_velocity]["FPS_count"]
                result_avg_item[item_velocity]["jsFPS_sum"] = item["avg"][item_velocity]["jsFPS_avg"] * item["avg"][item_velocity]["jsFPS_count"] 
                result_avg_item[item_velocity]["jsFPS_count"] = item["avg"][item_velocity]["jsFPS_count"]
                result_avg_item[item_velocity]["shadowFPS_sum"] = item["avg"][item_velocity]["shadowFPS_avg"] * item["avg"][item_velocity]["shadowFPS_count"] 
                result_avg_item[item_velocity]["shadowFPS_count"] = item["avg"][item_velocity]["shadowFPS_count"]
    result_avg = {}
    result_avg["type"] = type
    sum_FPS = sum_FPS_count = sum_jsFPS = sum_jsFPS_count = sum_shadowFPS = sum_shadowFPS_count = 0
    for item in result_avg_item.keys():
        result_avg[item] = {}
        if item == "type":
            continue
        sum_FPS += result_avg_item[item]["FPS_sum"]
        sum_FPS_count += result_avg_item[item]["FPS_count"]
        sum_jsFPS += result_avg_item[item]["jsFPS_sum"]
        sum_jsFPS_count += result_avg_item[item]["jsFPS_count"]
        sum_shadowFPS += result_avg_item[item]["shadowFPS_sum"]
        sum_shadowFPS_count += result_avg_item[item]["shadowFPS_count"]
        if result_avg_item[item]["FPS_count"] != 0:
            result_avg[item]["FPS_avg"] = float('{:.3f}'.format(float(result_avg_item[item]["FPS_sum"]) / result_avg_item[item]["FPS_count"]))
        else:
            result_avg[item]["FPS_avg"] = -1
        result_avg[item]["FPS_count"] = result_avg_item[item]["FPS_count"]
        if result_avg_item[item]["jsFPS_count"] != 0:
            result_avg[item]["jsFPS_avg"] = float('{:.3f}'.format(float(result_avg_item[item]["jsFPS_sum"]) / result_avg_item[item]["jsFPS_count"]))
        else:
            result_avg[item]["jsFPS_avg"] = -1
        result_avg[item]["jsFPS_count"] = result_avg_item[item]["jsFPS_count"]
        if result_avg_item[item]["shadowFPS_count"] != 0:
            result_avg[item]["shadowFPS_avg"] = float('{:.3f}'.format(float(result_avg_item[item]["shadowFPS_sum"]) / result_avg_item[item]["shadowFPS_count"]))
        else:
            result_avg[item]["shadowFPS_avg"] = -1
        result_avg[item]["shadowFPS_count"] = result_avg_item[item]["shadowFPS_count"]
    result_avg["all"] = {}
    if sum_FPS_count !=0:
        result_avg["all"]["FPS_avg"] = float('{:.3f}'.format(float(sum_FPS) / sum_FPS_count))
        result_avg["all"]["FPS_count"] = sum_FPS_count
    else:
        result_avg["all"]["FPS_avg"] = -1
        result_avg["all"]["FPS_count"] = 0
        logger.error("没有获取到FPS")
    if sum_jsFPS_count !=0:
        result_avg["all"]["jsFPS_avg"] = float('{:.3f}'.format(float(sum_jsFPS) / sum_jsFPS_count))
        result_avg["all"]["jsFPS_count"] = sum_jsFPS_count
    else:
        result_avg["all"]["jsFPS_avg"] = -1
        result_avg["all"]["jsFPS_count"] = 0
        logger.error("没有获取到jsFPS")
    if sum_shadowFPS_count !=0:
        result_avg["all"]["shadowFPS_avg"] = float('{:.3f}'.format(float(sum_shadowFPS) / sum_shadowFPS_count))
        result_avg["all"]["shadowFPS_count"] = sum_shadowFPS_count
    else:
        result_avg["all"]["shadowFPS_avg"] = -1
        result_avg["all"]["shadowFPS_count"] = 0
        logger.error("没有获取到shadowFPS")
    result_avg["detail"] = avg_data
    result_file = get_result_path()
    filename = os.path.join(result_file, "result_avg.json")
    write_file(result_avg, filename)


def cal_metrics_result(group):
    result_file = get_result_path()
    filename = os.path.join(result_file, f"metrics_result_{group}.json")
    
    if os.path.exists(filename):
        with open(filename, 'rb') as f:
            params = json.load(f)
        f.close()
        print(params)
        total_result = {}
        total_result["avg_scrollWallTime"] = 0
        total_result["avg_frameCount"] = 0
        total_result["avg_slowTimeRatio"] = 0
        total_result["avg_scrollNormalFrameTime"] = 0
        total_result["avg_frameCountNew"] = 0
        total_result["avg_scrollHitchRatio"] = 0
        total_result["avg_frameDurationAvg"] = 0
        total_result["avg_criticalSlowTimeRatio"] = 0
        total_result["avg_fps"] = 0
        total_result["avg_normalFrameCostNanos"] = 0
        total_result["avg_longestJankTime"] = 0
        for item in params:
            total_result["avg_scrollWallTime"] += item["scrollWallTime"]
            total_result["avg_frameCount"] += item["frameCount"]
            total_result["avg_slowTimeRatio"] += item["slowTimeRatio"]
            total_result["avg_scrollNormalFrameTime"] += item["scrollNormalFrameTime"]
            total_result["avg_frameCountNew"] += item["frameCountNew"]
            total_result["avg_scrollHitchRatio"] += item["scrollHitchRatio"]
            total_result["avg_frameDurationAvg"] += item["frameDurationAvg"]
            total_result["avg_criticalSlowTimeRatio"] += item["criticalSlowTimeRatio"]
            total_result["avg_fps"] += item["fps"]
            total_result["avg_normalFrameCostNanos"] += item["normalFrameCostNanos"]
            total_result["avg_longestJankTime"] += item["longestJankTime"]
        length = len(params)
        total_result["avg_scrollWallTime"] = total_result["avg_scrollWallTime"] / length
        total_result["avg_frameCount"] = total_result["avg_frameCount"] / length
        total_result["avg_slowTimeRatio"] = total_result["avg_slowTimeRatio"] / length
        total_result["avg_scrollNormalFrameTime"] = total_result["avg_scrollNormalFrameTime"] / length
        total_result["avg_frameCountNew"] = total_result["avg_frameCountNew"] / length
        total_result["avg_scrollHitchRatio"] = total_result["avg_scrollHitchRatio"] / length
        total_result["avg_frameDurationAvg"] = total_result["avg_frameDurationAvg"] / length
        total_result["avg_criticalSlowTimeRatio"] = total_result["avg_criticalSlowTimeRatio"] / length
        total_result["avg_fps"] = total_result["avg_fps"] / length
        total_result["avg_normalFrameCostNanos"] = total_result["avg_normalFrameCostNanos"] / length
        total_result["avg_longestJankTime"] = total_result["avg_longestJankTime"] / length
        print(total_result)
        write_file(total_result, filename)

def write_file(data, filePath):
    result = loadJsonFromFile(filePath, [])
    result.append(data)
    dumpJsonToFile(result, filePath)

def send_message_to_admin(device_id, message):
    info = f'❌❌❌移动设备{device_id},{message}❌❌❌,执行失败❌。'
    send_message(["liushuai90"], info)
