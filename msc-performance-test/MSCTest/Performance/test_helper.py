

import base64
import re
import time
import os

from datetime import datetime
from exception import TimeoutException
from util.test_logger import logger

class TestHelper():
    LOG_CAT_TIME_PATTERN = re.compile(r'\d\d\d\d-\d\d-\d\d \d\d:\d\d:\d\d.\d\d\d')

    def set_up_test_helper(self) -> None:
        # 用于存储要等待的logcat的日志列表，由于当前流程上单线程的，不考虑并发操作
        self.__wait_logs = None
        self.__grabbed_logs = {}
        self.__grabbed_logs_pattern = {}
        # 不应该出现的日志，如果出现了，则直接报错
        self.__should_not_appear_logs = None
        self.begin_listen_time = None


    def get_device_id(self):
        return self.CONFIG.device_desire['serial']


    def open_url(self, url):
        os.system(f'''adb -s {self.get_device_id()} shell "am start -a android.intent.action.VIEW -d '{url}'"''')


    def start_recording_screen(self):
        # 打开计时器
        self.open_url("chdc://www.meituan.com/timer/start")
        self.native.appium_driver.start_recording_screen()


    def stop_recording_screen(self, savePath):
        """停止录屏，并保存数据"""
        pass
        # 关闭计时器
        self.open_url("chdc://www.meituan.com/timer/stop")
        b64_data = self.native.appium_driver.stop_recording_screen()
        raw_value = base64.b64decode(b64_data)
        with open(savePath, "wb") as f:
            f.write(raw_value)


    def set_wait_logs(self, logs):
        """设置wait_until_log_collect要等待的日志"""
        if not hasattr(logs, '__len__'):
            logs = [logs]
        if self.__wait_logs is not None:
            raise Exception("还有未等到的日志，不能再执行该方法")
        self.__wait_logs = logs

    def set_should_not_appear_logs(self, logs):
        """设置不应该出现的日志
        日志的类型如果是 re.Pattern，则执行正则匹配；如果是字符串，则执行字符串包含检查"""
        self.__should_not_appear_logs = logs


    def wait_until_log_collect(self, timout=40):
        # 超时时间默认是40s
        for _ in range(timout):
            if self.__wait_logs is None or len(self.__wait_logs) <= 0:
                self.__wait_logs = None
                return
            time.sleep(1)
        raise TimeoutException("超时，未等到目标日志打印：" + str(self.__wait_logs))


    def on_begin_listen_log(self):
        # 记录开始监听时间
        self.begin_listen_time = datetime.now()


    def on_end_listen_log(self):
        self.__grabbed_logs_pattern.clear()


    def on_log_collect(self, log):
        # 下面的逻辑用于兼容“Android的logcat会读取开始记录之前的日志缓存”的问题
        logcatTimeMatcher = TestHelper.LOG_CAT_TIME_PATTERN.match(log)
        if logcatTimeMatcher:
            logcatTimeStr = logcatTimeMatcher.group(0)
            logcatTime = datetime.strptime(logcatTimeStr, '%Y-%m-%d %H:%M:%S.%f')
            logcatTime = logcatTime.replace(year=datetime.now().year)
            if self.begin_listen_time and logcatTime < self.begin_listen_time:
                return
        if self.__wait_logs is not None:
            new_wait_log = []
            for pattern in self.__wait_logs:
                if isinstance(pattern, str):
                    if pattern not in log:
                        new_wait_log.append(pattern)
                    else:
                        logger.info(f"匹配日志成功: {pattern}, 日志内容: {log}")
                elif isinstance(pattern, re.Pattern):
                    # 如果不匹配，则再加回去，用于匹配下一条日志
                    if not pattern.match(log):
                        new_wait_log.append(pattern)
                    else:
                        logger.info(f"匹配日志正则成功: {pattern}, 日志内容: {log}")
            self.__wait_logs = new_wait_log

        for key, pattern in list(self.__grabbed_logs_pattern.items()):
            matcher = re.match(pattern, log)
            if matcher:
                value = matcher.group(1) if matcher.group(1) else matcher.group(0)
                try:
                    # 如果能转换为整数就尝试转换
                    value = float(value)
                except:
                    pass
                logger.info(f"抓取日志成功, 模式: {pattern}, 抓取到的值: {value}, 日志内容: {log}")
                self.__grabbed_logs[key] = value
        if self.__should_not_appear_logs:
            for pattern in self.__should_not_appear_logs:
                should_raise_exception = False
                if isinstance(pattern, re.Pattern):
                    if pattern.match(log):
                        should_raise_exception = True
                else:
                    if pattern in log:
                        should_raise_exception = True
                if should_raise_exception:
                    raise Exception(f'当前流程中出现了不应该出现的日志: {log}')


    def grab_log_with_pattern(self, save_key, pattern):
        """在logcat中抓取指定模式的日志，并将结果保存起来，通过get_saved_log_value方法获取"""
        self.__grabbed_logs_pattern[save_key] = pattern

    def grab_and_save_metrics_value(self, save_key, pattern):
        """在日志中抓取指定的值，然后存起来"""
        self.grab_log_with_pattern(save_key, pattern)

    def dump_metrics_value(self, save_object_dict):
        """将抓取的值都存放到指定的对象中去"""
        for key_string, value in self.__grabbed_logs.items():
            keys = key_string.split('.')
            obj_dict = save_object_dict
            for key in keys[:-1]:
                if key not in obj_dict:
                    obj_dict[key]= {}
                obj_dict = obj_dict[key]
            obj_dict[keys[-1]] = value

    def clear_grab_logs(self):
        self.__grabbed_logs_pattern = {}
        self.__grabbed_logs = {}

    def update_grad_value(self, key, value):
        self.__grabbed_logs[key] = value

    def get_saved_log_value(self, save_key):
        """获取由grab_log_with_pattern方法配置抓取的日志"""
        return self.__grabbed_logs[save_key] if save_key in self.__grabbed_logs else None
