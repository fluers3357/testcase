#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import logging
import subprocess
import time

from selenium.common import NoSuchElementException

from constant import DID, DEVICE_TYPE_ANDROID, CONTIUNE_CLICK_DEVICE_TYPE_DIC
from test_exception import TestException
from util.adb_helper import find_adb
from util.helper import result_path
from util.test_logger import logger
import threading
from appium.webdriver.common.appiumby import AppiumBy
import json
from appium import webdriver

class BaseStartup:

    def force_install(self, driver, device_id, package, package_id):
        logger.info(f"开始安装 {package_id} 到设备 {device_id}")
        
        # 先卸载应用（如果已安装）
        if driver.is_app_installed(package_id):
            logger.info(f'{package_id} 已安装，先卸载')
            driver.remove_app(package_id)
            logger.info(f'{package_id} 卸载完成')
            
            # 验证卸载是否成功
            if driver.is_app_installed(package_id):
                raise TestException('卸载失败，无法继续安装')
        
        # 根据设备类型选择安装方式
        if device_id in CONTIUNE_CLICK_DEVICE_TYPE_DIC:
            self.single_thread_install(package, package_id, driver, device_id)
        else:
            # 普通安装流程
            driver.install_app(package)
            logger.info(f'{package} 安装成功')
    
    def single_thread_install(self, package, package_id, driver, device_id):
        """
        单线程安装应用并处理安装界面按钮
        """
        max_install_attempts = 3  # 最大安装尝试次数
        
        for attempt in range(1, max_install_attempts + 1):
            logger.info(f"安装尝试 #{attempt}/{max_install_attempts}")
            
            try:
                # 使用 ADB 命令启动安装但不等待完成
                install_process = subprocess.Popen(
                    ["adb", "-s", device_id, "install", "-r", package],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                
                # 在安装过程中检查和点击按钮
                start_time = time.time()
                max_duration = 60  # 最长1分钟,总计三分钟
                
                # 定义可能的按钮文本
                button_texts = ["继续安装"]
                
                while (time.time() - start_time) < max_duration:
                    # 检查应用是否已安装
                    if self.check_app_installed(device_id, package_id):
                        logger.info(f"{package_id} 安装成功")
                        break
                    
                    # 检查安装进程状态
                    if install_process.poll() is not None:
                        stdout, stderr = install_process.communicate()
                        if install_process.returncode != 0:
                            logger.warning(f"安装进程退出，返回码: {install_process.returncode}")
                            logger.warning(f"错误输出: {stderr}")
                            # 如果是权限问题，继续尝试点击按钮
                            if "INSTALL_FAILED_ABORTED: User rejected permissions" in stderr:
                                logger.info("用户拒绝权限，尝试点击按钮...")
                    
                    # 尝试点击按钮
                    for text in button_texts:
                        try:
                            elements = driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 
                                                        f'new UiSelector().text("{text}")')
                            if elements:
                                elements[0].click()
                                logger.info(f'已点击"{text}"按钮')
                            else:
                                logger.info(f'未找到"{text}"按钮')
                        except Exception as e:
                            # 忽略错误，继续尝试其他按钮
                            logger.debug(f"点击'{text}'按钮时出错: {e}")
                    
                    # 短暂等待后再次检查
                    time.sleep(5)
                
                # 检查最终安装结果
                if self.check_app_installed(device_id, package_id):
                    # 尝试点击"完成"按钮
                    # try:
                    #     elements = driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 
                    #                                   'new UiSelector().text("完成")')
                    #     if elements:
                    #         elements[0].click()
                    #         logger.info('已点击"完成"按钮')
                    # except Exception as e:
                    #     logger.debug(f"点击'完成'按钮时出错: {e}")
                    
                    # 返回主屏幕
                    try:
                        # 使用 ADB 命令返回主屏幕
                        subprocess.run(["adb", "-s", device_id, "shell", "input", "keyevent", "KEYCODE_HOME"], 
                                    check=False)
                        logger.info("返回主屏幕成功")
                    except Exception as e:
                        logger.error(f"返回主屏幕失败: {e}")
                    
                    logger.info(f'{package} 安装成功')
                    return
            except Exception as e:
                logger.error(f"安装过程中发生错误: {e}")
            finally:
                # 如果安装进程仍在运行，终止它
                if 'install_process' in locals() and install_process.poll() is None:
                    install_process.terminate()
            
            logger.warning(f"安装尝试 #{attempt} 失败，等待10秒后重试")
            time.sleep(10)
        
        # 所有尝试都失败
        raise TestException(f'在 {max_install_attempts} 次尝试后仍无法安装 {package}')
    
    def check_app_installed(self, device_id, package_id):
        """
        使用adb命令检查应用是否已安装
        """
        try:
            # 使用adb命令检查包是否已安装
            result = subprocess.run(
                ["adb", "-s", device_id, "shell", "pm", "list", "packages", package_id],
                check=False, capture_output=True, text=True
            )
            
            # 如果输出中包含包名，则表示已安装
            is_installed = package_id in result.stdout
            logger.info(f"检查 {package_id} 是否已安装: {is_installed}")
            return is_installed
        except Exception as e:
            logger.error(f"检查应用安装状态时出错: {e}")
            return False
    
    def run(self, package, driver, round, device_id, wait_for_start, wait_for_close, ios_version):
        time.sleep(wait_for_start)
        driver.launch_app()
        time.sleep(wait_for_close)
        if ios_version and not ios_version.startswith('11') and not ios_version.startswith('15'):
            logger.info(f'ios version: {ios_version}')
            try:
                self.screenshot(package, driver, round, device_id)
            except Exception as e:
                logger.error(e, exc_info=True)
        driver.close_app()

    def screenshot(self, package, driver, test_round, device_id):
        if test_round < 0:
            file_name = f'screenshot_{DID[device_id]}_{package["name"]}_PRE_TEST_round_{test_round}.png'
        elif test_round % 10 == 0:
            file_name = f'screenshot_{DID[device_id]}_{package["name"]}_test_round_{test_round}.png'
        else:
            return
        try:
            driver.get_screenshot_as_file(f'{result_path()}/{file_name}')
        except Exception as e:
            logger.error(e, exc_info=True)
            if package['type'] == DEVICE_TYPE_ANDROID:
                adb = find_adb()
                subprocess.check_call([adb, '-s', device_id, 'shell', 'screencap', f'/sdcard/{file_name}'])
                subprocess.check_call(
                    [adb, '-s', device_id, 'pull', f'/sdcard/{file_name}', f'{result_path()}/{file_name}'])

        logger.info(f'take a screenshot: {file_name}')
