# @Time    : 2022/04/01
# @Author  : Cui Maiqin
from threading import Thread
import traceback

import mpium
import monitor
import time
import os
from MSCTest.Performance.common_data import commonData
from constant import *
from tidevice._usbmux import Usbmux
from tidevice._device import Device
import shutil
import re
from MSCTest.Performance.generate_trace_file_for_android import generate_trace_file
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
from .util import  is_new_android_package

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
    IS_TAB_WIDGET = False

    package_path = None
    use_new_log_processing = True  # 默认使用新版处理逻辑
    package_info = None
    use_new_log_processing = False     

    def ios_case_base_url(self):
        base_url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?"
        dest_url = urllib.parse.quote(self.CONFIG.project_path)
        base_url += "destMSCUrl=" + dest_url
        item_list = ["appId", "checkUpdateUrl", "pagePath", "mscVersion", "mockId", "mockUserId", "mockGroupId"]
        item_dic = {}
        for item in item_list:
            match_res = re.match(r".*[&?]+" + item + "=([^&]*).*", self.CONFIG.project_path)
            if match_res:
                item_dic[item] = match_res.group(1)
        for key in item_dic.keys():
            if item_dic[key]:
                base_url += "&" + key + "=" + item_dic[key]
        return base_url
    
    def processMockRequestUrl(self, current_path):
        """
        处理 mock 请求 URL，添加必要的 mock 参数
        
        Args:
            current_path: 当前路径，如果为空则使用默认路径
            
        Returns:
            str: 处理后的 URL
        """
        if self.IS_MOCK_REQUEST is False:
            return current_path
        # 如果路径为空，设置默认值
        if not current_path:
            current_path = 'imeituan://www.meituan.com/msc/debug'

        # 清理 URL 末尾的 & 或 ? 符号
        current_path = re.sub(r'[?&]+$', '', current_path)
        
        mock_params = ["mockId", "mockUserId", "mockGroupId"]
        # 从 project_path 中提取参数
        param_dic = {}
        for param in mock_params:
            match_res = re.match(r".*[&?]+" + param + "=([^&]*).*", self.CONFIG.project_path)
            if match_res:
                param_dic[param] = match_res.group(1)
        
        # 检查是否有任何 mock 参数
        has_mock_params = any(param_dic.values())
        if not has_mock_params:
            return current_path
        
        # 确定分隔符
        separator = '&' if '?' in current_path else '?'
        
        # 添加参数到 URL
        for key, value in param_dic.items():
            if value:
                current_path += f"{separator}{key}={value}"
                separator = '&'  # 后续参数都用 & 连接
        
        return current_path

    def get_mock_request_logs(self, end_log=None):
        """
        获取 mock 请求相关的日志匹配模式，并根据需要添加到提供的日志列表中
        
        Args:
            end_log: 现有的日志列表，如果为 None 则创建新列表
            
        Returns:
            list: 包含所有需要匹配的日志列表
        """
        # 如果 end_log 为 None，初始化为空列表
        if end_log is None:
            end_log = []
        
        # 创建一个新列表，避免修改原始列表
        result_logs = end_log.copy()
        
        # 如果启用了 mock 请求，添加相关日志匹配模式
        if self.IS_MOCK_REQUEST:
            mock_log = "fetch mock request info by"
            # 确保不重复添加
            if mock_log not in result_logs:
                result_logs.append(mock_log)
                logger.info(f"添加 mock 请求日志检查: {mock_log}")
        
        return result_logs
    
    def setUp(self):
        self.set_up_test_helper()
        self.logging_ios: bool = False
        self.ios_log_process: Thread = None
        self.IS_EOF = False
        self.enableTimerMode = self.CONFIG[ENABLE_TIMER_MODE_KEY] if ENABLE_TIMER_MODE_KEY in self.CONFIG else self.isEnableRecordScreenMode()
        self.FP_FSP_END_LOG = []
        self.IS_TAB_WIDGET = False  
        self.IS_MOCK_REQUEST = False  
        if re.search(r"istabwidget=true", self.CONFIG.project_path, re.IGNORECASE):
            self.IS_TAB_WIDGET = True
        if re.search(r"(mockId|mockGroupId|mockUserId)=", self.CONFIG.project_path):
            self.IS_MOCK_REQUEST = True
        # 缺省设置为MSC/MMP的FFP匹配正则，测试native页面不能使用

        # 只处理Android平台，日志处理逻辑根据包版本选择
        if self.platform == 'android':
            # 从环境变量获取包路径
            package_path = os.environ.get('CONFIG_PACKAGE_PATH')
            if package_path and is_new_android_package(package_path):
                self.use_new_log_processing = True
                logger.info(f"Android新版包，使用新版日志处理逻辑: {package_path}")
            else:
                self.use_new_log_processing = False
                logger.info(f"Android旧版包或解析失败，使用旧版日志处理逻辑: {package_path}")
        else:
            # iOS和其他平台使用旧版
            self.use_new_log_processing = False
            logger.info(f"{self.platform}平台，使用旧版日志处理逻辑")

        if self.platform == "iOS":
            self.FP_PATTERN = IOS_FP_PATTERN
            if self.IS_TAB_WIDGET:
                self.FFP_PATTERN = IOS_Widget_FFP_MSC_LOG_PATTERN
            else:
                self.FFP_PATTERN = IOS_FFP_MSC_LOG_PATTERN
            self.FFP_NATIVE_LOG_PATTERN = IOS_FFP_NATIVE_LOG_PATTERN
            self.PERF_END_LOG = IOS_PERF_END_LOG
        else:
            self.FP_PATTERN = ANDROID_FP_PATTERN
            self.FFP_PATTERN = ANDROID_FFP_MSC_LOG_PATTERN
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
            self.view_info_file_path_in_device = '/storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/mtplatform_msc/assets/view_info.md'
            os.system(f"adb shell rm '{self.perfetto_trace_file_path_in_device}'")
            os.system(f"adb shell rm '{self.view_info_file_path_in_device}'")

        self.FP_FSP_END_LOG.extend([self.FP_PATTERN, self.PERF_END_LOG, self.FFP_PATTERN])


    def isUseMTWebView(self):
        return get_target_query(self.CONFIG.project_path, USE_MTWEBVIEW_PARAM, 'false') == 'true'


    def openUrl(self, url, navigateTo=False):
        if self.platform == 'android':
            if '/mmp' in url:
                self.startToLogTrace()
        logger.info("打开的页面跳链：" + url)
        """通过跳链打开一个页面或者触发某个动作"""
        # os.system(f'''adb shell "am start -a android.intent.action.VIEW -d '{url}' -p 'com.sankuai.meituan'"''')
        if navigateTo:
            target_path = get_target_query(url, PAGE_PATH_PARAM, '')
            logger.info(f"二级路由：navigate_to {target_path}")
            self.sendActionCommand("com.meituan.msc.dev.invokeMsiMethod", {'name': 'navigateTo', 'args': '{"url":"' + target_path + '"}'})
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

    def captureAndroidTrace(self):
        self.android_trace_file = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round), "androidTrace.html")
        os.makedirs(os.path.dirname(self.android_trace_file), exist_ok=True)
        self.callSystemCommand(f'python2 /Users/hhk/Library/Android/sdk/platform-tools/systrace/systrace.py -e {self.CONFIG.device_id} -a com.sankuai.meituan -b 6553 -o {self.android_trace_file} -t 10 gfx view wm am pagecache memory freq sched aidl webview binder_lock binder_driver dalvik &')
        # sleep 一段时间，等待systrace准备完成
        time.sleep(3)


    def extract_regex_patterns(self, error_msg):
        """
        从错误信息中提取 re.compile() 括号内的内容
        处理嵌套括号的情况
        """
        patterns = []
        # 使用正则表达式匹配 re.compile('...') 或 re.compile("...") 模式
        # 使用非贪婪匹配和平衡组来处理嵌套括号
        regex_pattern = r"re\.compile\(['\"](.+?)['\"](?:\s*,\s*[^)]+)?\)"
        
        matches = re.findall(regex_pattern, error_msg)
        for match in matches:
            patterns.append(match)
        
        return patterns

    def openTestTargetPage(self, url, wait_logs=None, sleep_time=None, disablePerfetto=False, navigateTo=False):
        """打开目标页面"""
        # 开始记录Trace
        if self.platform == 'android':
            disablePerfetto = '/mmp' in url and not self.hasMSCCheckUpdateUrl()
            enableAndroidTrace = 'androidTrace=true' in url
            if enableAndroidTrace:
                self.captureAndroidTrace()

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
                self.grab_and_save_metrics_value('timer_mode_info.FP_start_time', '.*FP start time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FP_end_time', '.*FP end time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FFP_start_time', '.*FFP start time: ([\d:.]+)')
                self.grab_and_save_metrics_value('timer_mode_info.FFP_end_time', '.*FFP end time: ([\d:.]+)')
            if enableLogWait:
                self.begin_listen_log()
            if navigateTo:
                target_path = get_target_query(url, PAGE_PATH_PARAM, '')
                logger.info(f"二级路由：navigate_to {target_path}")
                self.sendActionCommand("com.meituan.msc.dev.invokeMsiMethod", {'name': 'navigateTo', 'args': '{"url":"' + target_path + '"}'})
            else:
                self.openUrl(url)
            if enableLogWait:
                try:
                    self.wait_until_log_collect()
                except TimeoutException as e:
                    logger.error(f"等待日志超时，异常信息：{str(e)}")
                    # 从异常信息中提取未匹配的日志列表
                    error_msg = str(e)
                    unmatched_logs_str = self.extract_regex_patterns(error_msg)
                    
                    # 检查是否只有 PERF_END_LOG 没有匹配到
                    only_perf_end_log_missing = True
                    
                    for pattern in unmatched_logs_str:
                        if "MSC Perf Log END" not in pattern and "MSC Perf Log End" not in pattern:
                            only_perf_end_log_missing = False
                            break
                    
                    if only_perf_end_log_missing:
                        logger.warning(f"只有 PERF_END_LOG 超时，忽略错误继续执行: {str(e)}")
                    else:
                        # 如果有其他日志也没匹配到，则重新抛出异常
                        raise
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

    lastFFPLog = None
    ffpTags = {}
    IMAGE_PATH = None

    def collectLog(self, data):
        """根据版本选择日志处理逻辑"""
        if not hasattr(self, 'use_new_log_processing'):
            self.use_new_log_processing = False
        
        if self.use_new_log_processing:
            return self._collectLog_new(data)
        else:
            return self._collectLog_old(data)
    
    def _collectLog_new(self, data):
        """新版日志处理逻辑"""
        log = data
        
        if  'FFP, value' in log:
            if self.IMAGE_PATH is None:
                self.IMAGE_PATH = self.capture(FFP_PNG_NAME)
            logger.info("debug 开始处理阶段耗时")
            # 立即拆分当前日志
            ffpTags = self.splitFFPTags(log)
            logger.info(f"分割FFP日志(匹配FFP_PATTERN)，分割结果:{ffpTags}, 日志原文: {log}")
            self.ffpTags.update(ffpTags)
            
        elif '.stages' in log or 'msc.native.render.pure.ffp'  in log:
            # 立即拆分当前日志
            ffpTags = self.splitFFPTags(log)
            logger.info(f"分割分阶段日志(包含.stages或msc.native.render.pure.ffp)，分割结果:{ffpTags}, 日志原文: {log}")
            self.ffpTags.update(ffpTags)
        
        if "isFatal=true" in data:
            logger.info(f"抛出异常")
            raise Exception("JS Error 异常：" + data)
        
        self.on_log_collect(log)
        return True
    
    def _collectLog_old(self, data):
        """旧版日志处理逻辑"""
        log = data
        if re.match(self.FFP_PATTERN, log):
            self.IMAGE_PATH = self.capture(FFP_PNG_NAME)
            logger.info("debug 开始处理阶段耗时")
            # 临时兼容ffp维度过多导致日志折行的问题
            self.lastFFPLog = log
        elif '.stages' in log or 'msc.native.render.pure.ffp' in log:
            self.lastFFPLog = log
        else:
            if self.lastFFPLog is not None:
                log = self.lastFFPLog + log
                ffpTags = self._splitFFPTags_old(log)
                logger.info(f"分割FFP日志，分割结果:{ffpTags}, 日志原文: {log}")
                self.ffpTags.update(ffpTags)
                self.lastFFPLog = None
        
        if "isFatal=true" in data:
            logger.info(f"抛出异常")
            raise Exception("JS Error 异常：" + data)
        
        self.on_log_collect(log)
        return True
    
    def _splitFFPTags_old(self, str):
        """旧版splitFFPTags方法"""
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


    def splitFFPTags(self, str):
        variables = {}
        
        # 提取FFP value (特殊格式)
        valueMatch = re.search(r"FFP, value: (\d+)", str)
        if valueMatch:
            variables['FFPValue'] = float(valueMatch.group(1))
        
        # 提取tags内容 - 支持两种格式
        tags_content = ""
        
        # 格式1: tags={...}
        tags_match = re.search(r'tags=\{(.+)', str, re.DOTALL)
        if tags_match:
            tags_content = tags_match.group(1)
        
        # 格式2: tags: {...}
        if not tags_content:
            ffp_tags_match = re.search(r'tags:\s*\{(.+)', str, re.DOTALL)
            if ffp_tags_match:
                tags_content = ffp_tags_match.group(1)
        
        if tags_content:
            # 情况1: 检查是否以}结尾（完整）
            if tags_content.rstrip().endswith('}'):
                # 完整的tags，去掉最后的}
                tags_content = tags_content.rstrip()[:-1]
            else:
                # 情况2: 不完整，处理到最后一个逗号前
                last_comma = tags_content.rfind(',')
                if last_comma > 0:
                    tags_content = tags_content[:last_comma]
            
            # 简单的key=value分割，而不是"key":"value" 或 key:value 形式
            # ([^,=]+) - 匹配key：一个或多个不是逗号或等号的字符
            # = - 匹配等号字面量
            # ([^,]+?) - 匹配value：一个或多个不是逗号的字符（非贪婪匹配）
            # (?=,|$) - 正向前瞻：后面跟着逗号或字符串结尾
            for match in re.finditer(r'([^,=]+)=([^,]+?)(?=,|$)', tags_content):
                key = match.group(1).strip()
                value = match.group(2).strip()
                variables[key] = value
        
        return variables

    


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
                time.sleep(2)  # 开始监听日志需要花些时间，避免漏掉日志，延迟 2s 后执行后面逻辑
        else:
            raise Exception(f'不支持的platform{self.platform}')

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
                            self.IMAGE_PATH = self.capture(FFP_PNG_NAME)
                        if "isFatal=true" in line_str:
                            logger.info(f"抛出异常")
                            raise Exception("JS Error 异常：" + line_str)
                            # self.IS_JS_ERROR = True
                        self.on_log_collect(line_str)
                        file.write(recvedBytes)
                except (BrokenPipeError, IOError) as e:
                    self.logger.error("----------get device syslog ERROR------")

    def handleReloadQuery(self, url):
        # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
        if 'reload=true' in url:
            return re.sub(r"([?&])reload=true([^&]*)", r"\1reload=false\2", url)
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
        # Pre-calculation for '容器启动耗时'
        val_app_launch_b = data.get('app_launch_b', 0.0)
        val_page_launch_b = data.get('page_launch_b', 0.0)
        val_after_exec_on_page_start = data.get('after_exec_on_page_start', 0.0)

        try:
            app_launch_b = float(val_app_launch_b)
        except (ValueError, TypeError):
            app_launch_b = 0.0
            logger.warning(f"无法将 app_launch_b 转换为浮点数。原始值: {val_app_launch_b}。已使用默认值 0.0")
        try:
            page_launch_b = float(val_page_launch_b)
        except (ValueError, TypeError):
            page_launch_b = 0.0
            logger.warning(f"无法将 page_launch_b 转换为浮点数。原始值: {val_page_launch_b}。已使用默认值 0.0")
        try:
            after_exec_on_page_start = float(val_after_exec_on_page_start)
        except (ValueError, TypeError):
            after_exec_on_page_start = 0.0
            logger.warning(f"无法将 after_exec_on_page_start 转换为浮点数。原始值: {val_after_exec_on_page_start}。已使用默认值 0.0")

        min_launch_b_nonzero = 0.0
        if app_launch_b > 0 and page_launch_b > 0:
            min_launch_b_nonzero = min(app_launch_b, page_launch_b)
        elif app_launch_b > 0:
            min_launch_b_nonzero = app_launch_b
        elif page_launch_b > 0:
            min_launch_b_nonzero = page_launch_b
        
        container_startup_endpoint = max(min_launch_b_nonzero, after_exec_on_page_start)
        
        # 将计算出的值添加到 data 字典中，以便 calculatePhaseValues 可以使用
        data['container_startup_calc_endpoint_val'] = container_startup_endpoint

        logger.debug(f"计算得到的 容器启动耗时: {container_startup_endpoint} "
                     f"(app_launch_b: {app_launch_b}, page_launch_b: {page_launch_b}, "
                     f"min_launch_b_nonzero: {min_launch_b_nonzero}, after_exec_on_page_start: {after_exec_on_page_start}),"
                     f"Native渲染：app_launch_b和page_launch_b的非0最小值,"
                     f"WebView渲染：app_launch_b和page_launch_b的非0最小值和after_exec_on_page_start之间的最大值")

        PHASE_DIC = {
            # 'app_launch_b - ffpStartTS': '容器启动耗时', # 旧的计算方式
            'container_startup_calc_endpoint_val - ffpStartTS': '容器启动耗时', # 新的计算方式
            'page_subtree_b - app_launch_b': '业务启动耗时',
            'FFPValue - page_subtree_b + ffpStartTS': '业务渲染耗时（页面渲染耗时）',
            'totalRenderDuration': 'Native渲染耗时',
            'bdcc': 'setData批次',
            'ffp_tree_view_count': '总节点数',
            'ffp_tree_view_count / ffp_screen_view_count' : '屏外节点占首屏节点比例',
            'ffp_info_view_count / ffp_tree_view_count' : '用户可见的图文节点占总节点数比例',
            'createViewCount - ffp_tree_view_count' : '总节点数与创建节点数之差',
            'cvc' : 'Shadow线程创建节点数',
            'request_prefetch_b - ffpStartTS': '页面开始 -> 发起预拉取',
            'request_prefetch': '数据预拉取耗时',
            'CreateJsEngine': 'JS引擎创建耗时',
            'WebviewFirstInit': 'WebviewFirstInit',
            'MTWebViewType': 'MTWebView类型',
            'isMTWebViewPreload': 'isMTWebViewPreload',
            'pageStartTime - startActivityTime': '路由 -> 页面开始',
            #下面指标疑似废弃
            'ffpStartTS + FFPValue - startActivityTime': '路由起点 -> FFPEnd',
            'routeToPrefetch': '页面开始 -> 发起网络请求',
            'sg_perf_api_end - prefetchStartTime': '数据预拉取',
            'sg_perf_handle_data_end - sg_perf_api_end': '数据处理',
            'ffpStartTS + FFPValue - sg_perf_handle_data_end': '开始渲染  -> FFP',
            'listFirstLoad': '长列表创建 -> 长列表appendData完成',
            'listFirstLoad': '长列表创建 -> 长列表appendData完成',
            'listFirstLoadToFFP': '长列表appendData完成 -> 秒开',
            'CreateJsEngine': 'JS引擎创建耗时'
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

    def saveDeviceFileToLocal(self, deviceFile, localFileSavePath, key=None):
        localFile = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round), localFileSavePath)
        os.makedirs(os.path.dirname(localFile), exist_ok=True)
        os.system(f'adb pull {deviceFile} {localFile}')
        if key and os.path.exists(localFile):
            setattr(self, key, os.path.relpath(localFile, './result'))


    def tearDown(self):
        self.end_listen_log()
        if self.platform == 'android' and self.CONFIG.round:
            # --- Trace文件处理开始 ---
            round_dir = os.path.join("./result", self.CONFIG.group, ("round%02d" % self.CONFIG.round))
            os.makedirs(round_dir, exist_ok=True)

            # 定义文件路径
            trace_file = os.path.join(round_dir, "trace.log") 
            pbtrace_json_path = os.path.join(round_dir, "android.pbtrace.json")
            pbtrace_convert_json_path = os.path.join(round_dir, "android.pbtrace.convert.json")

            # 1. 拉取 android.pbtrace.json
            logger.info(f"Pulling trace file from {self.trace_file_path_in_device} to {pbtrace_json_path}")
            os.system(f'adb pull "{self.trace_file_path_in_device}" "{pbtrace_json_path}"')

            if os.path.exists(pbtrace_json_path):
                # 2. 复制为 trace.log 以兼容现有逻辑
                shutil.copy(pbtrace_json_path, trace_file)
                logger.info(f"Copied {pbtrace_json_path} to {trace_file}")
                
                # 为结果报告设置属性
                self.trace_log_file = os.path.relpath(trace_file, './result')
                self.android_pbtrace_json_file = os.path.relpath(pbtrace_json_path, './result')

                # 3. 转换为 android.pbtrace.convert.json
                try:
                    logger.info(f"准备调用 generate_trace_file 函数，源文件: {pbtrace_json_path}, 目标文件: {pbtrace_convert_json_path}")
                    
                    from MSCTest.Performance.generate_trace_file_for_android import generate_trace_file
                    # 检查文件是否存在
                    if not os.path.exists(pbtrace_json_path):
                        logger.error(f"源文件不存在: {pbtrace_json_path}")
                    else:
                        logger.info(f"源文件存在，大小: {os.path.getsize(pbtrace_json_path)} 字节")
                    
                    # 调用函数并获取返回值
                    result = generate_trace_file(pbtrace_json_path, pbtrace_convert_json_path)
                    logger.info(f"generate_trace_file 函数调用结果: {result}")
                    
                    if os.path.exists(pbtrace_convert_json_path):
                        self.android_pbtrace_convert_json_file = os.path.relpath(pbtrace_convert_json_path, './result')
                        logger.info(f"转换成功，生成文件大小: {os.path.getsize(pbtrace_convert_json_path)} 字节")
                    else:
                        logger.error(f"转换失败，目标文件不存在: {pbtrace_convert_json_path}")
                        
                except ImportError as e:
                    logger.error(f"导入 generate_trace_file 函数失败: {e}", exc_info=True)
                except Exception as e:
                    logger.error(f"调用 generate_trace_file 函数失败: {e}", exc_info=True)
            else:
                logger.warning(f"Could not pull {self.trace_file_path_in_device}")
            # --- Trace文件处理结束 ---
            
            logFile = os.path.join(self.test_config.get("case_output", ""), "logcat", 'container_time' + ".log")
            self.merge_log_lines(logFile)
            # Android 侧从log文件中抓取指定的埋点并获取unixTime时间戳
            self.grepValeFromFile(trace_file, 'ffp_start', '.*"Activity#startActivity".*"ph":"i".*"unixTs":\s*([.\d]+)')
            self.grepValeFromFile(logFile, 'WebviewFirstInit', ".*'msc.launch.duration.webview.init'.*value=([.\d]+).*firstInit=true.*")
            self.grepValeFromFile(logFile, 'isMTWebViewPreload', ".*'msc.launch.duration.webview.init'.*isMTWebViewPreload=(\w+).*", lambda value: 1 if value == 'true' else 0)
            self.grepValeFromFile(logFile, 'MTWebViewType', ".*'msc.launch.duration.webview.init'.*webViewType=(\w+).*", lambda value: MTWEBVIEW_VALUE_DICT.get(value, 9000))
            # self.grepValeFromFile(trace_file, 'biz_ffp_native_end', '.*"biz_ffp_native_danka".*"ph":"E".*"unixTs":\s*([.\d]+)')

            # 存储 Perfetto Trace 文件
            if not self.isMMPPage():
                self.saveDeviceFileToLocal(self.perfetto_trace_file_path_in_device, 'trace.pbtrace', 'perfetto_trace_file')
                self.saveDeviceFileToLocal(self.view_info_file_path_in_device, 'view_info.md', 'view_info_file')

            # 创建性能数据压缩包
            try:
                import zipfile

                # 定义压缩包路径
                zip_path = os.path.join(round_dir, "performance_data.zip")

                # 收集要压缩的文件
                files_to_zip = []

                # 检查各个文件是否存在并添加到压缩列表
                perfetto_trace_path = os.path.join(round_dir, "trace.pbtrace")
                if os.path.exists(perfetto_trace_path):
                    files_to_zip.append(("trace.pbtrace", perfetto_trace_path))

                if os.path.exists(pbtrace_convert_json_path):
                    files_to_zip.append(("android.pbtrace.convert.json", pbtrace_convert_json_path))

                if os.path.exists(os.path.join(round_dir, "view_info.md")):
                    files_to_zip.append(("view_info.md", os.path.join(round_dir, "view_info.md")))

                if os.path.exists(pbtrace_json_path):
                    files_to_zip.append(("android.pbtrace.json", pbtrace_json_path))

                # 创建压缩文件
                if files_to_zip:
                    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                        for file_name, file_path in files_to_zip:
                            zipf.write(file_path, file_name)

                    # 设置压缩包路径属性
                    self.performance_data_zip = os.path.relpath(zip_path, './result')
                    logger.info(f"创建性能数据压缩包成功: {zip_path}, 包含文件: {[name for name, _ in files_to_zip]}")
                else:
                    logger.warning("没有找到需要压缩的性能数据文件")
            except Exception as e:
                logger.error(f"创建性能数据压缩包失败: {e}", exc_info=True)

            # 上报logan，睡眠3s
            # self.sendActionCommand('logan.uploadLogan')
            # time.sleep(3)

        if self.ENV_CONFIG_FLAG:
            self.ENV_CONFIG_FLAG = False
        else:
            result = {
                'FP': None,
                'FSP': None,
                'FFP': None,
                'phaseList': {}
            }
            self.dump_metrics_value(result)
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
            if hasattr(self, 'android_pbtrace_json_file'):
                result['androidPbtraceJsonFile'] = self.android_pbtrace_json_file
            if hasattr(self, 'android_pbtrace_convert_json_file'):
                result['androidPbtraceConvertJsonFile'] = self.android_pbtrace_convert_json_file
            if hasattr(self, 'perfetto_trace_file'):
                result['perfettoTraceFile'] = self.perfetto_trace_file
            if hasattr(self, 'view_info_file'):
                result['viewInfoFile'] = self.view_info_file
            if hasattr(self, 'android_trace_file'):
                result['androidTraceFile'] = os.path.relpath(self.android_trace_file, './result')
            # 添加性能数据压缩包路径
            if hasattr(self, 'performance_data_zip'):
                result['performanceDataZip'] = self.performance_data_zip

            result["success"] = True
            hasFSPOrFFP = result["FSP"] is not None or result["FFP"] is not None
            if case_name == "test_native_start":
                if result["FFP"] is None:
                    addValueToDic(result, 'error_type', 'hasFFP is False')
            elif result["FP"] is None or hasFSPOrFFP is False:
                addValueToDic(result, 'error_type', "hasFSPOrFFP is False")
            elif result["FFP"] and (result["FP"] > result["FFP"] or result["FP"] <= 0 or result["FFP"] <= 0):
                addValueToDic(result, 'error_type', "value_invalid")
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
                    if type not in [ "js_error", "crash",  "white_screen"]:
                        should_in_data_rate = True
                result["in_data_rate"] = should_in_data_rate
                logger.error(f'执行失败， 不统计该次执行结果 {result["error_type"]}')
            tags = {}
            if not result['success']:
                tags["status"] = "fail"
                if self.IMAGE_PATH is None:
                    self.capture(FFP_PNG_NAME)
            else:
                tags["status"] = "success"
            self.capture("finish")
            tags["os"] = self.CONFIG.os_type
            tags["device"] = self.CONFIG.device_type
            tags["case_name"] = case_name
            PerfAPI().init_perf(tags)
            monitor.report_data_rate(tags,self.platform)
            self.write_data(result)

    def write_data(self, result):
        self.write_file(result)

    def test_env_config(self):
        logger.info('test_env_config begin')
        self.ENV_CONFIG_FLAG = True
        if self.platform == 'iOS':
            self.set_wait_logs(["launch perf test env config"])
            self.begin_listen_log()
            logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
            self.openUrl(self.CONFIG.pre_launch_url)
            if "needFFP" in self.CONFIG.project_path:
                self.openUrl(self.CONFIG.project_path)
                time.sleep(10)
            self.wait_until_log_collect()
            logger.info("test_env_config end")
            self.end_listen_log()
        else:
            if "use_mtwebview" in self.CONFIG and self.CONFIG.use_mtwebview.lower() == 'true':
                shell_string = f'adb shell am start -n com.sankuai.meituan/com.meituan.mtwebkit.devpanel.MTWebViewDebugActivity --ei testStage 2'
                os.system(shell_string)
                # 等待包下载完成
                wait_time = 10
                while wait_time:
                    path = os.popen(f'adb shell ls /storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/mtwebview/assets/performance.json').read().strip()
                    if 'performance.json' not in path :
                        time.sleep(10)
                        wait_time = wait_time - 1
                    else :
                        try:
                            cmd = 'adb shell cat /storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/mtwebview/assets/performance.json'
                            result = subprocess.check_output(cmd, shell=True)
                            result_dict = json.loads(result)
                            if result_dict['testMode'] != 2 or result_dict['status'] != 'success' :
                                logger.info(f"MTWebView检查更新失败, testMode=%s, status=%s", result_dict['testMode'], result_dict['status'])
                            else :
                                logger.info(f'MTWebView检查更新成功')
                            break
                        except Exception as e:
                            logger.error(f"MTWebView检查更新,Error occurred: {str(e)}")
                            break
                if wait_time == 0:
                    logger.info(f"MTWebView检查更新超时")
            logger.info(f"config.pre_launch_url {self.CONFIG.pre_launch_url}")
            self.openUrl(self.CONFIG.pre_launch_url)

            # 加入多进程白名单
            page_url = self.getTargetPageUrl()
            app_id = get_target_query(page_url, APP_ID_PARAM, '')
            if app_id:
                self.sendActionCommand('com.meituan.msc.dev.enableMultiProcess', {'appId': app_id, 'disable': not self.isEnableMultiProcess()})

            appMockUid = self.getAppMockUid()
            if appMockUid:
                # 启用 appMock
                self.sendActionCommand('com.meituan.msc.dev.enableAppMock', {'uid': appMockUid})
            # 由于端上和脚本代码存在版本不匹配的问题，先用sleep实现
            time.sleep(20)

            use_mtwebview = get_target_query(self.CONFIG.project_path, USE_MTWEBVIEW_PARAM, '')
            if use_mtwebview != '':
                app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
                horn_config = '[{"type":"mtwebview_msc_use","key":"' + app_id+ '","value":' + use_mtwebview + ',"persisted":true}]'
                encoded_horn_config = quote(horn_config, safe='/:?=')
                self.openUrl('imeituan://www.meituan.com/msc/debug?&msc_test_mock_horn=' + encoded_horn_config)
                # 由于端上和脚本代码存在版本不匹配的问题，先用sleep实现
                time.sleep(5)
                horn_config = '[{"type":"mtwebview_msc_use_config","key":"msc_preload_list","value":[' + app_id + '],"persisted":true}]'
                encoded_horn_config = quote(horn_config, safe='/:?=')
                self.openUrl('imeituan://www.meituan.com/msc/debug?&msc_test_mock_horn=' + encoded_horn_config)
                # 由于端上和脚本代码存在版本不匹配的问题，先用sleep实现
                time.sleep(5)
            # 三段式预热开启时也要开启自研内核的预热
            if get_target_query(self.CONFIG.project_path, "enablePreloadWebView") == 'true' and get_target_query(self.CONFIG.project_path, USE_MTWEBVIEW_PARAM) == 'true':
                self.mockHorn('mtwebview_msc_use', "preload_webview", 'true')
            # 三段式预热
            self.handleHornConfigFromOpenUrl('msc_preload', 'enablePreloadWebView')
            self.handleHornConfigFromOpenUrl('msc_preload', 'enableWebviewInjectBasePackage')
            # WebView复用
            self.handleHornConfigFromOpenUrl('msc_config', 'enableWebViewRecycle')
            self.handleUseMSC()
            # 使用pillow登录功能再次登录，避免登录态丢失
            self.openUrl("imeituan://www.meituan.com/mrn?mrn_biz=travel&mrn_entry=qrconfig&mrn_component=qrconfig&encode=eJxNi0EOwiAQRe_y1yzAGGPYegAPYFxggToJhWbAKDa9e6eunM1k3ntzW0DZhw_sQaH1OcCi0pgpQ4mJBXaBG4byyk3UUe9jtMgf4n4pfv85nwTNrtZ3YS_31P7SZ5uuMSbKUmqFB31lr9IzFabWYY0RXgOTS7DRpRrW-wZ36S_d")
            time.sleep(10)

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


    def get_ios_fetch_success_logs(self, app_id, base_sdk_version=''):
        """
        获取 iOS 包获取成功的日志匹配模式
        Args:
            app_id: 应用ID
            base_sdk_version: 基础库版本号，默认为空字符串
        Returns:
            list: 需要匹配的日志列表
        """
        logs = [
            f"perf test appId:{app_id} fetch mainPackage success",
            f"perf test appId:{app_id} fetch foundation success",
            f"perf test appId:{app_id} fetch subPackage success"
        ]
        
        # 如果提供了 base_sdk_version，添加 preload engine 日志
        if base_sdk_version:
            logs.insert(0, f"preload engine end: {base_sdk_version}")
        if self.IS_MOCK_REQUEST:
            logs.append(f"mock request success, mockIds:")
        return logs

    def test_tab_widget_cold_start(self):
        url = self.CONFIG.project_path
        # 移除 istabwidget 参数并赋值给 targetUrl
        targetUrl = url = re.sub(r'([&?])isTabWidget=true', r'\1', url, flags=re.IGNORECASE)
        # 清理多余的 '&' 或 '?' 符号  
        targetUrl = re.sub(r'[?&]+$', '', targetUrl)
        targetUrl = re.sub(r'\?&', '?', targetUrl) 
        targetUrl = re.sub(r'&&', '&', targetUrl)
        # 提取 mscVersion
        msc_version_match = re.search(r'mscVersion=([^&]+)', url)
        base_sdk_version = msc_version_match.group(1) if msc_version_match else None
        # 如果找到 mscVersion，则进行清理
        if base_sdk_version is not None:
            targetUrl = re.sub(r'([&?])mscVersion=[^&]*', r'\1', targetUrl)
            # 清理多余的 '&' 或 '?' 符号
            targetUrl = re.sub(r'[?&]+$', '', targetUrl)
            targetUrl = re.sub(r'\?&', '?', targetUrl)
            targetUrl = re.sub(r'&&', '&', targetUrl)
        logger.info(f"Target URL: {targetUrl}")
        logger.info(f"Extracted mscVersion: {base_sdk_version}")
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?"+targetUrl+"&closeDelayTime=10&operationList=clearSD,loadMeta,loadBase,startTest,modifyVolume"
            logger.info(f"cold start url: {url}")
            self.env_config(url, [])
        else:
            config_url = None
            if base_sdk_version is not None:
            #进行锁包
                config_url = f"imeituan://www.meituan.com/msc/debug?lockMSCVersion=true&mscVersion={base_sdk_version}"
                config_url = self.processMockRequestUrl(config_url)
                if config_url is not None:
                    logger.info(f"config_url链接: {config_url}")
                    end_log = self.get_mock_request_logs()
                    self.openUrlAndWaitLog(config_url, end_log)
                time.sleep(10)

            self.set_should_not_appear_logs(['preload engine end:', 'preloadBiz engine end:', 'reuse preload runtime:'])
        time.sleep(20)
        # self.openTestTargetPage("imeituan://www.meituan.com/messagecenter", [])
        # self.openUrl("imeituan://www.meituan.com/msc/debug")
        # self.MSCIOSNative.home()
        self.openTestTargetPage(targetUrl, self.FP_FSP_END_LOG)

    
    def test_cold_start(self):
        """
        冷启动
        """
        url = self.CONFIG.project_path
        if re.search(r"istabwidget=true", url, re.IGNORECASE):
            self.test_tab_widget_cold_start()
        else:
            if self.platform == 'iOS':
                app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
                url = self.ios_case_base_url() + "&operationList=clearSD,loadMeta,loadBase,startTest,modifyVolume"
                logger.info(f"cold start url: {url}")
                self.env_config(url, self.get_ios_fetch_success_logs(app_id))
            else:
                config_url = self.processMockRequestUrl(None)
                if config_url is not None:
                    end_log = self.get_mock_request_logs()
                    self.openUrlAndWaitLog(config_url, end_log)
                self.set_should_not_appear_logs(['preload engine end:', 'preloadBiz engine end:', 'reuse preload runtime:'])
            time.sleep(25)
            self.openTestTargetPage(self.handleReloadQuery(self.getTargetPageUrl()), self.FP_FSP_END_LOG)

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


    def test_cold_start_clean(self):
        """
        冷启动，清除缓存
        """
        if self.platform == 'iOS':
            url = self.ios_case_base_url() + "&operationList=clearCache,clearSD,clearCS,clearPreload,startTest,modifyVolume"
            logger.info(f"cold url: {url}")
            self.env_config(url, ["perf test clear cache done", "perf test clear sd done", "perf test clear cs done",
                                  "perf test clear preload done"])

        self.openTestTargetPage(self.CONFIG.project_path)

    def test_tab_widget_pre_hot_start(self, prepareUrlExtraQuery=None, waitLogs=[]):
            """
            Tab Widget预热启动
            """
            url = self.CONFIG.project_path
            logger.info(f"传入的url: {url}")
            # 提取参数的正则表达式
            msc_version_match = re.search(r'mscVersion=([^&]+)', url)
            # 提取参数值
            base_sdk_version = msc_version_match.group(1) if msc_version_match else None
            # 记录提取的参数
            logger.info(f"提取的mscVersion: {base_sdk_version}")
            # 删除指定的参数及其值
            url = re.sub(r'([&?])mscVersion=[^&]*', r'\1', url)
            url = re.sub(r'([&?])checkUpdateUrl=[^&]*', r'\1', url)
            url = re.sub(r'([&?])isTabWidget=[^&]*', r'\1', url, flags=re.IGNORECASE)

            # 清理多余的 '&' 或 '?' 符号
            url = re.sub(r'[?&]+$', '', url)
            url = re.sub(r'\?&', '?', url)
            url = re.sub(r'&&', '&', url)
            targetUrl = url
            logger.info(f"Target URL: {targetUrl}")

            if self.platform == 'iOS':
                if base_sdk_version is None:
                    url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?closeDelayTime=10&operationList=loadMeta,loadBase,clearSD,clearPreload,preloadEngine,startTest,modifyVolume"
                else:
                    url = f"imeituan://www.meituan.com/mscPerfTestEnvConfig?closeDelayTime=10&destMSCUrl=imeituan://www.meituan.com/msc?mscVersion={base_sdk_version}" + "&operationList=loadMeta,loadBase,clearSD,clearPreload,preloadEngine,startTest,modifyVolume"
                logger.info(f"pre hot url: {url}")
                self.env_config(url, [f"preload engine end:"])
                time.sleep(20)
                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                try:
                    args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
                    if args_info["task_type"] == "weekly":
                        self.openTestTargetPage(targetUrl, [self.FP_PATTERN, self.FFP_PATTERN, f"use preload engine"])
                    else:
                        self.openTestTargetPage(targetUrl, [*self.FP_FSP_END_LOG, f"use preload engine"])
                except Exception as e:
                    logger.info(f"用例执行出错 {e}")

            elif self.platform == 'android':
                # 启动多进程
                if self.isEnableMultiProcess():
                    self.sendActionCommand('com.meituan.msc.dev.startProcess')
                url = f"imeituan://www.meituan.com/msc/debug?msc_preload_base_version={base_sdk_version}&lockMSCVersion=true&mscVersion={base_sdk_version}&{prepareUrlExtraQuery or ''}"
                url = self.processMockRequestUrl(url)
                logger.info(f"pre hot url: {url}")
                end_log = None
                if base_sdk_version:
                    end_log = ["Preload Debug: [MSC][Preload]preload engine end: " + base_sdk_version]
                    logger.info(f"pre hot end log: {end_log}")
                    
                end_log = self.get_mock_request_logs(end_log)
                self.openUrlAndWaitLog(url, end_log)
                time.sleep(25)
                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                # url = self.handleReloadQuery(self.getTargetPageUrl())
                waitLogs = waitLogs + [*self.FP_FSP_END_LOG, f"use preload engine , version: {base_sdk_version}",
                                       "runtimeSource=basePreload"]
                if self.CONFIG.round > 0:
                    # 首次启动不检查
                    waitLogs = waitLogs + [ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN]
                self.openTestTargetPage(targetUrl, waitLogs)
            self.end_listen_log()
    def test_pre_hot_start(self, prepareUrlExtraQuery=None, waitLogs=[]):
        """
        预热启动
        """
        url = self.CONFIG.project_path
        if re.search(r"istabwidget=true", url, re.IGNORECASE):
            self.test_tab_widget_pre_hot_start(prepareUrlExtraQuery, waitLogs)
        else:
            if self.platform == 'iOS':
                url = self.CONFIG.project_path
                match_res = re.match(r".*\bmscVersion=([^&]*).*", url)
                base_sdk_version = match_res.group(1) if match_res is not None else ''
                app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
                url = self.ios_case_base_url() + "&operationList=loadMeta,loadBase,clearSD,clearPreload,preloadEngine,startTest,modifyVolume"

                logger.info(f"pre hot url: {url}")
                self.env_config(url, self.get_ios_fetch_success_logs(app_id, base_sdk_version))
                time.sleep(10)
                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
                try:
                    args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
                    if args_info["task_type"] == "weekly":
                        self.openTestTargetPage(self.CONFIG.project_path,
                                                [self.FP_PATTERN, self.FFP_PATTERN, f"use preload engine"])
                    else:
                        self.openTestTargetPage(self.CONFIG.project_path, [*self.FP_FSP_END_LOG, f"use preload engine"])
                except Exception as e:
                    logger.info(f"用例执行出错 {e}")
            elif self.platform == 'android':
                # 启动多进程
                if self.isEnableMultiProcess():
                    self.sendActionCommand('com.meituan.msc.dev.startProcess')

                url = self.getTargetPageUrl()
                match_res = re.match(r".*\bmscVersion=([^&]*).*", url)
                base_sdk_version = match_res.group(1) if match_res is not None else ''
                logger.info('测试：基础库版本：' + base_sdk_version)
                url = f"imeituan://www.meituan.com/msc/debug?msc_preload_base_version={base_sdk_version}&lockMSCVersion=true&mscVersion={base_sdk_version}&{prepareUrlExtraQuery or ''}"
                url = self.processMockRequestUrl(url)
                logger.info(f"pre hot url: {url}")
                end_log = None
                if base_sdk_version:
                    end_log = ["Preload Debug: [MSC][Preload]preload engine end: " + base_sdk_version]
                    logger.info(f"pre hot end log: {end_log}")
                    
                end_log = self.get_mock_request_logs(end_log)
                self.openUrlAndWaitLog(url, end_log)
                time.sleep(25)

                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                url = self.handleReloadQuery(self.getTargetPageUrl())
                waitLogs = waitLogs + [*self.FP_FSP_END_LOG, f"use preload engine , version: {base_sdk_version}", "runtimeSource=basePreload"]
                if self.CONFIG.round > 0:
                    # 首次启动不检查
                    waitLogs = waitLogs + [ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN]
                self.openTestTargetPage(url, waitLogs)
            self.end_listen_log()

    def test_cache_render_command_start(self):
        """
        缓存渲染指令模式
        """
        if self.platform == 'android':
            self.test_pre_hot_start(prepareUrlExtraQuery="msc_render_cache_mode=true", waitLogs=['成功执行缓存的渲染指令'])
        else:
            raise Exception('不支持的平台')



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

    def test_hot_start(self):
        """
        热启动
        """
        if self.platform == 'iOS':
            app_id = get_target_query(self.CONFIG.project_path, APP_ID_PARAM, '')
            url = self.ios_case_base_url() + "&operationList=clearSD,loadMeta,loadBase,startTest,modifyVolume"
            logger.info("hot start url: {url}")
            self.env_config(url, self.get_ios_fetch_success_logs(app_id))
            self.openUrl(self.CONFIG.project_path)
            time.sleep(10)
            self.openUrl("imeituan://www.meituan.com/homepage")
            time.sleep(5)
            self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)

            try:
                args_info = loadJsonFromFile(get_result_path() + "/params.json", {})
                if args_info["task_type"] == "weekly":
                    self.openTestTargetPage(self.CONFIG.project_path, [self.FP_PATTERN, self.FFP_PATTERN])
                else:
                    self.openTestTargetPage(self.CONFIG.project_path, self.FP_FSP_END_LOG)
            except Exception as e:
                logger.info(f"用例执行出错 {e}")
        else:
            # 锁定基础库版本
            page_url = self.getTargetPageUrl()
            app_id = get_target_query(page_url, APP_ID_PARAM, '')
            match_res = re.match(r".*\bmscVersion=([^&]*).*", page_url)
            base_sdk_version = match_res.group(1) if match_res is not None else ''
            config_url = None
            if base_sdk_version:
                config_url = f"imeituan://www.meituan.com/msc/debug?lockMSCVersion=true&mscVersion={base_sdk_version}"
            config_url = self.processMockRequestUrl(config_url)
            if config_url is not None:
                end_log = self.get_mock_request_logs()
                self.openUrlAndWaitLog(config_url, end_log)
            time.sleep(2)
            self.openUrl(page_url)
            time.sleep(10)
            os.system('adb shell input keyevent 4')
            time.sleep(5)
            page_url = self.handleReloadQuery(page_url)
            if self.isMSCPage():
                wait_logs = [*self.FP_FSP_END_LOG, ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN, "runtimeSource=keepAlive"]
            else:
                # 非MSC页面，只获取FFP
                wait_logs = [self.FFP_NATIVE_LOG_PATTERN]
            self.openTestTargetPage(page_url, wait_logs)

    def hasMSCCheckUpdateUrl(self):
        return 'msc-fe-internal' in self.CONFIG.project_path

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


    def test_tab_widget_business_pre_hot_start(self):
        url = self.CONFIG.project_path
        logger.info(f"传入的url: {url}")
        logger.info(f"传入的url: {url}")

        # 提取参数的正则表达式
        app_id_match = re.search(r'appId=([^&]+)', url)
        target_path_match = re.search(r'targetPath=([^&]+)', url)
        msc_version_match = re.search(r'mscVersion=([^&]+)', url)
        check_update_url_match = re.search(r'checkUpdateUrl=([^&]+)', url)
        # 提取参数值
        app_id = app_id_match.group(1) if app_id_match else None
        target_path = target_path_match.group(1) if target_path_match else None
        base_sdk_version = msc_version_match.group(1) if msc_version_match else None
        check_update_url = check_update_url_match.group(1) if check_update_url_match else None

        # 记录提取的参数
        logger.info(f"提取的appId: {app_id}")
        logger.info(f"提取的targetPath: {target_path}")
        logger.info(f"提取的mscVersion: {base_sdk_version}")
        logger.info(f"提取的checkUpdateUrl: {check_update_url}")

        # 删除指定的参数及其值
        url = re.sub(r'([&?])appId=[^&]*', r'\1', url)
        url = re.sub(r'([&?])targetPath=[^&]*', r'\1', url)
        url = re.sub(r'([&?])mscVersion=[^&]*', r'\1', url)
        url = re.sub(r'([&?])checkUpdateUrl=[^&]*', r'\1', url)
        url = re.sub(r'([&?])isTabWidget=[^&]*', r'\1', url, flags=re.IGNORECASE)

        # 清理多余的 '&' 或 '?' 符号
        url = re.sub(r'[?&]+$', '', url)
        url = re.sub(r'\?&', '?', url)
        url = re.sub(r'&&', '&', url)

        # 记录处理后的 URL
        logger.info(f"处理后的url: {url}")
        config_url = None
        if self.platform == 'android':
            if check_update_url is None:
                config_url = f"imeituan://www.meituan.com/msc/debug?msc_preload_app=true&{APP_ID_PARAM}={app_id}&msc_preload_base_version={base_sdk_version}&lockMSCVersion=true&mscVersion={base_sdk_version}&{PAGE_PATH_PARAM}={target_path}"
            else:
                config_url = f"imeituan://www.meituan.com/msc/debug?msc_preload_app=true&{APP_ID_PARAM}={app_id}&msc_preload_app_checkupdateurl={check_update_url}&msc_preload_base_version={base_sdk_version}&lockMSCVersion=true&mscVersion={base_sdk_version}&{PAGE_PATH_PARAM}={target_path}"
            config_url = self.processMockRequestUrl(config_url)
            self.logger.info(f'Config url: {config_url}')
            # 打开调试面板页面进行业务预热
            end_log = [f'[MSC][Preload]preloadBiz engine end: {app_id}']
            end_log = self.get_mock_request_logs(end_log)
            self.openUrlAndWaitLog(config_url, end_log)
            time.sleep(5)

            # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false

            if self.isMSCPage():
                wait_logs = [*self.FP_FSP_END_LOG, ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN,
                             "runtimeSource=bizPreload"]
            else:
                # 非MSC页面，只获取FFP
                wait_logs = [self.FFP_NATIVE_LOG_PATTERN]
            self.openTestTargetPage(url, wait_logs)

        else:
            if check_update_url is None:
                self.CONFIG.project_path = self.CONFIG.project_path.replace('targetPath', 'bizPreloadTargetPath')
                config_url = f"imeituan://www.meituan.com/msc?reload=false&bizPreloadTargetPath={target_path}&mscVersion={base_sdk_version}&appId={app_id}"+"&bizPreload=true"
            else:
                config_url = f"imeituan://www.meituan.com/msc?checkUpdateUrl={check_update_url}&reload=false&bizPreloadTargetPath={target_path}&mscVersion={base_sdk_version}&appId={app_id}" + "&bizPreload=true"

            self.logger.info(f'Config url: {config_url}')
            try:
                self.env_config(config_url, [f"preloadBiz engine end: {app_id}"])
                if check_update_url is None:
                    business_pre_hot_url = f"imeituan://www.meituan.com/mscPerfTestEnvConfig?closeDelayTime=10&destMSCUrl=imeituan://www.meituan.com/msc?appId={app_id}&targetPath={target_path}&mscVersion={base_sdk_version}" + "&operationList=clearSD,startTest,modifyVolume"
                else:
                    business_pre_hot_url = f"imeituan://www.meituan.com/mscPerfTestEnvConfig?closeDelayTime=10&destMSCUrl=imeituan://www.meituan.com/msc?appId={app_id}&targetPath={target_path}&mscVersion={base_sdk_version}&checkUpdateUrl={check_update_url}"+"&operationList=clearSD,startTest,modifyVolume"
                logger.info(f"business pre hot start url: {business_pre_hot_url}")
                self.env_config(business_pre_hot_url)
                time.sleep(20)

                waitLogs = [*self.FP_FSP_END_LOG, f"reuse preload runtime:{app_id}", "runtimeSource = bizPreload"]
                self.openTestTargetPage(url, waitLogs)
            except Exception as e:
                logger.info(f"用例执行出错 {e}")

    def test_business_pre_hot_start(self):
        """
        业务预热
        """

        url = self.CONFIG.project_path
        if re.search(r"istabwidget=true", url, re.IGNORECASE):
            self.test_tab_widget_business_pre_hot_start()
        else:
            if self.platform == 'android':
                target_url = self.getTargetPageUrl()
                app_id = get_target_query(target_url, APP_ID_PARAM, '')
                self.logger.info(f'Target url: {target_url}')
                checkUpdate_url = get_target_query(target_url, CHECK_UPDATE_URL_PARAM, '')
                base_sdk_version = get_target_query(target_url, MSC_VERSION_PARAM, '')
                target_path = get_target_query(target_url, PAGE_PATH_PARAM, '')

                is_mmp = False
                if '/mmp' in target_url:
                    # mmp预热
                    is_mmp = True
                    config_url = f"imeituan://www.meituan.com/msc/debug?msc_preload_app_id={app_id}&msc_preload_app_checkupdateurl={checkUpdate_url}&msc_preload_base_version={base_sdk_version}"
                    self.startToLogTrace()
                else:
                    config_url = f"imeituan://www.meituan.com/msc/debug?msc_preload_app=true&{APP_ID_PARAM}={app_id}&{CHECK_UPDATE_URL_PARAM}={checkUpdate_url}&msc_preload_base_version={base_sdk_version}&lockMSCVersion=true&mscVersion={base_sdk_version}&{PAGE_PATH_PARAM}={target_path}"

                config_url = self.processMockRequestUrl(config_url)
                self.logger.info(f'Config url: {config_url}')
                # 打开调试面板页面进行业务预热
                end_log = [f'[MSC][Preload]preloadBiz engine end: {app_id}']
                end_log = self.get_mock_request_logs(end_log)
                self.openUrlAndWaitLog(config_url, end_log)
                time.sleep(5)

                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                target_url = self.handleReloadQuery(target_url)
                if self.isMSCPage():
                    wait_logs = [*self.FP_FSP_END_LOG, ANDROID_CHECK_UPDATE_MODE_PATTERN, ANDROID_PKG_MODE_PATTERN, "runtimeSource=bizPreload"]
                else:
                    # 非MSC页面，只获取FFP
                    wait_logs = [self.FFP_NATIVE_LOG_PATTERN]
                self.openTestTargetPage(target_url, wait_logs, disablePerfetto=is_mmp)

            else:
                target_url = self.CONFIG.project_path
                app_id = get_target_query(target_url, APP_ID_PARAM, '')
                # 性能测试模式下，为保证复用MetaInfo缓存和包缓存，设置reload=false
                self.CONFIG.project_path = self.handleReloadQuery(self.CONFIG.project_path)
                self.CONFIG.project_path = self.CONFIG.project_path.replace('&preloadEngine=true', '')
                self.CONFIG.project_path = self.CONFIG.project_path.replace('targetPath', 'bizPreloadTargetPath')
                config_url = self.CONFIG.project_path + "&bizPreload=true"
                self.logger.info(f'Config url: {config_url}')
                self.env_config(config_url, [f"preloadBiz engine end: {app_id}"])

                url = self.ios_case_base_url() + "&operationList=clearSD,startTest,modifyVolume"
                logger.info(f"business pre hot start url: {url}")
                if self.IS_MOCK_REQUEST:
                    self.env_config(url,[f"mock request success, url:"])
                else:
                    self.env_config(url)
                time.sleep(2)
                self.CONFIG.project_path = self.CONFIG.project_path.replace('bizPreloadTargetPath', 'targetPath')
                waitLogs = [*self.FP_FSP_END_LOG, f"reuse preload runtime:{app_id}", "runtimeSource = bizPreload"]
                self.openTestTargetPage(self.CONFIG.project_path, waitLogs)

    def merge_log_lines(self, log_file):
        if not os.path.exists(log_file):
            return
        
        with open(log_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        merged_lines = []
        i = 0
        while i < len(lines):
            line = lines[i]
            
            if "MetricsEntry{key='msc.ffp.stages'" in line:
                metric_match = re.search(r'MSC-I-\[M\]-msc-metrics-(\d+)-', line)
                if metric_match:
                    current_metric_id = metric_match.group(1)
                    prefix = line[:line.index("System.out:") + len("System.out:")]
                    content = line[len(prefix):].strip()
                    
                    # 检查后面10行是否是同一个 metric ID 的继续
                    if (i + 1 < len(lines) and 
                        f"MSC-I-[M]-msc-metrics-{current_metric_id}-" in lines[i + 1] and
                        not "==============" in lines[i + 1]):
                        # 合并两行内容，保留所有日志信息
                        next_line = lines[i + 1]
                        next_prefix_match = re.search(r'.*MSC-I-\[M\]-msc-metrics-\d+-\d+-MSCReporter:\s*', next_line)
                        if next_prefix_match:
                            next_content = next_line[len(next_prefix_match.group(0)):].strip()
                            merged_line = prefix + " " + content.rstrip() + " " + next_content + "\n"
                            merged_lines.append(merged_line)
                            i += 2
                            continue
                    
            merged_lines.append(line)
            i += 1
        
        with open(log_file, 'w', encoding='utf-8') as f:
            f.writelines(merged_lines)
