import os
import sys
import subprocess
import threading
import time
import logging
import re
import datetime
import base64
from .harmony_keycode import KeyCode

logger = logging.getLogger("minium")

if sys.version_info[0] < 3:
    basestring = (str, unicode)
else:
    basestring = str

class HDCError(Exception):
    pass

def is_windows():
    import platform
    pf = platform.platform()
    if "Windows" in pf:
        return True
    else:
        return False

def get_device_ids():
    f = os.popen("hdc list targets")
    devices = f.read().strip().split('\n')
    f.close()
    ret = []
    for device in devices:
        if "Empty" not in device:
            ret.append(device)
    return ret

def run_cmd(cmd, timeout_sec=60, sync=True):
    def _cb(p):
        logger.error("timeout run cmd: %s", cmd)
        p.kill()

    if not is_windows():
        if isinstance(cmd, basestring):
            args = re.split(r"\s+", cmd)
        elif isinstance(cmd, list):
            args = cmd
        else:
            raise TypeError(u"cmd should be string or list")

        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    else:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)

    if not sync:
        return proc
    timer = threading.Timer(timeout_sec, _cb, [proc])
    try:
        timer.start()
        return proc.communicate()
    finally:
        timer.cancel()

class HdcWrap:
    hdc_helper_dict = {}
    error_tags = []

    def __init__(self, serial=None):
        self.hdc_path = "hdc"
        self._serial = serial

        serial_ids = get_device_ids()
        logger.info(str(serial_ids))
        if serial is None:
            self._serial = self.get_default_serial()

    @classmethod
    def get_default_serial(cls):
        serial_ids = get_device_ids()
        if len(serial_ids) == 0:
            raise HDCError(u"没有在线的手机")
        elif len(serial_ids) > 1:
            raise HDCError(u"多台%d手机在线，请指定serial, serials:%s" % (len(serial_ids), serial_ids))
        else:
            return serial_ids[0]

    @classmethod
    def apply_hdc(cls, serial: str = None):
        if serial is None:
            serial = cls.get_default_serial()
        if serial in cls.hdc_helper_dict:
            return cls.hdc_helper_dict[serial]
        else:
            hdc_helper = HdcWrap(serial)
            cls.hdc_helper_dict[serial] = hdc_helper
            return hdc_helper

    def prefix(self):
        if self._serial is not None:
            return "%s -t %s " % (self.hdc_path, self._serial)
        else:
            return "%s " % self.hdc_path
       
    def run_hdc(self, cmd, sync=True, timeout=20):
        if isinstance(cmd, list):
            cmd = re.split(r"\s+", self.prefix().strip()) + cmd
            cmd = " ".join(cmd)
        else:
            cmd = self.prefix() + cmd
        return self._run(cmd, sync, timeout)

    def run_shell(self, cmd: str, sync: bool = True, timeout: int = 30) -> None:
        cmd = ["shell", cmd]
        return self.run_hdc(cmd, sync, timeout)
    
    def click_point(self, x: int, y: int) -> None:
        raise NotImplementedError()
    
    def start_app(self, bundle_name: str, ability_name: str, params: str = None) -> None:
        cmd = f"\"aa start -b {bundle_name} -a {ability_name}"
        if params is not None:
            cmd += f" -U \'{params}\'\""
        else:
            cmd += "\""
        logger.info(cmd)
        self.run_shell(cmd)
    
    def stop_app(self, bundle_name: str) -> None:
        cmd = f"aa force-stop {bundle_name}"
        self.run_shell(cmd)
    
    def restart_app(self, bundle_name: str, ability_name: str) -> None:
        self.stop_app(bundle_name)
        time.sleep(1)
        self.start_app(bundle_name, ability_name)

    def app_is_running(self, bundle_name: str) -> bool:
        cmd = f"hdc shell pidof {bundle_name}"
        output = self._run(cmd)
        return output.strip() != ""
    
    def press_home(self) -> None:
        self.press_key_code(KeyCode.HOME)

    def press_key_code(self, keycode) -> None:
        self.run_shell(f"uinput -K -l {keycode}")
    
    def file_exists(self, file_path: str) -> bool:
        cmd = f"hdc shell if [ -f {file_path} ]; then echo 'True'; else echo 'False'; fi"
        output = self._run(cmd)
        return output.strip() == "True"
    
    def screenshot(self, save_path: str, format: str = 'file') -> None:
        dt = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        remote_path = f"/data/local/tmp/screenshot_{dt}.jpeg"
        cmd = f"snapshot_display -f {remote_path}"
        self.run_shell(cmd)
        time.sleep(1)
        self.recv_file(remote_path, save_path)
        if format == 'raw':
            with open(save_path, 'rb') as image_file:
                encoded_string = base64.b64encode(image_file.read())
            return encoded_string.decode('utf-8')

    def recv_file(self, remote_path: str, local_path: str) -> None:
        cmd = f"file recv {remote_path} {local_path}"
        self.run_hdc(cmd)

    def _run(self, cmd, sync=True, timeout_sec=60, retry=3):
        """
        :rtype: str
        """
        logger.debug(cmd)
        if not sync:
            return run_cmd(cmd, timeout_sec, sync)
        output, error = run_cmd(cmd, timeout_sec, sync)
        try:
            if is_windows():
                error = error.decode("gbk")
                output = output.decode("gbk")
            else:
                error = error.decode("utf-8")
                output = output.decode("utf-8")
        except UnicodeDecodeError:
            pass

        self._last_output = output
        self._error_msg = error
        if isinstance(output, bytes):
            return output
        for error_tag in self.error_tags:

            if (error and error_tag in error) or error_tag in output:
                logger.error(error)
                if retry > 0:
                    time.sleep(11)
                    logger.warning("10 seconds later try again")
                    return self._run(cmd, sync, timeout_sec, retry-1)
        if error:
            logger.warning(error)

        return output

if __name__ == "__main__":
    # res = get_device_ids()

    hdc = HdcWrap.apply_hdc(None)

    res = hdc.screenshot("foo.jpeg")

    hdc.press_home()
    print(res)

    # print(do_shell("hdc list targets"))
    # print(do_shell("hdc shell snapshot_display -f /data/tmp.jpeg"))
    # print(do_shell("hdc file recv /data/tmp.jpeg ."))
