# @Time    : 2022/04/01
# @Author  : Cui Maiqin
from threading import Thread
import traceback

import mpium
import monitor_mrn as monitor
import time
import os
from MSCTest.Performance.common_data import commonData
from constant import *
from tidevice._usbmux import Usbmux
from tidevice._device import Device
import shutil
import re
from MSCTest.Performance.test_helper import TestHelper
from MSCTest.Performance.util import get_target_query, unquote
from constant import APP_ID_PARAM, CHECK_UPDATE_URL_PARAM, ENABLE_TIMER_MODE_KEY, MSC_VERSION_PARAM, PAGE_PATH_PARAM, ENABLE_MULTI_PROCESS_PARAM, APP_MOCK_UID_PARAM, USE_MTWEBVIEW_PARAM
from constant import ENABLE_TIMER_MODE_KEY, MRN_BUNDLE_LOCK_URL
import urllib.parse
from util.appmock import MockUtil
from util.perf_api import PerfAPI
from case.common_func_mrn import *
from MSCTest.Performance.horn_config import *
from util.test_logger import logger
import subprocess
import sys
import mpium.framework.minitest as minium_test
import inspect
import wda
from appium.webdriver.appium_service import AppiumService
import random
import shutil
import time
from util.helper import get_available_port
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '../../mpium'))
class StartUpTest(mpium.MiniTest, commonData, TestHelper):
    """
    性能测试 启动suite
    """

    IS_EOF = False
    ENV_CONFIG_FLAG = False
    FP_FSP_END_LOG = []
    IS_JS_ERROR = False
    IMAGE_PATH = None
    phaseList = {}
    appium_service = None

    def ios_case_base_url(self):
        base_url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?"
        dest_url = urllib.parse.quote(self.CONFIG.project_path)
        base_url += "destMSCUrl=" + dest_url
        item_list = ["appId", "checkUpdateUrl", "pagePath", "mscVersion"]
        item_dic = {}
        for item in item_list:
            match_res = re.match(r".*[&?]+" + item + "=([^&]*).*", self.CONFIG.project_path)
            if match_res:
                item_dic[item] = match_res.group(1)
        for key in item_dic.keys():
            if item_dic[key]:
                base_url += "&" + key + "=" + item_dic[key]
        return base_url

    def getLockBundleVersion(self, url=None):
        """获取URL中的lock_bundle_version参数"""
        target_url = url if url else self.getTargetPageUrl()
        return get_target_query(target_url, 'lock_bundle_version', None)

    def generateLockBundleWaitLogs(self, url=None, is_hot_start=False):
        """生成锁包监测的等待日志列表"""
        lock_version = self.getLockBundleVersion(url)
        if not lock_version:
            return []
        
        wait_logs = []
        current_round = getattr(self.CONFIG, 'round', 0)
        
        if self.platform == 'android':
            # Android: 监测 "acquired successfully xxx 0.75.3" 格式的日志
            android_pattern = re.compile(f".*acquired successfully.*{re.escape(lock_version)}.*")
            wait_logs.append(android_pattern)
            logger.info(f"Android锁包监测: 等待日志包含 'acquired successfully' 和版本号 '{lock_version}'")
        elif self.platform == 'iOS':
            if current_round == 0 and not is_hot_start:
                # iOS第0次冷启动: 监测 "[MRN DEBUG] xxxx version: xxxx - lock acquired successfully"
                ios_first_pattern = re.compile(f".*\\[MRN DEBUG\\].*version:.*{re.escape(lock_version)}.*lock acquired successfully.*")
                wait_logs.append(ios_first_pattern)
                logger.info(f"iOS锁包监测(第0次冷启动): 等待日志包含 '[MRN DEBUG]', 版本号 '{lock_version}' 和 'lock acquired successfully'")
            else:
                # iOS第1-n次或热启动: 监测 "[MRN DEBUG] xxxx version: xxxx - begin load"
                ios_load_pattern = re.compile(f".*\\[MRN DEBUG\\].*version:.*{re.escape(lock_version)}.*begin load.*")
                wait_logs.append(ios_load_pattern)
                scenario = "热启动" if is_hot_start else f"第{current_round}次"
                logger.info(f"iOS锁包监测({scenario}): 等待日志包含 '[MRN DEBUG]', 版本号 '{lock_version}' 和 'begin load'")
        
        return wait_logs

    def setUp(self):
        self.set_up_test_helper()
        self.logging_ios: bool = False
        self.ios_log_process: Thread = None
        self.IS_EOF = False
        self.enableTimerMode = self.CONFIG[ENABLE_TIMER_MODE_KEY] if ENABLE_TIMER_MODE_KEY in self.CONFIG else self.isEnableRecordScreenMode()
        self.FP_FSP_END_LOG = []
        self.IOS_RCF_C_PATTERN = IOS_RCF_C_PATTERN
        # 缺省设置为MSC/MMP的FFP匹配正则，测试native页面不能使用
        if self.platform == "iOS":
            self.FP_FSP_END_LOG.append(IOS_RCF_C_PATTERN)
            self.FFP_PATTERN = IOS_RCF_C_PATTERN
        else:
            self.FSP_PATTERN = ANDROID_FSP_PATTERN
            self.FFP_PATTERN = ANDROID_FFP_MRN_LOG_PATTERN
            self.FFP_NATIVE_LOG_PATTERN = ANDROID_FFP_NATIVE_LOG_PATTERN
            self.PERF_END_LOG = ANDROID_PERF_END_LOG
            if self.isUseMTWebView():
                self.WEBVIEW_TYPE = re.compile(f".*key='msc.page.create.to.load.duration'.*webViewType=mtwebview.*")
                self.FP_FSP_END_LOG.append(self.WEBVIEW_TYPE)
            # TODO 这里的路径需要根据包名来生成
            self.trace_file_path_in_device = '/storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/msc_trace/assets/android.pbtrace.json'
            # 先删除设备中的Trace文件
            os.system(f"adb shell rm '{self.trace_file_path_in_device}'")
            self.perfetto_trace_file_path_in_device = '/storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/msc_trace/assets/android.pbtrace'
            os.system(f"adb shell rm '{self.perfetto_trace_file_path_in_device}'")
            self.FP_FSP_END_LOG.extend([self.FFP_PATTERN])


    def isUseMTWebView(self):
        return get_target_query(self.CONFIG.project_path, USE_MTWEBVIEW_PARAM, 'false') == 'true'


    def openUrl(self, url):
        logger.info("打开的页面跳链为：" + url)
        if self.platform == "ios" or self.platform == "iOS":
            # IOS 端打开页面
            logger.info("准备打开页面")
            self.native.connection.send("MSCNative.openUrl", {"url": url})
            logger.info("成功打开页面")
        else:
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
        print("测试点wait_logs=",wait_logs)
        if enableLogWait:
            print("测试点enableLogWait=",enableLogWait)
            self.set_wait_logs(wait_logs)
        try:
            self.clear_grab_logs()
            if self.platform == 'android':
                
                # self.grab_and_save_metrics_value('FSP', self.FSP_PATTERN)
                self.grab_and_save_metrics_value('FFP', self.FFP_PATTERN)
                # self.grab_and_save_metrics_value('appId', APP_ID_PATTERN)
                # self.grab_and_save_metrics_value('yx_renderEnd', '.*"yx_renderEnd".*"ph":"I".*"ts":\s*([.\d]+)')

                if self.enableTimerMode:
                    # 开始录屏
                    self.start_recording_screen()
                    # 有录屏，多等一秒
                    time.sleep(1)
                    # 收集时间点数据
                    self.grab_and_save_metrics_value('timer_mode_info.FSP_start_time', '.*FSP start time: ([\d:.]+)')
                    self.grab_and_save_metrics_value('timer_mode_info.FSP_end_time', '.*FSP end time: ([\d:.]+)')
                    self.grab_and_save_metrics_value('timer_mode_info.FP_start_time', '.*FP start time: ([\d:.]+)')
                    self.grab_and_save_metrics_value('timer_mode_info.FP_end_time', '.*FP end time: ([\d:.]+)')
                    self.grab_and_save_metrics_value('timer_mode_info.FFP_start_time', '.*FFP start time: ([\d:.]+)')
                    self.grab_and_save_metrics_value('timer_mode_info.FFP_end_time', '.*FFP end time: ([\d:.]+)')
            else: 
                self.grab_and_save_metrics_value('FFP', self.IOS_RCF_C_PATTERN)
            if enableLogWait:
                self.begin_listen_log()
            self.openUrl(url)
            if enableLogWait:
                self.wait_until_log_collect()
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

    def getAppMockMockid(self):
        return get_target_query(self.getTargetPageUrl(), APP_MOCK_MOCKID_PARAM, None)

    def getAppMockGroupid(self):
        return get_target_query(self.getTargetPageUrl(), APP_MOCK_GROUPID_PARAM, None)

    def callSystemCommand(self, cmd):
        logger.info('call system command:' + cmd)
        os.system(cmd)
    
    
    # 解析FFP标签
    def splitFFPTags(self, str):
        variables = {}
        regex = r"\s*([^,{]+)\s*=\s*([^,}]+)\s*"
        matches = re.findall(regex, str)
        for match in matches:
            try:
                variables[match[0]] = match[1]
            except:
                continue
                
        # 提取FFP值
        valueMatch = re.search(r"FFP, value: (\d+)", str)
        if valueMatch:
            variables['FFPValue'] = float(valueMatch.group(1))
            
        # 提取endTimeStamp时间戳
        timestampMatch = re.search(r"endTimeStamp[=:\s]+(\d+)", str)
        if timestampMatch:
            variables['FFP_endTimeStamp'] = int(timestampMatch.group(1))
            
        # 提取ffpStartTS时间戳
        ffpStartTSMatch = re.search(r"ffpStartTS[=:\s]+(\d+)", str)
        if ffpStartTSMatch:
            variables['ffpStartTS'] = int(ffpStartTSMatch.group(1))
            
        # 提取更多可能的时间戳信息
        # startTimeMatch = re.search(r"startTimeStamp[=:\s]+(\d+)", str)
        # if startTimeMatch:
        #     variables['startTimeStamp'] = int(startTimeMatch.group(1))
            
        # 可以根据需要添加更多的时间戳提取逻辑
        # 例如：renderTimeStamp、loadTimeStamp等
        
        logger.debug(f"解析的FFP标签数据: {variables}")
        return variables

    lastFFPLog = None

    def collectLog(self, data):
        """
        获取前端日志监听的回调函数
        """
        log = data
        if re.match(self.FFP_PATTERN, log):
            if self.IMAGE_PATH is None:
                logger.info(f"debug 开始抓取FFP图片: {FFP_PNG_NAME}")
                self.IMAGE_PATH = self.capture(FFP_PNG_NAME, self.CONFIG.device_id, self.platform)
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

    def begin_listen_log(self):
        self.on_begin_listen_log()
        if self.platform == 'android':
            self.native.enable_logcat(self, 'container_time', self.collectLog)
            time.sleep(2)  # 开始监听日志需要花些时间，避免漏掉日志，延迟 2s 后执行后面逻辑
        elif self.platform == 'iOS':
            if self.logging_ios:
                raise Exception('不能重复监听ios日志')
            else:
                dirName = self.wrap_filename("logcat")
                if not os.path.exists(dirName):
                    os.makedirs(dirName)
                fileName = os.path.join(self.wrap_filename("logcat"), LOG_FILE_NAME)
                self.logging_ios = True
                p = Thread(target=self.listen_ios_log, args=(self.native.udid, fileName))
                p.start()
                self.ios_log_process = p
                time.sleep(5)  # 开始监听日志需要花些时间，避免漏掉日志，延迟 2s 后执行后面逻辑
        else:
            raise Exception(f'不支持的platform{self.platform}')
    
    
    # 监听iOS日志

    # 监听iOS日志
    def listen_ios_log(self, udid, logFile):
        um = Usbmux()
        device = Device(usbmux=um, udid=udid)
        self.logger.info("init usbmux and device ok")

        # 监听日志，重试 4 次
        retryTimes = 0
        socket = None
        serviceStartError = None
        while socket is None and retryTimes < 5:
            try:
                retryTimes += 1
                socket = device.start_service("com.apple.syslog_relay")
                self.logger.info(f"handshake ok: com.apple.syslog_relay")
            except Exception as e:
                self.logger.warning(f"handshake error: com.apple.syslog_relay")
                serviceStartError = e
                time.sleep(1)

        if socket is None:
            self.logger.error('listen log failed')
            raise serviceStartError

        # 创建文件
        try:
            file = open(logFile, 'ab')
            self.logger.info(f"create file ok: {logFile}")
        except:
            self.logger.error(f'open file {logFile} failed')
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
                            self.IS_EOF = True
                            file.write(b"----------get device syslog EOF------\n")
                            self.logger.warning("----------get device syslog EOF------")
                            socket = device.start_service("com.apple.syslog_relay")
                            continue
                        try:
                            line_str = recvedBytes.decode('utf-8')
                        except:
                            self.logger.warning("decode ios log failed")
                        if re.match(self.FFP_PATTERN, line_str):
                            self.IMAGE_PATH = self.capture(FFP_PNG_NAME, self.CONFIG.device_id, self.platform)
                        if "RCF_C" in line_str:
                            self.logger.info(f"Found RCF_C log: {line_str}")
                        if "isFatal=true" in line_str:
                            logger.info(f"抛出异常")
                            raise Exception("JS Error 异常：" + line_str)
                            # self.IS_JS_ERROR = True
                        self.on_log_collect(line_str)
                        file.write(recvedBytes)
                except (BrokenPipeError, IOError) as e:
                    self.logger.error("----------get device syslog ERROR------")
                except Exception as e:
                    self.logger.error(f"other error: {e}")

    def handleReloadQuery(self, url):
        # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
        if 'reload=true' in url:
            return re.sub("&reload=true[^&]*", '&reload=false', url)
        else:
            return url + '&reload=false'

    def end_listen_log(self):
        if self.platform == 'android':
            self.native.disable_logcat(self, 'container_time')
        elif self.platform == 'iOS':
            if self.logging_ios:
                # 关闭日志监听
                self.logging_ios = False
                if self.ios_log_process is not None:
                    # 等待日志监听线程结束
                    self.ios_log_process.join()
                    self.ios_log_process = None
        else:
            raise Exception(f'不支持的platform: {self.platform}')
        self.on_end_listen_log()
    
    
    # 发送广播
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
                    # 将 "转换为 \"
                    escapeList = ['[', ']', '{', '}', ',', '"']
                    for e in escapeList:
                        v = v.replace(e, '\\' + e)
                    commands.extend(['-e', k, v])
        logger.info(f'发送广播: subprocess.run({commands})')
        p = subprocess.run(commands, capture_output=True, text=True)
        logger.info(f'结果: {p.stdout}')

    # 从文件中提取指定值

    # 发送广播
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
                    # 将 "转换为 \"
                    escapeList = ['[', ']', '{', '}', ',', '"']
                    for e in escapeList:
                        v = v.replace(e, '\\' + e)
                    commands.extend(['-e', k, v])
        logger.info(f'发送广播: subprocess.run({commands})')
        p = subprocess.run(commands, capture_output=True, text=True)
        logger.info(f'结果: {p.stdout}')

    # 从文件中提取指定值
    def grepValeFromFile(self, file, key, pattern, handler=None, KeyHandler=None):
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
                    if KeyHandler:
                        key=KeyHandler(key, line)
                    self.update_grad_value(key, value)
                    logger.info(f"从{file}抓取日志成功, 模式: {pattern}, 抓取到的值: {value}, 日志内容: {line}")

    def grepJsonFromFile(self, file, key, pattern, json_key, json_value, target_key):
        if len(json_key) != len(json_value):
            return
        with open(file, 'r') as fh:
            for line in fh:
                match = re.search(pattern, line)
                if match:
                    try :
                        match_str = match.group(1)
                        match_json = json.loads(match_str)
                        if all(match_json.get(k) == v for k, v in zip(json_key, json_value)):
                            value = match_json[target_key] if target_key in match_json else -1
                            if 'extra' in match_json:
                                self.update_grad_value(key + match_json['extra'], value)
                            else:
                                self.update_grad_value(key, value)
                            logger.info(f"从{file}抓取日志成功, 模式: {pattern}, 抓取到的值: {value}, 日志内容: {line}")
                    except json.JSONDecodeError as e:
                        logger.error(f"JSON解析失败，内容: {match_str}, 错误: {e}")
                    except Exception as e:
                        logger.error(f"处理行时发生错误: {line.strip()}, 错误: {e}")

    def remove_escape_characters(self, json_str):
        # 替换转义引号
        json_str = json_str.replace('\\"', '"')
        # 替换其它可能遇到的转义符
        json_str = json_str.replace('\\/', '/')
        json_str = json_str.replace('\\\\', '\\')  # 需要最后处理
        return json_str

    # 处理阶段耗时
    def handlePhase(self, data):
        PHASE_DIC = {
            # 'mrn_container_create+ - ffpStartTS':'路由跳转耗时',
            # 'mrn_bundle_execute+ - ffpStartTS':'容器启动耗时',
            # 'mrn_bundle_execute- - mrn_bundle_execute+':'业务启动耗时(包运行耗时)',
            # 'FFP_endTimeStamp - mrn_container_create_start-xxx':'业务渲染耗时',

            # 'mrn_container_create- - mrn_container_create+': '容器创建耗时',
            # 'mrn_bundle_prepare- - mrn_bundle_prepare+': '包准备耗时',
            # 'mrn_fetch_engine- - mrn_fetch_engine+': '引擎获取耗时',
            # 'mrn_bundle_load_source- - mrn_bundle_load_source+': '包加载耗时',
            # 'mrn_node_render+ - mrn_bundle_execute-': '包运行完成->首批有效节点',
            # 'mrn_node_render- - mrn_node_render+': '首批节点稳定耗时',

            # 'mrn_pic_render+ - mrn_bundle_execute-': '包运行完成->首屏第一张图片加载开始',
            # 'mrn_pic_render- - mrn_pic_render+': '首屏第一张图片加载开始到最后一张加载完成',

            # 'MRNCommonParamsExecuteCost-* - MRNCommonParamsExecuteCost+*': '公参解析总耗时',
            # 'MRNCommonParamAPICostRecord-* - MRNCommonParamAPICostRecord+*': '公参-API执行耗时',

            # 'request-success-* - request-success+*': 'request桥耗时',
            # 'mapi-success-* - mapi-success+*': 'mapi桥耗时',
        }
        return calculatePhaseValues(PHASE_DIC, data)
    def grab_value_from_logFile(self,logFile):
        #抓取分阶段耗时所需要的字段
        pass
        # self.grepValeFromFile(logFile, 'FSPStartTime', r".*\"type\":\"step\",\"name\":\"FSPStartTime\",\"ts\":(\d+).*")
        
        # self.grepValeFromFile(logFile, 'mrn_container_create+', r".*\"type\":\"step\",\"name\":\"mrn_container_create\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_container_create-', r".*\"type\":\"step\",\"name\":\"mrn_container_create\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_container_create_start-', r".*\"type\":\"step\",.*\"name\":\"mrn_container_create_start\-\",\"ts\":\s*(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_prepare+', r".*\"type\":\"step\",\"name\":\"mrn_bundle_prepare\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_prepare-', r".*\"type\":\"step\",\"name\":\"mrn_bundle_prepare\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_fetch_engine+', r".*\"type\":\"step\",\"name\":\"mrn_fetch_engine\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_fetch_engine-', r".*\"type\":\"step\",\"name\":\"mrn_fetch_engine\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_load_source+', r".*\"type\":\"step\",\"name\":\"mrn_bundle_load_source\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_load_source-', r".*\"type\":\"step\",\"name\":\"mrn_bundle_load_source\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_execute+', r".*\"type\":\"step\",\"name\":\"mrn_bundle_execute\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_bundle_execute-', r".*\"type\":\"step\",\"name\":\"mrn_bundle_execute\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_node_render+', r".*\"type\":\"step\",\"name\":\"mrn_node_render\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_node_render-', r".*\"type\":\"step\",\"name\":\"mrn_node_render\-\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_pic_render+', r".*\"type\":\"step\",\"name\":\"mrn_pic_render\+\",\"ts\":(\d+).*")
        # self.grepValeFromFile(logFile, 'mrn_pic_render-', r".*\"type\":\"step\",\"name\":\"mrn_pic_render\-\",\"ts\":(\d+).*")
        # self.grepJsonFromFile(logFile, 'MRNCommonParamsExecuteCost+', r'\[MRN_NANO\]: (\{.*\})', 'name', 'MRNCommonParamsExecuteCost+')
        # self.grepJsonFromFile(logFile, 'MRNCommonParamsExecuteCost-', r'\[MRN_NANO\]: (\{.*\})', 'name', 'MRNCommonParamsExecuteCost-')
        # self.grepJsonFromFile(logFile, 'MRNCommonParamAPICostRecord+', r'\[MRN_NANO\]: (\{.*\})', 'name', 'MRNCommonParamAPICostRecord+')
        # self.grepJsonFromFile(logFile, 'MRNCommonParamAPICostRecord-', r'\[MRN_NANO\]: (\{.*\})', 'name', 'MRNCommonParamAPICostRecord-')
        
        # self.grepJsonFromFile(logFile, 'request-success+', r'\[MRN_NANO\]: (\{.*\})', 'name', 'request-success+')
        # self.grepJsonFromFile(logFile, 'request-success-', r'\[MRN_NANO\]: (\{.*\})', 'name', 'request-success-')
        # self.grepJsonFromFile(logFile, 'mapi-success+', r'\[MRN_NANO\]: (\{.*\})', 'name', 'mapi-success+')
        # self.grepJsonFromFile(logFile, 'mapi-success-', r'\[MRN_NANO\]: (\{.*\})', 'name', 'mapi-success-')
    
    def tearDown(self):
        self.end_listen_log()
        if self.platform == 'android' and self.CONFIG.round:
            # 存储Trace文件 FIXME by chendacai 待Perfetto Trace功能稳定后删掉这个trace逻辑
            trace_file = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round), "trace.log")
            os.makedirs(os.path.dirname(trace_file), exist_ok=True)
            os.system(f'adb pull {self.trace_file_path_in_device} {trace_file}')
            if os.path.exists(trace_file):
                self.trace_log_file = os.path.relpath(trace_file, './result')
            logFile = os.path.join(self.test_config.get("case_output", ""), "logcat", 'container_time' + ".log")
            
            self.grepJsonFromFile(logFile, 'mrn_container_create+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_container_create+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_container_create-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_container_create-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_container_create_start-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_container_create_start-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_prepare+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_prepare+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_prepare-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_prepare-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_fetch_engine+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_fetch_engine+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_fetch_engine-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_fetch_engine-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_load_source+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_load_source+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_load_source-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_load_source-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_execute+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_execute+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_bundle_execute-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_bundle_execute-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_node_render+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_node_render+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_node_render-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_node_render-'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_pic_render+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_pic_render+'], 'ts')
            self.grepJsonFromFile(logFile, 'mrn_pic_render-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mrn_pic_render-'], 'ts')
           
            self.grepJsonFromFile(logFile, 'MRNCommonParamsExecuteCost+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'MRNCommonParamsExecuteCost+'], 'ts')
            self.grepJsonFromFile(logFile, 'MRNCommonParamsExecuteCost-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'MRNCommonParamsExecuteCost-'], 'ts')
            self.grepJsonFromFile(logFile, 'MRNCommonParamAPICostRecord+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'MRNCommonParamAPICostRecord+'], 'ts')
            self.grepJsonFromFile(logFile, 'MRNCommonParamAPICostRecord-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'MRNCommonParamAPICostRecord-'], 'ts')

            self.grepJsonFromFile(logFile, 'request-success+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'request-success+'], 'ts')
            self.grepJsonFromFile(logFile, 'request-success-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'request-success-'], 'ts')
            self.grepJsonFromFile(logFile, 'mapi-success+', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mapi-success+'], 'ts')
            self.grepJsonFromFile(logFile, 'mapi-success-', r'\[MRN_NANO\]:(\{.*\})', ['type', 'name'], ['step', 'mapi-success-'], 'ts')

            # 存储 Perfetto Trace 文件
            if not self.isMMPPage():
                perfetto_trace_file = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round), "trace.pbtrace")
                os.makedirs(os.path.dirname(perfetto_trace_file), exist_ok=True)
                os.system(f'adb pull {self.perfetto_trace_file_path_in_device} {perfetto_trace_file}')
                if os.path.exists(perfetto_trace_file):
                    self.perfetto_trace_file = os.path.relpath(perfetto_trace_file, './result')
        elif self.platform == 'iOS' and self.CONFIG.round>0:
            logFile = os.path.join("./result",  f'full_log_{self.CONFIG.round}' + ".log")
            print(f"测试logFile={logFile}")
            try:
                self.grab_value_from_logFile(logFile)
            except Exception as e:
                print(e)

        if self.ENV_CONFIG_FLAG:
            self.ENV_CONFIG_FLAG = False
        else:
            ################提取数据################
            result = {
                'FP': None,
                'FSP': None,
                'FFP': None,
                'phaseList': {}
            }
            self.dump_metrics_value(result)
            print(f"调试：dump后的result = {result}")
            case_name = self._testMethodName
            case_exp = self.CASE_DICT[case_name]
            result['ffpTags'] = self.ffpTags if hasattr(self, 'ffpTags') else {}
            result["case"] = case_name
            result["group"] = self.CONFIG.group
            result["round"] = self.CONFIG.round
            result["scene"] = case_exp
            # result["phaseList"] = self.phaseList
            # 从self对象的成员变量中计算阶段耗时
            result["phaseList"].update(self.handlePhase({**result, **result['ffpTags']}))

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

            ##############
            # 丰富异常详细信息
            error_info = self._get_error_info()
            if error_info is not None:
                sys_info, error_stage = error_info
                if sys_info is not None:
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
            if case_name == "test_native_start":
                if result["FFP"] is None:
                    addValueToDic(result, 'error_type', 'hasFFP is False')
            elif hasFSPOrFFP is False:
                addValueToDic(result, 'error_type', "hasFSPOrFFP is False")
            # elif result["FFP"] and (result["FP"] > result["FFP"] or result["FP"] <= 0 or result["FFP"] <= 0):
            #     addValueToDic(result, 'error_type', "value_invalid")
            try:
                image_path = self.IMAGE_PATH
                # if image_path and is_white_img(image_path):
                #     addValueToDic(result, 'error_type', "white_screen")
                #     error_detail = {}
                #     error_detail['type'] = "white_screen"
                #     error_detail["message"] = "目标页面检测为白屏状态"
                #     result['error_detail'] = error_detail
            except Exception as e:
                logger.error(e, exc_info=True)
                addValueToDic(result, 'error_type', "teardown_crash")
                error_detail = {}
                error_detail['type'] = "teardown_crash"
                error_detail["message"] = "性能测试完成后截屏失败"
                result['error_detail'] = error_detail
            if "error_type" in result.keys():
                result["success"] = False
                should_in_data_rate = False
                for type in result["error_type"].split(","):
                    if type not in ["TimeoutException", "timeout", "js_error", "crash", "value_invalid", "white_screen", "MiniTimeoutError",
                                  "hasFFP is False", "hasFSPOrFFP is False", "MiniAppError"]:
                        should_in_data_rate = True
                result["in_data_rate"] = should_in_data_rate
                logger.error(f'执行失败， 不统计该次执行结果 {result["error_type"]}')
            tags = {}
            if not result['success']:
                tags["status"] = "fail"
                if self.IMAGE_PATH is None:
                    self.capture(FFP_PNG_NAME, self.CONFIG.device_id, self.platform)
            else:
                tags["status"] = "success"
            self.capture("finish", self.CONFIG.device_id, self.platform)
            tags["os"] = self.CONFIG.os_type
            tags["device"] = self.CONFIG.device_type
            tags["case_name"] = case_name
            PerfAPI().init_perf(tags)
            monitor.report_data_rate(tags)
            self.write_data(result)
            #关闭appium
            if self.appium_service:
                self.appium_service.stop()

    def write_data(self, result):
        self.write_file(result)

    def test_env_config(self):
        logger.info('test_env_config begin')
        self.ENV_CONFIG_FLAG = True
        if self.platform == 'iOS':
            try:
                bundle_id=self.CONFIG['device_desire']['bundle_id']
                logger.info(f"bundle_id是 {bundle_id}")
                # self.set_wait_logs(["launch perf test env config"])
                # self.begin_listen_log()
                # logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
                # # 锁包 & mock Horn
                # bundle_lock_mock_horn_url = get_target_query(self.getTargetPageUrl(), MRN_BUNDLE_LOCK_MOCK_HORN_URL)
                # unquote_url = unquote(bundle_lock_mock_horn_url)
                # logger.info(f"bundle_lock_mock_horn_url {unquote_url}")
                # self.openUrl(unquote_url)

                # self.openUrl(self.CONFIG.pre_launch_url)
                # if "needFFP" in self.CONFIG.project_path:
                #     self.openUrl(self.CONFIG.project_path)
                #     time.sleep(10)
                # self.wait_until_log_collect()
                locked_package_url = self.CONFIG.locked_package_url
                logger.info(f"锁包链接:{locked_package_url}")
                if locked_package_url is not None and len(locked_package_url)>0:
                    
                    self.openUrl(locked_package_url)
                    logger.info("test_env_config end")
            except Exception as e:
                logger.error(e)
            finally:
                # self.end_listen_log()
                if self.appium_service:
                    self.appium_service.stop()
        else:
            logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
            self.openUrl(self.CONFIG.pre_launch_url)
            time.sleep(10)
            appMockUid = self.getAppMockUid()
            logger.info(f"mockuid是 {appMockUid}")
            appMockMockid = self.getAppMockMockid()
            logger.info(f"Mockid是 {appMockMockid}")
            appMockGroupid = self.getAppMockGroupid()
            logger.info(f"Groupid是 {appMockGroupid}")
            mock_util = MockUtil(mock_name=appMockUid)
            if appMockUid:
                # 启用 appMock
                adb_command = (
                    f"adb shell \"am start -W -n com.sankuai.meituan/com.meituan.android.pt.homepage.activity.MainActivity "
                    f"--es mockReg 'https://appmock.sankuai.com/mw/register?_=0__0&uid={appMockUid}'\""
                )
                # 如果存在 appMockMockid，则添加 mockid 参数
                if appMockMockid:
                    logger.info("Mockid 存在，执行一键关闭所有 mock 操作")
                    mock_util.stop_all_mock()
                    time.sleep(1)
                    mock_util.update_mock_status(appMockMockid, 1)
                if appMockGroupid:
                    logger.info("Mockid 存在，执行一键关闭所有 mock 操作")
                    mock_util.stop_all_mock()
                    time.sleep(1)
                    mock_util.update_mock_group(appMockGroupid, 1)
                try:
                    # 执行 ADB 命令
                    logger.info(f"执行命令: {adb_command}")
                    subprocess.run(adb_command, shell=True, check=True)
                    logger.info("appMock 启用成功")
                except subprocess.CalledProcessError as e:
                    logger.error(f"启用 appMock 时出错：{e}")
            # 由于端上和脚本代码存在版本不匹配的问题，先用sleep实现
            time.sleep(20)

            self.mockHorn("mrn_fsp_android_group", "fspEnable", 'true')
            # self.mockHorn("cips_strategy_mt", "multiVersionClean", '{}')
            time.sleep(3)
            # self.mockHorn("mrn_standard_container_android_group", "enableStandardContainer", 'true')
            # self.mockHorn("mrn_standard_container_android_group", "standardContainerUriList", '["imeituan://www.meituan.com/mrn"]')
            # self.mockHorn("mrn_standard_container_android_group", "standardContainerPageList", '["rn_travel_grouplist-temp#grouplist-temp","rn_travel_agency-deal-detail#agency_deal_detail","rn_travel_groupindex#groupindex","rn_travel_citylist-temp#citylist-temp","rn_meishi_food-home#MeishiHome","rn_meishi_food-poi#food-poi"]')
            # self.mockHorn("mrn_init_props_config_android_group", "enable", 'true')
            # self.mockHorn("mrn_init_props_config_android_group", "whiteBundleList", '["rn_meishi_food-home"]')
            # self.mockHorn("mrn_data_prefetch_config_android_group", "enablePrefetch", 'true')
            # self.mockHorn("mrn_data_prefetch_config_android_group", "enableDataPrefetchComponentMap", '{"rn_meishi_food-home":["MeishiHome"],"rn_meishi_food-poi":["food-poi"]}')
            self.openUrl("imeituan://www.meituan.com/mrn?mrn_biz=travel&mrn_entry=qrconfig&mrn_component=qrconfig&encode=eJw1jbEOAiEQRP9la4rTks74C8bGmAs5l3OVA7IsRkL4d9cYy3nzJnPpQPGGb7B7A9IygoV74ghGuU9gOywpelqVL5TLXISd4NrmTdR5YtNiq0HojFwoxWNA913_Pa370PxyoeJhkerC6XfzKCnCMJCZEpOouZsmHSKTC2C9CwXH9QNdaDde")
            time.sleep(10)
            locked_package_url = self.CONFIG.locked_package_url
            logger.info(f"self.CONFIG.locked_package_url:{self.CONFIG.locked_package_url}")
            if locked_package_url is not None and len(locked_package_url) > 0:
                logger.info(f"锁包链接:{locked_package_url}")
                self.openUrl(locked_package_url)
            else:
                bundle_lock_url = get_target_query(self.getTargetPageUrl(), MRN_BUNDLE_LOCK_URL)
                if bundle_lock_url is not None and len(bundle_lock_url) > 0:
                    unquote_url = unquote(bundle_lock_url)
                    logger.info(f"锁包链接 {unquote_url}")
                    self.openUrl(unquote_url)
            time.sleep(20)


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

    def test_cold_start(self):
        """
        冷启动
        """
        time.sleep(25)
        
        # 生成锁包监测的等待日志
        lock_bundle_wait_logs = self.generateLockBundleWaitLogs()
        
        # 合并原有的等待日志和锁包监测日志
        final_wait_logs = self.FP_FSP_END_LOG.copy()
        final_wait_logs.extend(lock_bundle_wait_logs)
        
        logger.info(f"冷启动锁包监测: 共有 {len(lock_bundle_wait_logs)} 个锁包相关的等待日志")
        
        self.openTestTargetPage(self.getTargetPageUrl(), final_wait_logs)

    def test_native_env_config(self):
        """
        native 预启动环境准备
        """
        self.ENV_CONFIG_FLAG = True
        logger.info("test_native_env_config begin")
        self.openUrl(self.CONFIG.project_path)
        time.sleep(10)  # 兼容首次打开页面时间过长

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



    def test_hot_start(self):
        """
        热启动
        """
        if self.platform == 'iOS':
            self.openUrl(self.CONFIG.project_path)
            time.sleep(10)
            self.openUrl("imeituan://www.meituan.com/homepage")
            time.sleep(5)
            
            # 生成锁包监测的等待日志
            lock_bundle_wait_logs = self.generateLockBundleWaitLogs(self.CONFIG.project_path, is_hot_start=True)
            final_wait_logs = [self.FFP_PATTERN]
            final_wait_logs.extend(lock_bundle_wait_logs)
            
            logger.info(f"iOS热启动锁包监测: 共有 {len(lock_bundle_wait_logs)} 个锁包相关的等待日志")
            
            self.openTestTargetPage(self.CONFIG.project_path, final_wait_logs)
        else:
            page_url = self.getTargetPageUrl()
            time.sleep(25)
            self.openUrl(page_url)
            time.sleep(10)
            os.system('adb shell input keyevent 4')
            time.sleep(5)

            # 生成锁包监测的等待日志
            lock_bundle_wait_logs = self.generateLockBundleWaitLogs(page_url, is_hot_start=True)
            final_wait_logs = self.FP_FSP_END_LOG.copy()
            final_wait_logs.extend(lock_bundle_wait_logs)
            
            logger.info(f"Android热启动锁包监测: 共有 {len(lock_bundle_wait_logs)} 个锁包相关的等待日志")

            self.openTestTargetPage(page_url, final_wait_logs)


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

