import argparse
import os
import sys
import time
from tidevice._usbmux import Usbmux
from tidevice._device import Device

um: Usbmux = None  # Usbmux

def cmd_syslog(udid):
    device = Device(usbmux=um, udid=udid)
    
    retryTimes = 0
    socket = None
    serviceStartError = None
    while socket is None and retryTimes < 5:
        try:
            retryTimes += 1
            socket = device.start_service("com.apple.syslog_relay")
        except Exception as e:
            print(f"========== handshake error: com.apple.syslog_relay ==========")
            serviceStartError = e
            time.sleep(1)

    if socket is None:
        print('========== listen log failed ==========')
        raise serviceStartError
    
    try:
        while True:
            # 老版本 tidevice
            if hasattr(socket, 'recv'):
                recvedBytes = socket.recv()
            else:
            # 新版本 tidevice
                recvedBytes = socket.psock.recv()
            if recvedBytes == 0 or recvedBytes == b'':
                socket.close()
                socket = device.start_service("com.apple.syslog_relay")
                continue
            try:
                print(recvedBytes.decode('utf-8'), end='', flush=True)
            except:
                print("========== print error ==========")
    except (BrokenPipeError, IOError) as e:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())

def main():
    parsers = argparse.ArgumentParser()
    parsers.add_argument("-u", "--udid", dest="udid")
    parsers.add_argument(
        "--socket",
        dest="socket",
        type=str,
        help="usbmuxd listen address, host:port or local-path (default: None)",
        default=None,
    )

    parsers.format_help()

    parser_args = parsers.parse_args()
    udid = parser_args.udid
    global um
    um = Usbmux(parser_args.socket)
    cmd_syslog(udid=udid)

if __name__ == "__main__":
    main()
