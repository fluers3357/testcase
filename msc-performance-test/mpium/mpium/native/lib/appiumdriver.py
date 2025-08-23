# -*- coding: utf-8 -*-
"""
@author: 'jiangqifan'
@created: 2022/04/19
"""

import time
import socket
from logging import getLogger
import random
from appium import webdriver
from appium.webdriver.appium_service import AppiumService

DEFAULT_PORT = 4444
MAIN_SCRIPT = '/Applications/Appium Server GUI.app/Contents/Resources/app/node_modules/appium/build/lib/main.js'
logger = getLogger("minium")

class AttachableDriver(webdriver.Remote):
    def __init__(
        self,
        command_executor: str = 'http://127.0.0.1:4444/wd/hub',
        desired_capabilities = None,
        browser_profile: str = None,
        proxy: str = None,
        keep_alive: bool = True,
        direct_connection: bool = True,
        extensions = None,
        strict_ssl: bool = True,
        session_id = None
    ):
        self._new_session_id = session_id
        super().__init__(command_executor, desired_capabilities, browser_profile, proxy, keep_alive, direct_connection, extensions, strict_ssl)
    def start_session(self, capabilities, browser_profile = None) -> None:
        print("reuse appium session: session_id=", self._new_session_id)
        if self._new_session_id is None:
            return super().start_session(capabilities, browser_profile)
        else:
            value = self.command_executor._request("GET", f"{self.command_executor._url}/sessions")
            # print("value", json.dumps(value))
            self.session_id = self._new_session_id
            sessions = value.get("value")
            for session in list(sessions):
                if session.get("id") == self.session_id:
                    self.caps = session.get("capabilities")

def get_available_port(DEFAULT):
    if not check_port_in_use(DEFAULT):
        return DEFAULT
    return pick_unuse_port()

def pick_unuse_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("localhost", 0))
    port = s.getsockname()[1]
    s.close()
    return port

def check_port_in_use(port, host='127.0.0.1'):
    """
    检查端口是否被占用
    """
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect((host, int(port)))
        return True
    except socket.error:
        return False
    finally:
        if s:
            s.close()

def initAppiumService():
    appium_service = AppiumService()
    tries = 0
    while tries < 50:
        try:
            time.sleep(random.random() * 10)
            port = get_available_port(DEFAULT_PORT)
            appium_service.start(args=['-p', f'{port}'], main_script=MAIN_SCRIPT)
            tries += 1
            logger.debug(f'get available port tries: {tries}, port: {port}')
            break
        except Exception as e:
            logger.warn(e)
    else:
        raise BlockingIOError('port not available')
    return appium_service, port

appiumService:AppiumService = None
driver: webdriver.Remote = None

def create_appium_driver(device_id, server_url=None, caps = None, session_id=None):
    logger.info(f'create appium driver by: device_id={device_id} server_url={server_url} session_id={session_id} caps={caps}')
    if session_id is None:
        global appiumService
        if server_url is None:
            [appiumService, port] = initAppiumService()
            server_url = f'http://localhost:{port}/wd/hub'
        caps = {
            'platformName': 'Android', 
            'platformVersion': '10', 
            'deviceName': 'Android', 
            'udid': device_id,
            'noReset': True, 
            'autoLaunch': False,
            "newCommandTimeout": 3 * 60
        }
        driver = webdriver.Remote(command_executor=server_url, desired_capabilities=caps)
        return driver
    else:
        if server_url is None:
            raise Exception("please sepecify appium server_url")
        driver = AttachableDriver(command_executor=server_url, desired_capabilities=caps, session_id=session_id)
        return driver

def release():
    if driver is not None:
        driver.quit()
    if appiumService is not None:
        appiumService.stop()