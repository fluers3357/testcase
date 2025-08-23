# @Time    : 2022/04/01
# @Author  : Cui Maiqin
from threading import Thread
import traceback
from zipfile import error

import mpium
from hypium import BY

import monitor
import time
import os
from MSCTest.Performance.common_data import commonData
from constant import *
from tidevice._usbmux import Usbmux
from tidevice._device import Device
import shutil
import re
from MSCTest.Performance.test_helper import TestHelper
from MSCTest.Performance.util import get_target_query
from constant import APP_ID_PARAM, CHECK_UPDATE_URL_PARAM, ENABLE_TIMER_MODE_KEY, MSC_VERSION_PARAM, PAGE_PATH_PARAM, ENABLE_MULTI_PROCESS_PARAM, APP_MOCK_UID_PARAM, USE_MTWEBVIEW_PARAM
from constant import ENABLE_TIMER_MODE_KEY
import urllib.parse
from exception import TimeoutException
from is_white import is_white_img
from util.perf_api import PerfAPI
from case.common_func import *
import json
from MSCTest.Performance.horn_config import *
from util.test_logger import logger
from urllib.parse import quote, quote_plus
import subprocess

class StartUpHarmonyTest(mpium.MiniTest, commonData, TestHelper):
    """
    性能测试 启动suite
    """

    IS_EOF = False
    ENV_CONFIG_FLAG = False
    FP_FSP_END_LOG = []
    IS_JS_ERROR = False
    IMAGE_PATH = None
    phaseList = {}


    def setUp(self):
        self.log_file = None
        self.set_up_test_helper()
        self.logging_harmony: bool = False
        self.harmony_log_process: Thread = None
        self.IS_EOF = False
        self.process = None
        self.enableTimerMode = self.CONFIG[ENABLE_TIMER_MODE_KEY] if ENABLE_TIMER_MODE_KEY in self.CONFIG else self.isEnableRecordScreenMode()
        self.FP_FSP_END_LOG = []
        # 缺省设置为MSC/MMP的FFP匹配正则，测试native页面不能使用
        self.FP_PATTERN = HARMONY_FP_PATTERN
        self.FFP_PATTERN = HARMONY_FFP_MSC_LOG_PATTERN
        self.FFP_NATIVE_LOG_PATTERN = HARMONY_FFP_NATIVE_LOG_PATTERN
        self.PERF_END_LOG = HARMONY_PERF_END_LOG
        self.FP_FSP_END_LOG.extend([self.FP_PATTERN, self.PERF_END_LOG, self.FFP_PATTERN])
        # 提交前恢复注释
        self.click_popups()
        # 暂时注释
        if self._testMethodName != "test_env_config":
            self.begin_listen_log("BasePreloadedApp")
        time.sleep(2)


    def isUseMTWebView(self):
        return get_target_query(self.CONFIG.project_path, USE_MTWEBVIEW_PARAM, 'false') == 'true'


    def openUrl(self, url):
        logger.info("打开的页面跳链：" + url)
        """通过跳链打开一个页面或者触发某个动作"""
        # os.system(f'''adb shell "am start -a android.intent.action.VIEW -d '{url}' -p 'com.sankuai.meituan'"''')
        self.native.connection.send("MSCNative.openUrl", {"url": url})


    def openUrlAndWaitLog(self, url, wait_logs=None, sleep_time=None):
        """打开跳链对应的页面并等待指定的日志出现，不会抓取FP、FFP、FSP等日志"""
        enableLogWait = wait_logs is not None and len(wait_logs) > 0
        if enableLogWait:
            self.set_wait_logs(wait_logs)
        try:
            if enableLogWait:
                self.begin_listen_log()
            self.openUrl(url)
            if enableLogWait:
                self.wait_until_log_collect()
        finally:
            if sleep_time is not None:
                time.sleep(sleep_time)
            if enableLogWait:
                self.end_listen_log()

    def startToLogTrace(self):
        if self.platform == 'android':
            self.sendActionCommand('com.meituan.msc.perf.start')

    def openTestTargetPage(self, url, wait_logs=None, sleep_time=None, disablePerfetto=False):
        """打开目标页面"""
        # 开始记录Trace
        if self.platform == 'android':
            disablePerfetto = '/mmp' in url
        self.startToLogTrace()
        # 由于 _init_minium 操作是同步的，等它操作完，已经进入页面了，这时已经丢了一波日志了，所以需要提前设置等待的日志
        enableLogWait = wait_logs is not None and len(wait_logs) > 0
        if enableLogWait:
            self.set_wait_logs(wait_logs)
        try:
            self.clear_grab_logs()
            self.grab_and_save_metrics_value('FP', self.FP_PATTERN)
            self.grab_and_save_metrics_value('FFP', self.FFP_PATTERN)
            self.grab_and_save_metrics_value('appId', APP_ID_PATTERN)
            # self.grab_and_save_metrics_value('yx_renderEnd', '.*"yx_renderEnd".*"ph":"I".*"ts":\s*([.\d]+)')

            if self.enableTimerMode:
                # 开始录屏
                self.start_recording_screen()
                # 有录屏，多等一秒
                time.sleep(1)
                # 收集时间点数据
                self.grab_and_save_metrics_value('timer_mode_info.FSP_start_time', '.*FSP start time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FSP_end_time', '.*FSP end time: ([\d:.]+)')
                self.grab_and_save_metrics_value('twimer_mode_info.FP_start_time', '.*FP start time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FP_end_time', '.*FP end time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FFP_start_time', '.*FFP start time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FFP_end_time', '.*FFP end time: ([\d:.]+)')
            if enableLogWait:
                self.begin_listen_log()
            self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, url)
            # if enableLogWait:
            #     self.wait_until_log_collect()
        finally:
            if sleep_time is not None:
                time.sleep(sleep_time)
            if self.platform == 'android':
                self.sendActionCommand('com.meituan.msc.perf.generateTraceFile', {'generateChromeJsonFile': True, 'disablePerfetto': disablePerfetto})
            if self.enableTimerMode:
                # 保存录屏数据
                screen_record_file = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round), "record.mp4")
                os.makedirs(os.path.dirname(screen_record_file), exist_ok=True)
                self.stop_recording_screen(screen_record_file)
                self.screen_record_file = screen_record_file
            if enableLogWait:
                self.end_listen_log()

    def isEnableMultiProcess(self):
        return get_target_query(self.getTargetPageUrl(), ENABLE_MULTI_PROCESS_PARAM, 'false') == 'true'

    def isEnableRecordScreenMode(self):
        return get_target_query(self.getTargetPageUrl(), "recordScreen", 'false') == 'true'

    def getAppMockUid(self):
        return get_target_query(self.getTargetPageUrl(), APP_MOCK_UID_PARAM, None)


    def callSystemCommand(self, cmd):
        logger.info('call system command:' + cmd)
        os.system(cmd)

    def splitFFPTags(self, str):
        variables = {}
        regex = r"\s*([^,{]+)\s*=\s*([^,}]+)\s*"
        matches = re.findall(regex, str)
        for match in matches:
            try:
                variables[match[0]] = match[1]
            except:
                continue
        valueMatch = re.search(r"FFP, value: (\d+)", str)
        if valueMatch:
            variables['FFPValue'] = float(valueMatch.group(1))
        return variables

    lastFFPLog = None

    def collectLog(self, data):
        """
        获取前端日志监听的回调函数
        """
        log = data
        print("log----------------",log)
        if re.match(self.FFP_PATTERN, log):
            self.IMAGE_PATH = self.capture(FFP_PNG_NAME)
            logger.info("debug 开始处理阶段耗时")
            # 临时兼容ffp维度过多导致日志折行的问题
            self.lastFFPLog = log
        else:
            if self.lastFFPLog is not None:
                log = self.lastFFPLog + log
                self.ffpTags = self.splitFFPTags(log)
                self.lastFFPLog = None
        if "isFatal=true" in data:
            logger.info(f"抛出异常")
            raise Exception("JS Error 异常：" + data)
            # self.IS_JS_ERROR = True
        self.on_log_collect(log)
        return True

    def begin_listen_log(self, keyword=None):
        self.on_begin_listen_log()
        if self.platform == 'harmony':
            if self.logging_harmony:
                return
            else:
                dirName = self.wrap_filename("logcat")
                if not os.path.exists(dirName):
                    os.makedirs(dirName)
                fileName = os.path.join(self.wrap_filename("logcat"), LOG_FILE_NAME)
                self.logging_harmony = True
                p = Thread(target=self.listen_harmony_log, args=(self.CONFIG.device_id, fileName, keyword))
                p.start()
                self.logger.info("日志开始监听")
                print(p)
                self.harmony_log_process = p
                time.sleep(2)  # 开始监听日志需要花些时间，避免漏掉日志，延迟 2s 后执行后面逻辑
        else:
            raise Exception(f'不支持的platform{self.platform}')

    def listen_harmony_log(self, udid, logFile, keyword=None):
        self.logger.info("init device ok")
        self.logger.info(logFile)
        self.execute_command(f"hdc -t {udid} shell hilog  -L I  ",logFile)
        if os.path.exists(logFile):
            self.logger.info("监听日志操作执行成功")
            # 持续监听日志
            try:
                with open(logFile, 'r', encoding='utf-8', errors='ignore') as file:
                    while True:
                        if not self.logging_harmony:
                            file.close()
                            return
                        # 读取日志输出
                        line_str = file.readline()
                        if not line_str:
                            time.sleep(1)
                            continue
                        self.on_log_collect(line_str)  # 收集到日志的回调，用于等待日志

            except Exception as e:
                self.logger.error(f"监听日志过程中发生错误: {e}")
        else:
            self.logger.info("监听日志操作执行失败")


    def execute_command(self,command, logfile):
        self.log_file = open(logfile, "w")
        self.process = subprocess.Popen(command, shell=True, stdout=self.log_file)


    def handleReloadQuery(self, url):
        # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
        if 'reload=true' in url:
            return re.sub("&reload=true[^&]*", '&reload=false', url)
        else:
            return url + '&reload=false'

    def end_listen_log(self):
        if self.platform == 'harmony':
            if self.logging_harmony:
                # 关闭日志监听
                self.logging_harmony = False
                self.log_file.close()
                if self.harmony_log_process is not None:
                    # 等待日志监听线程结束
                    print("harmony_log_process")
                    self.process.terminate()
                    self.harmony_log_process.join()
                    self.harmony_log_process = None
                    print("关闭线程")
        else:
            raise Exception(f'不支持的platform: {self.platform}')
        self.on_end_listen_log()

    def grepValeFromFile(self, file, key, pattern, handler=None):
        """从指定文件中匹配指定的正则，并提取第一个值存到self中"""
        if not os.path.exists(file):
            logger.error(f"从{file}抓取日志失败: 文件不存在")
            return
        # 读取文件
        with open(file, 'r') as fh:
            for line in fh:
                match = re.match(pattern, line)
                if match:
                    value = match.group(1)
                    if handler:
                        value = handler(value)
                    self.update_grad_value(key, value)
                    logger.info(f"从{file}抓取日志成功, 模式: {pattern}, 抓取到的值: {value}, 日志内容: {line}")

    def handlePhase(self, data):
        PHASE_DIC = {
            'ffpStartTS + FFPValue - startActivityTime': '路由起点 -> FFPEnd',
            'WebviewFirstInit': 'WebviewFirstInit',
            'MTWebViewType': 'MTWebView类型',
            'isMTWebViewPreload': 'isMTWebViewPreload',
            'lastRenderTime - ffpStartTS': '路由起点 -> lastRenderTime',
            'receive_first_render - ffpStartTS': '路由起点 -> receive_first_render',
            'ffpStartTS + FFPValue - receive_first_render': 'receive_first_render -> FFP',
            'lastRenderTime - receive_first_render': 'receive_first_render -> lastRenderTime',
            'ffpStartTS - startActivityTime': '路由 -> 秒开起点',
            'pageStartTime - startActivityTime': '路由 -> 页面开始',
            'routeToPrefetch': '页面开始 -> 发起网络请求',
            'sg_perf_api_end - prefetchStartTime': '数据预拉取',
            'sg_perf_handle_data_end - sg_perf_api_end': '数据处理',
            'ffpStartTS + FFPValue - sg_perf_handle_data_end': '开始渲染  -> FFP',
            'listFirstLoad': '长列表创建 -> 长列表appendData完成',
            'listFirstLoadToFFP': '长列表appendData完成 -> 秒开'
        }
        if not self.isMMPPage():
            PHASE_DIC.update({
                # 'yx_preSetData - pageStartTime': 'FP起点 -> yx_preSetData',
            })
        else:
            PHASE_DIC.update({
                # 'yx_preSetData - newRouteStart': 'FP起点 -> yx_preSetData',
            })
        return calculatePhaseValues(PHASE_DIC, data)

    def tearDown(self):
        logger.info("执行到tearDown------------------------")
        result = {
            'FP': None,
            'FSP': None,
            'FFP': None,
            'phaseList': {}
        }
        if self.IMAGE_PATH is None:
                self.capture(FFP_PNG_NAME)
        self.dump_metrics_value(result)
        case_name = self._testMethodName
        if case_name != "test_env_config":
            # 暂时注释
            self.end_listen_log()
            case_exp = self.CASE_DICT[case_name]
            result['ffpTags'] = {}
            result["case"] = case_name
            result["group"] = self.CONFIG.group
            result["round"] = self.CONFIG.round
            result["scene"] = case_exp
            # result["phaseList"] = self.phaseList
            # # 从self对象的成员变量中计算阶段耗时
            # result["phaseList"].update(self.handlePhase({**result, **result['ffpTags']}))

            output_dir_child_fils = {
                'logcat_path': 'container_time.log',
                'screen_shot_path': FFP_PNG_FILE_NAME,
                'log_path': self._log_filename
            }
            for key, path in output_dir_child_fils.items():
                result[key] = os.path.join(self.CONFIG.group, "round%02d" % self.CONFIG.round, path)
            result["in_data_rate"] = True
            if self.crash_list.__len__() > 0:
                result["error_type"] = 'crash'
                result['error_info'] = self.crash_list
            if self.IS_JS_ERROR:
                addValueToDic(result, 'error_type', "js_error")
            if self.IS_EOF:
                addValueToDic(result, 'error_type', "read_EOF")
            # 丰富异常详细信息
            error_info = self._get_error_info()
            if error_info is not None:
                sys_info, error_stage = error_info
                if sys_info is not None:
                    print(sys_info)
                    e_type, e_value, e_traceback = sys_info
                    error_detail = {}
                    error_detail['type'] = e_type.__name__
                    error_detail["message"] = str(e_value.args[0]) if len(e_value.args) > 0 else ""
                    error_detail["stack"] = traceback.format_exception(e_type, e_value, e_traceback)
                    result['error_detail'] = error_detail
                    result['error_type'] = error_detail['type']
            if hasattr(self, 'trace_log_file'):
                result['traceLogFile'] = self.trace_log_file
            if hasattr(self, 'perfetto_trace_file'):
                result['perfettoTraceFile'] = self.perfetto_trace_file
            result["success"] = True
            hasFSPOrFFP = result["FSP"] is not None or result["FFP"] is not None

            if "error_type" in result.keys():
                result["success"] = False
                should_in_data_rate = False
                for type in result["error_type"].split(","):
                    if type not in ["TimeoutException", "timeout", "js_error", "crash", "value_invalid", "white_screen", "MiniTimeoutError",
                                    "hasFFP is False", "hasFSPOrFFP is False", "MiniAppError" , "AssertionError"]:
                        should_in_data_rate = True
                result["in_data_rate"] = should_in_data_rate
                logger.error(f'执行失败， 不统计该次执行结果 {result["error_type"]}')
            tags = {}
            if not result['success']:
                tags["status"] = "fail"
                if self.IMAGE_PATH is None:
                    capture_params = f"{FFP_PNG_NAME}, {self.CONFIG.device_id}, {self.platform}"
                    self.capture(capture_params)
            else:
                tags["status"] = "success"
            self.capture("finish")
            self.write_data(result)


    def write_data(self, result):
        self.write_file(result)

    def click_by_text(self, text):
        try:
            if self.native.hypium.check_component_exist(BY.text(text), expect_exist=True, wait_time=3):
                self.native.hypium.touch(BY.text(text), wait_time=3)
        except Exception as e:
            logger.info('弹窗不存在，无需点击')

    def click_popups(self):
        """处理可能出现的弹窗"""
        try:
            self.click_by_text("稍后")
            self.click_by_text("同意")
            self.click_by_text("去开启")
            self.click_by_text("仅使用期间允许")
            for i in range(2):
                self.click_by_text("允许")
        except Exception as e:
            logger.info("弹窗不存在，无需点击")

    def login(self):
        login_path = 'imeituan://www.meituan.com/msc?appId=003f9bc374244937&targetPath=%2Fpages%2Forder%2Findex%3Fto%3D2'
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, login_path)
        try:
            # 先检查是否已经登录
            if self.is_logged_in():
                logger.info("用户已登录，无需再次登录")
                return
            
            username = "14000382711"
            pwd = "mt14000382711"
            time.sleep(2)

            self.click_by_text("密码登录")
            time.sleep(2)

            username_comp = self.native.hypium.find_component(BY.type("TextInput"))
            self.native.hypium.input_text(username_comp, username)
            logger.info("输入账号完成")
            time.sleep(1)

            pwd_comp = self.native.hypium.find_all_components(BY.type("TextInput"), 1)
            self.native.hypium.touch(pwd_comp)
            logger.info("点击密码输入框")
            time.sleep(1)

            self.native.hypium.input_text(pwd_comp, pwd)
            logger.info("输入密码完成")
            time.sleep(1)

            self.native.hypium.touch((97, 1309))
            logger.info("点击同意用户协议")
            time.sleep(1)

            self.click_by_text("登录")
            time.sleep(1)
            logger.info("登录成功")
        except Exception as e:
            logger.info(f"登录过程中出现异常: {str(e)}")
            logger.info("账号已登录或登录失败")
        

    '''
        正式运行前，提前运行当前case配置对应的环境、登录、处理弹窗
    '''
    def test_env_config(self):
        logger.info('test_env_config begin')

        self.ENV_CONFIG_FLAG = True
        time.sleep(5)
        self.click_popups()

        # 通过打开订单页 唤出登录页  
        # project_path = self.CONFIG.project_path.replace('imeituan://www.meituan.com/msc/profiler', 'imeituan://www.meituan.com/msc')
        time.sleep(3)
        print("=======点击登录======")
        for i in range(2):
            self.login()
        logger.info("完成执行test_env_config")


    def handleHornConfigFromOpenUrl(self, config, key):
        enable = get_target_query(self.CONFIG.project_path, key)
        if enable:
            self.mockHorn(config, key, enable)

    def handleUseMSC(self):
        enable = get_target_query(self.CONFIG.project_path, "useMSC")
        appId = get_target_query(self.CONFIG.project_path, "appId")
        targetAppId = get_target_query(self.CONFIG.project_path, "targetAppId") or appId
        if enable == 'true':
            # mmp to msc
            self.mockHorn("msc_mmp_routing_converter_config", appId, '{"appId":"' + targetAppId + '","appLifeCyclePersist":true}')
        elif enable == 'false':
            # msc to mmp
            self.mockHorn("msc_mmp_routing_converter_config", appId, '{}')

    def mockHorn(self, config, key, value):
        horn_config = '[{"type":"' + config + '","key":"' + key + '","value":' + value + ',"persisted":true}]'
        self.sendActionCommand('com.meituan.msc.dev.mockHorn', {'config': horn_config})

    def env_config(self, url, waitLogs=[]):
        self.openUrlAndWaitLog(url, waitLogs)


    def get_log_time(self, keyword):
        filepath = os.path.join(self.wrap_filename("logcat"), LOG_FILE_NAME)
        with open(filepath, 'r',encoding='latin-1') as file:
            log_text = file.read()
        lines = log_text.split('\n')
        matching_lines = [line for line in lines if keyword in line]
        if matching_lines:
            match = re.search(r'\d{2}:\d{2}:\d{2}\.\d{3}', matching_lines[-1])
            if match:
                return match.group(0)
        return None


    def test_cold_start(self):
        """
        冷启动
        """
        logger.info("开始执行冷启动")
        project_path = self.CONFIG.project_path.replace('imeituan://www.meituan.com/msc/profiler', 'imeituan://www.meituan.com/msc')
        self.native.stop_wechat()
        time.sleep(3)
        logger.info("完成退出app")
        # 启动首页
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name)
        time.sleep(8)
        # 在这里处理project_path  查找reload=false 替换为reload=true 如果没有这个参数则拼接上reload=true
        logger.info(f"处理前的 project_path: {project_path}")
        if re.search(r"reload=false", project_path):
            project_path = re.sub(r"reload=false", "reload=true", project_path)
            logger.info(f"将 reload=false 替换为 reload=true: {project_path}")
        elif not re.search(r"reload=true", project_path):
            # 如果 URL 中已经有参数，用 '&' 连接；否则用 '?' 连接
            if '?' in project_path:
                project_path += "&reload=true"
            else:
                project_path += "?reload=true"
            logger.info(f"添加 reload=true: {project_path}")
        else:
            logger.info(f"project_path 已包含 reload=true，无需修改: {project_path}")
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, project_path)
        time.sleep(10)

    def test_all_goods_env_config(self):
        """
        全部商品页预启动环境准备
        """
        logger.info("test_all_goods_env_config begin")
        self.ENV_CONFIG_FLAG = True
        if self.platform == 'iOS':
            self.set_wait_logs(["launch perf test env config"])
            self.begin_listen_log()
            logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
            self.openUrl(self.CONFIG.pre_launch_url)
            hornConfig = FSP_CONFIG
            self.native.connection.send("MSCNative.modifyHorn", {"hornConfig": json.loads(hornConfig)})
            # 固定业务 widget 跳链
            hornConfig = IOS_ALL_GOODS_CONFIG
            self.native.connection.send("MSCNative.modifyHorn", {"hornConfig": json.loads(hornConfig)})
            self.wait_until_log_collect()
            logger.info("test_env_config end")
            self.end_listen_log()
        else:
            logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
            self.openTestTargetPage(self.CONFIG.pre_launch_url)
            # 由于端上和脚本代码存在版本不匹配的问题，先用sleep实现
            time.sleep(2)

    def test_native_env_config(self):
        """
        native 预启动环境准备
        """
        self.ENV_CONFIG_FLAG = True
        logger.info("test_native_env_config begin")
        self.openUrl(self.CONFIG.project_path)
        time.sleep(10)  # 兼容首次打开页面时间过长

    def test_all_goods_cold_start(self):
        """
        全部商品页冷启动
        """
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = self.ios_case_base_url() + "&operationList=clearSD,loadMeta,loadBase,startTest,modifyVolume"
            logger.info(f"cold start url: {url}")
            self.env_config(url, [f"perf test appId:{app_id} fetch mainPackage success",
                                 f"perf test appId:{app_id} fetch foundation success",
                                 f"perf test appId:{app_id} fetch subPackage success"])
            time.sleep(2)
        else:
            url = f"imeituan://www.meituan.com/msc/debug?msc_perf_test=true"
            logger.info(f"cold prepare url: {url}")
            self.openUrl(url)
            time.sleep(2)
            self.set_should_not_appear_logs(['preload engine end:', 'preloadBiz engine end:', 'reuse preload runtime:'])
        self.openUrl('imeituan://www.meituan.com/takeout/supermarket/flashbuy/home?navigate_type=102620&category_text=%E8%B6%85%E5%B8%82%E4%BE%BF%E5%88%A9&search_category_type=102130&needlocate=1')
        time.sleep(4)

        if self.CONFIG.container_url:
            logger.info(f"使用 container_url {self.CONFIG.container_url}")
            self.CONFIG.project_path = self.CONFIG.container_url
        self.openTestTargetPage(self.CONFIG.project_path, self.FP_FSP_END_LOG)


    def test_native_start(self):
        """
        native 页面冷启动
        """
        self.FFP_PATTERN = self.FFP_NATIVE_LOG_PATTERN
        if self.platform == 'iOS':
            url = self.ios_case_base_url() + "&operationList=clearSD,startTest,modifyVolume"
            logger.info(f"cold start url: {url}")
            self.env_config(url)
        else:
            pass
        time.sleep(25)
        self.openTestTargetPage(self.CONFIG.project_path, [self.FFP_PATTERN], 2)

    def sendActionCommand(self, action, params=None):
        commands = ['adb', 'shell', 'am', 'broadcast', '-p', 'com.sankuai.meituan', '-a', action]
        if params is not None:
            for k, v in params.items():
                if k is None or v is None:
                    continue
                if type(v) is int:
                    commands.extend(['--ei', k, v])
                elif type(v) is bool:
                    commands.extend(['--ez', k, 'true' if v else 'false'])
                else:
                # elif type(v) is str:
                    # 将 "转换为 \"
                    escapeList = ['[', ']', '{', '}', ',', '"']
                    for e in escapeList:
                        v = v.replace(e, '\\' + e)
                    # v = ''.join(['\\' + x for x in v])
                    commands.extend(['-e', k, v])
        logger.info(f'发送广播: subprocess.run({commands})')
        p = subprocess.run(commands, capture_output=True, text=True)
        logger.info(f'结果: {p.stdout}')


    def test_all_goods_pre_hot_start(self, prepareUrlExtraQuery=None, waitLogs=[]):
        """
        全部商品页预热启动
        """
        url = self.CONFIG.project_path
        self.FP_FSP_END_LOG = self.FP_FSP_END_LOG
        enableTimerMode = self.CONFIG[ENABLE_TIMER_MODE_KEY] if ENABLE_TIMER_MODE_KEY in self.CONFIG else None
        match_res = re.match(r".*\bmscVersion=([^&]*).*", url)
        base_sdk_version = match_res.group(1) if match_res is not None else ''
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = self.ios_case_base_url() + "&operationList=loadMeta,loadBase,clearSD,clearPreload,preloadEngine,startTest,modifyVolume&enablePreload=false"
            logger.info(f"pre hot url: {url}")
            self.env_config(url, [f"preload engine end: {base_sdk_version}",
                                 f"perf test appId:{app_id} fetch mainPackage success",
                                 f"perf test appId:{app_id} fetch foundation success",
                                 f"perf test appId:{app_id} fetch subPackage success"])
            self.openUrl('imeituan://www.meituan.com/takeout/supermarket/flashbuy/home?navigate_type=102620&category_text=%E8%B6%85%E5%B8%82%E4%BE%BF%E5%88%A9&search_category_type=102130&needlocate=1')
            time.sleep(4)
            # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
            self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
            if self.CONFIG.container_url:
                logger.info(f"使用 container_url {self.CONFIG.container_url}")
                self.CONFIG.project_path = self.CONFIG.container_url
            self.openTestTargetPage(self.CONFIG.project_path, [*self.FP_FSP_END_LOG, f"use preload engine"])
        elif self.platform == 'android':
            match_res = re.match(r".*\bmscVersion=([^&]*).*", 'imeituan://www.meituan.com/msc?appId=app_1659346066362&checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2Fc66e6c49fd1b9e80382b92a9df2104d5.json&mscVersion=1.0.6.60')
            base_sdk_version = match_res.group(1) if match_res is not None else ''
            url = f"imeituan://www.meituan.com/msc/debug?msc_preload_base_version={base_sdk_version}&msc_enable_timer_mode={enableTimerMode or ''}&{prepareUrlExtraQuery or ''}"
            logger.info(f"pre hot url: {url}")
            # 删掉目标页面中的reload参数
            self.openUrl('imeituan://www.meituan.com/takeout/supermarket/flashbuy/home?navigate_type=102620&category_text=%E8%B6%85%E5%B8%82%E4%BE%BF%E5%88%A9&search_category_type=102130&needlocate=1')
            time.sleep(4)
            # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
            self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
            if base_sdk_version:
                end_log = ["[MSC][Preload]preload engine end: " + base_sdk_version]
                logger.info(f"pre hot end log: {end_log}")
                self.openTestTargetPage(url, end_log)
            else:
                self.openUrl(url)
                # 没有指定版本号，睡眠2s够了
                time.sleep(2)

            # 由于 _init_minium 操作是同步的，等它操作完，已经进入页面了，这时已经丢了一波日志了，所以需要提前设置等待的日志
            self.set_wait_logs([*self.FP_FSP_END_LOG, f"use preload engine , version: {base_sdk_version}"] + waitLogs)
            self.begin_listen_log()
            if self.CONFIG.container_url:
                self.CONFIG.project_path = self.CONFIG.container_url
            self.openUrl(self.CONFIG.project_path)
            self.wait_until_log_collect()
        self.end_listen_log()

    def test_cold_start_clean(self):
        """
        冷启动，清除缓存
        """
        logger.info("开始执行冷启动")

        


    def test_pre_hot_start(self, prepareUrlExtraQuery=None, waitLogs=[]):
        """
        预热启动
        """
        logger.info("开始执行pre_hot_start")
        project_path = self.CONFIG.project_path.replace('imeituan://www.meituan.com/msc/profiler', 'imeituan://www.meituan.com/msc')
        self.native.stop_wechat()
        time.sleep(3)
        logger.info("完成退出app")
        # 启动首页
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name)
        time.sleep(8)
        # 在这里处理project_path  查找reload=true 替换为reload=false 如果没有这个参数则不做修改，默认不加reload就是false
        logger.info(f"处理前的 project_path: {project_path}")
        if re.search(r"reload=true", project_path):
            project_path = re.sub(r"reload=true", "reload=false", project_path)
            logger.info(f"将 reload=true 替换为 reload=false: {project_path}")
        else:
            logger.info(f"project_path 未包含 reload=true，无需修改: {project_path}")

        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, project_path)
        time.sleep(10)

    def test_business_pre_hot_start(self):
        """
        业务预热场景(暂时跳过，业务预热场景release包openUrl如何使用)
        """
        time.sleep(10)
        logger.info("business_pre_hot_start")
        time.sleep(3)
        print("开始跳转")
        project_path = self.CONFIG.project_path
        project_path = project_path.replace('imeituan://www.meituan.com/msc/profiler', 'imeituan://www.meituan.com/msc')
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, project_path)
        time.sleep(15)

    def test_hot_start(self):
        """
        保活启动
        """
        logger.info("开始执行保活启动 keep_alive_start")
        project_path = self.CONFIG.project_path
        project_path = project_path.replace('imeituan://www.meituan.com/msc/profiler', 'imeituan://www.meituan.com/msc')
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, project_path)
        time.sleep(5)
        self.native.hypium.go_back()
        time.sleep(2)
        # 在这里处理project_path  查找reload=true 替换为reload=false 如果没有这个参数则拼接上reload=false
        logger.info(f"处理前的 project_path: {project_path}")
        if re.search(r"reload=true", project_path):
            project_path = re.sub(r"reload=true", "reload=false", project_path)
            logger.info(f"将 reload=true 替换为 reload=false: {project_path}")
        elif not re.search(r"reload=false", project_path):
            # 如果 URL 中已经有参数，用 '&' 连接；否则用 '?' 连接
            if '?' in project_path:
                project_path += "&reload=false"
            else:
                project_path += "?reload=false"
            logger.info(f"添加 reload=false: {project_path}")
        else:
            logger.info(f"project_path 已包含 reload=false，无需修改: {project_path}")
        
        self.native.hdc.start_app(self.native.bundle_name, self.native.ability_name, project_path)
        logger.info("重新进入小程序")
        time.sleep(10)

    def test_cache_render_command_start(self):
        """
        缓存渲染指令模式
        """
        if self.platform == 'android':
            self.test_pre_hot_start(prepareUrlExtraQuery="msc_render_cache_mode=true", waitLogs=['成功执行缓存的渲染指令'])
        else:
            raise Exception('不支持的平台')


    def test_preload_shop_hot_start(self, prepareUrlExtraQuery=None, waitLogs=[]):
        """
        闪购购物车保活预热启动
        """
        args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
        task_type = args_info["task_type"]
        prefetch_log = ''
        # if task_type == 'weekly':
        #     prefetch_log = 'prefetch success'
        url = self.CONFIG.project_path
        match_res = re.match(r".*\bmscVersion=([^&]*).*", url)
        base_sdk_version = match_res.group(1) if match_res is not None else ''
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = self.ios_case_base_url() + "&operationList=loadMeta,loadBase,clearSD,clearPreload,preloadShop,preloadEngine,startTest,modifyVolume"
            logger.info(f"跳转预启动页面 {url}")
            self.env_config(url, [f"preload engine end: {base_sdk_version}",
                                 f"preload shop end",
                                 f"perf test appId:{app_id} fetch mainPackage success",
                                 f"perf test appId:{app_id} fetch foundation success",
                                 f"perf test appId:{app_id} fetch subPackage success"])
            # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
            self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
            self.openTestTargetPage(self.CONFIG.project_path, [*self.FP_FSP_END_LOG, f"use preload engine", f"use reused engine", prefetch_log])
        elif self.platform == 'android':
            url = f"imeituan://www.meituan.com/msc/debug?msc_preload_base_version={base_sdk_version}&{prepareUrlExtraQuery or ''}"
            logger.info(f"pre hot url: {url}")

            if base_sdk_version:
                end_log = ["Preload Debug: [MSC][Preload]preload engine end: " + base_sdk_version]
                logger.info(f"pre hot end log: {end_log}")
                self.openUrlAndWaitLog(url, end_log)
                time.sleep(25)
            else:
                self.openUrl(url)
                # 没有指定版本号，睡眠2s够了
                time.sleep(2)

            # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
            self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
            waitLogs = waitLogs + [*self.FP_FSP_END_LOG, f"use preload engine , version: {base_sdk_version}", "runtimeSource=basePreload", prefetch_log]
            if self.CONFIG.round > 0:
                # 首次启动不检查
                waitLogs = waitLogs + [ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN]
            self.openTestTargetPage(self.CONFIG.project_path, waitLogs)
        self.end_listen_log()

    def test_preload_shop_cold_start(self):
        """
        闪购购物车保活冷启动
        """
        args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
        task_type = args_info["task_type"]
        prefetch_log = ''
        # if task_type == 'weekly':
        #     prefetch_log = 'prefetch success'
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = self.ios_case_base_url() + "&operationList=clearSD,preloadShop,loadMeta,loadBase,startTest,modifyVolume"
            logger.info("cold start url: {url}")
            self.env_config(url, [f"preload shop end",
                                f"perf test appId:{app_id} fetch mainPackage success",
                                f"perf test appId:{app_id} fetch foundation success",
                                f"perf test appId:{app_id} fetch subPackage success"])
            self.openTestTargetPage(self.CONFIG.project_path,
                                    [*self.FP_FSP_END_LOG, f"use reused engine", prefetch_log])
        else:
            self.set_should_not_appear_logs(['preload engine end:', 'preloadBiz engine end:', 'reuse preload runtime:'])
            time.sleep(25)
            self.openTestTargetPage(self.CONFIG.project_path, [*self.FP_FSP_END_LOG, prefetch_log])


    def test_pre_hot_start_warn(self):
        """
        预热启动波动告警
        """
        url = self.CONFIG.project_path
        match_res = re.match(r".*\bmscVersion=([^&]*).*", url)
        base_sdk_version = match_res.group(1) if match_res is not None else ''
        app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
        url = self.ios_case_base_url() + f"&operationList=loadResponse,loadMeta,loadBase,clearPreload,preloadEngine,startTest,modifyVolume"
        logger.info(f"pre hot url: {url}")
        self.env_config(url, [f"preload engine end: {base_sdk_version}",
                                f"perf test appId:{app_id} fetch mainPackage success",
                                f"perf test appId:{app_id} fetch foundation success",
                                f"perf test appId:{app_id} fetch subPackage success"])
        time.sleep(10)
        # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
        self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
        self.openTestTargetPage(self.CONFIG.project_path, [*self.FP_FSP_END_LOG, f"use preload engine"])


    def getTargetPageUrl(self):
        if self.CONFIG.container_url:
            # 将 self.CONFIG.project_path 中的 checkUpdateUrl 参数和 mscVersion 参数放到 self.CONFIG.container_url 中
            checkUpdateUrl = get_target_query(self.CONFIG.project_path, CHECK_UPDATE_URL_PARAM, '')
            appId = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            mscVersion = get_target_query(self.CONFIG.project_path, MSC_VERSION_PARAM, '')
            target_path = get_target_query(self.CONFIG.project_path, PAGE_PATH_PARAM, '')
            url = self.CONFIG.container_url
            if '?' not in url:
                url += "?"
            else:
                url += "&"
            return url + f"{CHECK_UPDATE_URL_PARAM}={checkUpdateUrl}&{APP_ID_PARAM}={appId}&{MSC_VERSION_PARAM}={mscVersion}&{PAGE_PATH_PARAM}={target_path}"
        else:
            return self.CONFIG.project_path


    def isMSCPage(self):
        return 'msc' in self.CONFIG.project_path

    def isMMPPage(self):
        return 'mmp' in self.CONFIG.project_path

    def is_logged_in(self):
        """
        检测用户是否已登录
        """
        try:
            is_profile_exist = self.native.hypium.check_component_exist(
                BY.text("待付款"), 
                expect_exist=True, 
                wait_time=1
            )
            
            if is_profile_exist:
                logger.info("检测到待付款，用户已登录")
                return True
            else:
                logger.info("未检测到待付款，用户未登录")
                return False
        except Exception as e:
            logger.warning(f"检测登录状态时出错: {str(e)}")
            # 出错时默认为未登录，以确保会尝试登录
            return False


