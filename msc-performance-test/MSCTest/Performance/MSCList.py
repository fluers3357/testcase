# @Time    : 2022/07/11
# @Author  : Cui Maiqin
import time
import traceback

import mpium
from MSCTest.Performance.list_data import commonData
from mpium.native.msc_native.iosnative import MSCIOSNative
from mpium.native.msc_native.androidnative import MSCAndroidNative
import gl
import shutil
from numpy import *
import math
from MSCTest.Performance.util import *
from constant import *
from util.test_logger import logger
import subprocess
print(f"mpium 当前加载路径: {mpium.__file__}")
from env_config import *
from tidevice._usbmux import Usbmux
from tidevice._device import Device
from constant import *
from threading import Thread
from MSCTest.Performance.test_helper import TestHelper
from util.json_helper import dumpJsonToFile, loadJsonFromFile

import json
import os
from selenium.webdriver.common.by import By

class MSCListTest(mpium.MiniTest, commonData, TestHelper):
    """
    性能测试 长列表suite
    """
    offset = []
    start_callback = []
    scale = 3
    def setUp(self):
        logger.info("setup begin")
        logger.info(f"MSC测试-setUp")
        result = loadJsonFromFile(PARAMS_FILE_PATH, {})
        self.pageType = "native"
        self.set_up_test_helper()
        self.logging_ios: bool = False
        self.ios_log_process: Thread = None
        
        device_id = result.get("device_id")
        # 初始化 Android trace 文件路径
        if self.platform == 'android':
            self.perfetto_trace_file_path_in_device = '/storage/emulated/0/Android/data/com.sankuai.meituan/files/cips/common/msc_trace/assets/android.pbtrace'
            # 先删除设备中已存在的 trace 文件，使用设备ID
            if device_id:
                os.system(f"adb -s {device_id} shell rm '{self.perfetto_trace_file_path_in_device}'")
            else:
                logger.warning("未找到设备ID，无法删除trace文件")
            self.dismiss_popups()
        self.env_config()
        logger.info(f"project_path {self.CONFIG.project_path}")
        self.native.connection.send("MSCNative.openUrl", {"url": self.CONFIG.project_path})
        self.begin_listen_log()
        time.sleep(10)

    def test_make_config(self):
        logger.info(f"MSC测试-test_make_config")
        if self.platform == "android":
            callback_s = self.native.connection.send("MSCNative.startMonitorFPS", {"pageType" : self.pageType}, max_timeout=60, max_retry_times = 10)["result"]
            self.scale = callback_s["scale"]
            for i in range(len(self.speed_level_android)):
                self.speed_level_android[i] = int(self.speed_level_android[i] / 3.5 * self.scale)
            self.speed_level = self.speed_level_android
        self.action_config = [
            #顺序依次是操作，滑动方向，距离(速度)，次数
            ["scroll", "up", self.speed_level[2], 10],
            ["scroll", "down", self.speed_level[3], 10]
            # ["scroll", "up", self.speed_level[2], 10],
            # ["scroll", "down", self.speed_level[3], 10],
            # ["scroll", "up", self.speed_level[3], 10],
            # ["scroll", "down", self.speed_level[2], 10],
            # ["scroll", "up", self.speed_level[1], 10],
            # ["scroll", "down", self.speed_level[0], 5]
        ]
        self.timeDic = {str(self.speed_level[0]): 4, str(self.speed_level[1]): 3.5, str(self.speed_level[2]): 3, str(self.speed_level[3]): 2.5}
        self.mark_config()
        if "list_action_config" in self.CONFIG.keys():
            action_config_exist = self.CONFIG.list_action_config
            for i in range(len(action_config_exist)):
                if self.action_config[i][3] > action_config_exist[i][3]:
                    self.action_config[i][3] = action_config_exist[i][3]
        logger.info("更新后的 action_config: %s", self.action_config)
        #保存action_config和timeDic
        if self.action_config:
            the_revised_dict = set_list_execute_config(self.platform, self.action_config, self.timeDic)
            write_list_json_data(self.platform, the_revised_dict)

    def tearDown(self):
        logger.info(f"MSC测试-tearDown")
        self.end_listen_log()
        screen_dir = self.wrap_filename("images")
        log_dir = self.wrap_filename("logcat")
        
        try:
            # 确保目标父目录存在
            os.makedirs('result/images', exist_ok=True)
            os.makedirs('result/logs', exist_ok=True)
            
            
            # 获取当前轮次
            round_num = str(self.CONFIG.test_count + 1)
            group_tag = self.CONFIG.group if hasattr(self.CONFIG, "group") else "test"
            # 复制图片目录
            if os.path.exists(screen_dir):
                image_dir = f"result/images/{group_tag}_{round_num}"
                shutil.copytree(screen_dir, image_dir)
                logger.info(f"已复制图片到 {group_tag} 目录: {image_dir}")
            
            # 复制日志目录
            if os.path.exists(log_dir):
                log_dir_dest = f"result/logs/{group_tag}_{round_num}"
                shutil.copytree(log_dir, log_dir_dest)
                logger.info(f"已复制日志到 {group_tag} 目录: {log_dir_dest}")
                
            # 保存 Android trace 文件
            if self.platform == 'android' and round_num:
                # 从 PARAMS_FILE_PATH 获取设备 ID
                result = loadJsonFromFile(PARAMS_FILE_PATH, {})
                device_id = result.get("device_id")
                
                if not device_id:
                    logger.error("未找到设备 ID")
                    return
                
                os.makedirs('result/trace', exist_ok=True)
                # 先尝试保存到 test 目录
                trace_dir = f"result/trace/{group_tag}_{round_num}"
                os.makedirs(trace_dir, exist_ok=True)
                trace_file = os.path.join(trace_dir, "trace.pbtrace")
                os.system(f'adb -s {device_id} pull {self.perfetto_trace_file_path_in_device} {trace_file}')
                if os.path.exists(trace_file):
                    self.perfetto_trace_file = os.path.relpath(trace_file, './result')
                    logger.info(f"已保存 trace 文件到 {group_tag} 目录: {self.perfetto_trace_file}")
            
        except Exception as e:
            logger.error(f"拷贝文件失败：{str(e)}")
            logger.error(f"错误详情：{traceback.format_exc()}")
        finally:
            super().tearDown()

    def mark_config(self):
        logger.info(f"MSC测试-mark_config")
        action = "down"
        for i in range(1, len(self.speed_level)):
            maxOffset = -1
            scroll_offset = []
            arr_offset = []
            callback_s = self.native.connection.send("MSCNative.startMonitorFPS", {"pageType" : self.pageType}, max_timeout=60, max_retry_times = 10)["result"]
            oldOffset = callback_s["contentOffset"]
            currentOffset = callback_s["contentOffset"]
            self.scale = callback_s["scale"]
            arr_offset.append(currentOffset)
            if action == "up":
                action = "down"
            else:
                action = "up"
            k = 0
            while(True):
                k += 1
                self.scroll(action, self.speed_level[1])
                time.sleep(self.timeDic[str(self.speed_level[1])])
                oldOffset = currentOffset
                callback_s = self.native.connection.send("MSCNative.startMonitorFPS", {"pageType" : self.pageType}, max_timeout=60, max_retry_times = 10)["result"]
                logger.info(
                    f'callback_s {callback_s}')
                currentOffset = callback_s["contentOffset"]
                arr_offset.append(currentOffset)
                diffOffset = abs(currentOffset - oldOffset)
                if (len(scroll_offset) > 0 and mean(scroll_offset) > 0 and float(diffOffset) / mean(scroll_offset) < 0.1) or k >= 15:
                    logger.info(f'页面"滑动完了"或滑动次数达到15次,结束滑动')
                    break
                else:
                    scroll_offset.append(diffOffset)
             # 当至少有两个有效的偏移变化数据时，就认为当前的测试结果是有用的。
            if len(scroll_offset) > 1:
                maxOffset = max(arr_offset)
                break
        # 如果外层循环走完（即所有速度级别都试了一遍），则认为没有合适的滚动数据，则无需更改配置
        if i == len(self.speed_level):
            logger.info("没有找到合适的配置，使用默认的配置")
        else:
            logger.info(f"设置新配置,累计滑动scroll_offset: {scroll_offset}")
            if mean(scroll_offset) > 0:
                # 大致代表需要多少次滚动才能完成整个页面的滚动
                i_count = int(float(maxOffset) / mean(scroll_offset))
                for k in range(len(self.action_config)):
                    for j in range(len(self.speed_level)):
                        if self.action_config[k][2] == self.speed_level[j]:
                            # 如果当前速度级别小于i_count，则认为当前速度级别滚动次数为1
                            if j < i - 1:
                                self.action_config[k][3] = 1
                            # 如果当前速度级别等于i_count，则认为当前速度级别滚动次数为i_count的平方根
                            elif j == i -1:
                                self.action_config[k][3] = min(int(pow(i_count, 0.5)), 10)
                            else:
                                # 如果当前速度级别大于i_count，则认为当前速度级别滚动次数为(j - i + 1) * i_count
                                if j == 3:
                                    #配置值的上限为 5
                                    self.action_config[k][3] = min((j - i + 1) * i_count, 5)
                                else:
                                    #配置值的上限为 10
                                    self.action_config[k][3] = min((j - i + 1) * i_count, 10)
            else:
                logger.error("offset 不合法")
                raise Exception('offset 不合法')
        '''
        count = 0
        while(True):
            self.scroll("down", self.speed_level[1])
            time.sleep(self.timeDic[str(self.speed_level[1])])
            currentOffset = self.native.connection.send("MSCNative.startMonitorFPS")["result"]["contentOffset"]
            count = count + 1
            if abs(currentOffset) < 10 or count > 50:
                break
        '''
        self.native.connection.send("MSCNative.stopMonitorFPS", {"pageType" : self.pageType}, max_timeout=60, max_retry_times = 10)["result"]

    def startToLogTrace(self):
            if self.platform == 'android':
                self.sendActionCommand('com.meituan.msc.perf.start')

    def sendActionCommand(self, action, params=None):
        result = loadJsonFromFile(PARAMS_FILE_PATH, {})
        device_id = result.get("device_id")
        commands = ['adb']
        
        if device_id:
            commands.extend(['-s', device_id])
        commands.extend(['shell', 'am', 'broadcast', '-p', 'com.sankuai.meituan', '-a', action])
        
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


    def env_config(self):
        logger.info(f"MSC测试-env_config")
        if self.platform == 'iOS':
            url = "imeituan://www.meituan.com/mscPerfTestEnvConfig?operationList=startTest"
            self.native.connection.send("MSCNative.openUrl", {"url": url})
            time.sleep(2)
        else:
            pass

    def test_msc_list(self):
        logger.info(f"MSC测试-test_msc_list")
        """
        长列表自动化case
        """
        self.action_config = self.CONFIG.list_action_config
        self.timeDic = self.CONFIG.list_time_dic
        logger.info(f"测试配置为：{self.action_config}")
        detail = []
        time.sleep(5)
        result = loadJsonFromFile(PARAMS_FILE_PATH, {})
        self.capture("setup")
        
        # 开始收集 trace
        if self.platform == 'android':
            self.startToLogTrace()
        
        try:
            result = self.one_round_test()
            result["round"] = self.CONFIG.test_count + 1
            detail.append(result)
            self.write_file(detail, "./result/fp_fsp_result.json")
            logger.info(f"MSC测试-调用finish")
            self.native.connection.send("MSCNative.finish", {"pageType": self.pageType})
            time.sleep(1)
            self.capture("finsh")
            logger.info(f"MSC测试-调用finish结束，准备调用metrics")
            
            time.sleep(2)
            for i in range(2): # 最多尝试2次
                try:
                    result = self.native.connection.send("MSCNative.metrics", {"pageType": self.pageType}, max_timeout=60, max_retry_times = 10)["result"]
                    logger.info(f"MSC测试-调用metrics结束")
                    self.write_file(result, f"./result/metrics_result.json")
                    result_string = json.dumps(result, indent=4)
                    logger.info(f"MSC测试-{result_string}")
                    break # 成功则跳出循环
                except Exception as e:
                    logger.warning(f"第{i+1}次调用metrics失败: {str(e)}")
                    if i == 0:
                        time.sleep(1) # 第一次失败后等待1秒再重试
                    continue

        finally:
            # 结束 trace 收集
            if self.platform == 'android':
                self.sendActionCommand('com.meituan.msc.perf.generateTraceFile', {
                    'generateChromeJsonFile': True,
                    'disablePerfetto': False
                })

    def one_round_test(self):
        logger.info(f"MSC测试-one_round_test")
        result = {}
        try:
            for i in range(len(self.action_config)):
                item = self.action_config[i]
                for j in range(item[3]):
                    callback_s = self.native.connection.send("MSCNative.startMonitorFPS", {"pageType" : self.pageType})["result"]
                    currentOffset = callback_s["contentOffset"]
                    self.offset.append(currentOffset)
                    self.start_callback.append(callback_s)
                    if item[0] == "scroll":
                        self.scroll(item[1], item[2])
                    else:
                        self.drag(item[1], item[2])
                    self.capture("round-" + str(i) + "-" + str(j))
                result_item = self.native.connection.send("MSCNative.stopMonitorFPS", {"pageType" : self.pageType})["result"]
                logger.info(f"result {result_item} callback {self.start_callback}")

                # 添加数据格式检查
                if isinstance(result_item, dict):
                    if item[2] in result.keys():
                        result[item[2]].append(result_item)
                    else:
                        result[item[2]] = []
                        result[item[2]].append(result_item)
                else:
                    logger.error(f"Invalid result_item format: {result_item}")

            # 在结束前进行最后的截图
            try:
                result = loadJsonFromFile(PARAMS_FILE_PATH, {})
                self.capture("teardown")
                logger.info("已完成 teardown 截图")
            except Exception as e:
                logger.error(f"teardown 截图失败: {e}")
            # result_item = self.native.connection.send("MSCNative.stopMonitorFPS", {"pageType" : self.pageType})["result"]
            # logger.info(f"result {result_item} callback {self.start_callback}")
            # if item[2] in result.keys():
            #     result[item[2]].append(result_item)
            # else:
            #     result[item[2]] = []
            #     result[item[2]].append(result_item)

            # result["offset"] = self.offset

            invalid_scroll = 0
            for i in range(1, len(self.offset)):
                if abs(self.offset[i] - self.offset[i - 1]) < 2:
                    invalid_scroll += 1
            # if len(self.offset) != 1 and float(invalid_scroll) / (len(self.offset) - 1) > 0.5:
            #     gl.add_exception("config unreasonable", "invalid scroll rate is greater than 50%")
            # item = {}
            # for velocity in result.keys():
            #     if velocity == "offset":
            #         continue
            #     sum_FPS = sum_jsFPS = sum_shadowFPS = 0
            #     len_FPS = len_jsFPS = len_shadowFPS = 0
            #     for item_velocity in result[velocity]:
            #         if "FPS" in item_velocity.keys() and len(item_velocity["FPS"]) != 0:
            #             sum_FPS += float('{:.3f}'.format(float(sum(item_velocity["FPS"]))))
            #             len_FPS += len(item_velocity["FPS"])
            #         if "jsFPS" in item_velocity.keys() and len(item_velocity["jsFPS"]) != 0:
            #             sum_jsFPS += float('{:.3f}'.format(float(sum(item_velocity["jsFPS"]))))
            #             len_jsFPS = len(item_velocity["jsFPS"])
            #         if "shadowFPS" in item_velocity.keys() and len(item_velocity["shadowFPS"]) != 0:
            #             sum_shadowFPS = float('{:.3f}'.format(float(sum(item_velocity["shadowFPS"]))))
            #             len_shadowFPS = len(item_velocity["shadowFPS"])
            #     item[velocity] = {}
            #     if len_FPS == 0:
            #         item[velocity]["FPS_avg"] = -1
            #     else:
            #         item[velocity]["FPS_avg"] = float('{:.3f}'.format(sum_FPS / len_FPS))
            #     item[velocity]["FPS_count"] = len_FPS
            #     if len_jsFPS == 0:
            #         item[velocity]["jsFPS_avg"] = -1
            #     else:
            #         item[velocity]["jsFPS_avg"] = float('{:.3f}'.format(sum_jsFPS / len_jsFPS))
            #     item[velocity]["jsFPS_count"] = len_jsFPS
            #     if len_shadowFPS == 0:
            #         item[velocity]["shadowFPS_avg"] = -1
            #     else:
            #         item[velocity]["shadowFPS_avg"] = float('{:.3f}'.format(sum_shadowFPS / len_shadowFPS))
            #     item[velocity]["shadowFPS_count"] = len_shadowFPS
            # item["all"] = {}
            # sum_FPS = sum_jsFPS = sum_shadowFPS = 0
            # len_FPS = len_jsFPS = len_shadowFPS = 0
            # for item_velocity in item.keys():
            #     if item_velocity == "all":
            #         continue
            #     sum_FPS += item[item_velocity]["FPS_avg"] * item[item_velocity]["FPS_count"]
            #     len_FPS += item[item_velocity]["FPS_count"]
            #     sum_jsFPS += item[item_velocity]["jsFPS_avg"] * item[item_velocity]["jsFPS_count"]
            #     len_jsFPS += item[item_velocity]["jsFPS_count"]
            #     sum_shadowFPS += item[item_velocity]["shadowFPS_avg"] * item[item_velocity]["shadowFPS_count"]
            #     len_shadowFPS += item[item_velocity]["shadowFPS_count"]
            # if len_FPS == 0:
            #     item["all"]["FPS_avg"] = -1
            # else:
            #     item["all"]["FPS_avg"] = float('{:.3f}'.format(sum_FPS / len_FPS))
            # item["all"]["FPS_count"] = len_FPS
            # if len_jsFPS == 0:
            #     item["all"]["jsFPS_avg"] = -1
            # else:
            #     item["all"]["jsFPS_avg"] = float('{:.3f}'.format(sum_jsFPS / len_jsFPS))
            # item["all"]["jsFPS_count"] = len_jsFPS
            # if len_shadowFPS == 0:
            #     item["all"]["shadowFPS_avg"] = -1
            # else:
            #     item["all"]["shadowFPS_avg"] = float('{:.3f}'.format(sum_shadowFPS / len_shadowFPS))
            # item["all"]["shadowFPS_count"] = len_shadowFPS
            # result["avg"] = item
            return result
        except Exception as e:
            logger.error(f"one_round_test 异常: {e}")
            raise e

    def scroll(self, direction, velocity):
        if self.platform == "android":
            native: MSCAndroidNative = self.native
            (x1, y1, x2, y2) = self.transform("android", direction, velocity)
            logger.info(f'scroll {direction}, x1 {x1}, y1 {y1} x2 {x2} y2 {y2}')
            native.appium_driver.swipe(x1, y1, x2, y2, 100)
            time.sleep(self.timeDic[str(velocity)])
        else:
            selector = self.native.app.session(class_name="Window")
            element = selector.wait()
            eid = element["ELEMENT"]
            data = dict(direction=direction, velocity=velocity)
            selector.session.push_op("swipe", selector._simple_desc)
            selector.http.post("wda/element/%s/swipe" % eid, data)
            time.sleep(self.timeDic[str(velocity)])
            logger.info(f'scroll {direction}, velocity {velocity}')

    def drag(self, direction, distance):
        """
        执行拖拽动作
        para:
        direction:滑动方向，目前可选值up和down
        distance:滑动的距离
        ps:滑动的时间默认为0.1
        """
        if self.platform == "android":
            native: MSCAndroidNative = self.native
            (x1, y1, x2, y2) = self.transform("android", direction, distance)
            native.appium_driver.swipe(x1, y1, x2, y2, 0.1)
        else:
            (x1, y1, x2, y2) = self.transform("ios", direction, distance)
            self.native.app.session.drag(x1, y1, x2, y2)

    def transform(self, platform, direction, distance):
        (width, height) = self.get_screen_width_height()
        x1 = (width / 2)
        y1 = (height * 4 / 5)
        x2 = x1
        if direction == "up":
            y2 = y1 - distance
        else:
            y2 = y1 + distance
        return x1, y1, x2, y2

    def get_screen_width_height(self):
        """
        获取屏幕高度
        return:返回屏幕的宽,高
        """
        screen_info = self.native.connection.send("MSCNative.screenInfo")["result"]
        screen_width = screen_info["width"]
        screen_height = screen_info["height"]
        pixel_ratio = screen_info["scale"]
        return screen_width, screen_height

    def begin_listen_log(self):
        if self.platform == 'android':
            self.native.enable_logcat(self, 'container_time', None)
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
        self.on_begin_listen_log()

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
                        if "isFatal=true" in line_str:
                            logger.info(f"抛出异常")
                            raise Exception("JS Error 异常：" + line_str)
                            # self.IS_JS_ERROR = True
                        self.on_log_collect(line_str)
                        file.write(recvedBytes)
                except (BrokenPipeError, IOError) as e:
                    self.logger.error("----------get device syslog ERROR------")

    def removeReloadQuery(self, url):
        logger.info(f"MSC测试-removeReloadQuery")
        return re.sub("&reload=true[^&]*", '', url)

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

    def dismiss_popups(self):
        """处理可能出现的弹窗，最多尝试10次"""
        if self.platform == 'android':
            logger.info("检查并处理可能的弹窗...")
            max_attempts = 10
            for attempt in range(max_attempts):
                try:
                    # 使用新的 find_elements 语法
                    popup_buttons = self.native.appium_driver.find_elements(
                        By.XPATH,
                        "//android.widget.Button[contains(@text, '确定') or contains(@text, '确认')]"
                    )
                    
                    if not popup_buttons:
                        # 尝试其他可能的按钮文本
                        popup_buttons = self.native.appium_driver.find_elements(
                            By.XPATH,
                            "//android.widget.Button[contains(@text, 'OK') or contains(@text, '知道了') or contains(@text, '同意')]"
                        )
                    
                    if popup_buttons:
                        logger.info(f"发现弹窗，尝试点击关闭按钮 (尝试 {attempt+1}/{max_attempts})")
                        popup_buttons[0].click()
                        time.sleep(1)  # 等待弹窗消失
                    else:
                        logger.info("没有发现弹窗，继续测试")
                        break
                except Exception as e:
                    logger.warning(f"处理弹窗时出错: {str(e)}")
                    break