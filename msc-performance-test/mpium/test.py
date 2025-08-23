import sys
import os
import logging
import time

lib_path = os.path.dirname(os.path.abspath(__file__))
print(f"lib_path %s" % lib_path)
sys.path.append(lib_path)
logging.basicConfig(level=logging.DEBUG)

# from minium.miniprogram import get_minium_driver
# from minium.framework.miniconfig import MiniConfig
# config = MiniConfig.from_file("/Users/jiangqifan/git/autotest-demo/config.mmp.json")
# driver=get_minium_driver(config)

from minium.native.mmp_native.iosnative import MMPIOSNative


def main():
    native = MMPIOSNative({
            "device_info": {
            "udid": "00008101-001205463444001E",
            "model": "iPhone 12",
            "version": "12.2.5",
            "name": "Jiangqifan's iPhone12"
        }
    })
    native.wda_project_path = "/mock"
    native.connect_weapp(path="/mock", sessionId="BEDA7843-08B4-4C74-AEF5-E347E903782A")
    try:
        time.sleep(2)
        native.mt_input_login("18501187091", "wegs666777888")
    finally:
        native.release()
main()