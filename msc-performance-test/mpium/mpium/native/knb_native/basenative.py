#!/usr/bin/env python3
# Created by jiangqifan on 2021-08-15


class BaseNative:
    def __init__(self, json_conf, full_conf):
        self.json_conf = json_conf
        self.full_conf = full_conf

    def release(self):
        raise NotImplementedError()

    def start_wechat(self):
        """
        启动微信
        :return:
        """
        raise NotImplementedError()

    def stop_wechat(self):
        """
        启动微信
        :return:
        """
        raise NotImplementedError()

    def connect_weapp(self, path):
        """
        扫码图片
        :param path:图片名称
        :return:
        """
        raise NotImplementedError()

    def screen_shot(self, filename, return_format="raw"):
        """
        截图
        :param filename: 文件存放的路径
        :param return_format: 除了将截图保存在本地之外, 需要返回的图片内容格式: raw(default) or pillow
        :return: raw data or PIL.Image
        """
        raise NotImplementedError()

    def home(self):
        """
        返回首页
        """
        raise NotImplementedError()

    def activate(self):
        """
        回到app
        """
        raise NotImplementedError()

    def get_page_stack(self):
        """
        获取 native 的页面栈
        """
        raise NotImplementedError()
    
    def start_get_perf(self, timeinterval=15):
        """
        开始获取性能数据
        :param timeinterval: 抽样时间间隔
        :return: boolen
        """
        return False

    def stop_get_perf(self):
        """
        停止获取性能数据
        :return: string: json.dumps([{cpu, mem, fps, timestamp}])
        """
        pass

    def get_start_up(self):
        """
        获取小程序启动时间
        """
        return 0

class NativeError(RuntimeError):
    pass
