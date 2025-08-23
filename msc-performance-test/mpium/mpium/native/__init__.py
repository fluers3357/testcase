#!/usr/bin/env python3
import os.path
import sys
from typing import Dict, Type, Any

from mpium.framework.miniconfig import MiniConfig, logger

# weChat
from mpium.native.wx_native.basenative import BaseNative
from mpium.utils.platforms import *
from .exception import *

work_root = os.path.abspath(os.path.dirname(__file__))
lib_path = os.path.join(work_root, "lib")
sys.path.insert(0, lib_path)

# application
APP_WX = "wx"
APP_QQ = "qq"
APP_MMP = "mmp"
APP_MSC = "msc"
APP_MRN = "mrn"
APP_KNB = "knb"


class APPS(dict):
    """Lazy loading factory for native implementations."""

    _APP_CLASS_MAP = {
        "mmp_ide": ("mpium.native.mmp_native.idenative", "MMPIdeNative"),
        "mmp_android": ("mpium.native.mmp_native.androidnative", "MMPAndroidNative"),
        "mmp_ios": ("mpium.native.mmp_native.iosnative", "MMPIOSNative"),
        "msc_android": ("mpium.native.msc_native.androidnative", "MSCAndroidNative"),
        "msc_ios": ("mpium.native.msc_native.iosnative", "MSCIOSNative"),
        "msc_harmony": ("mpium.native.msc_native.harmonynative", "MSCHarmonyNative"),
        "mrn_android": ("mpium.native.mrn_native.androidnative", "MRNAndroidNative"),
        "mrn_ios": ("mpium.native.mrn_native.iosnative", "MRNIOSNative"),
        "mrn_harmony": ("mpium.native.mrn_native.harmonynative", "MRNHarmonyNative"),
        "knb_android": ("mpium.native.knb_native.androidnative", "KNBAndroidNative"),
        "knb_ios": ("mpium.native.knb_native.iosnative", "KNBIOSNative"),
        "knb_harmony": ("mpium.native.knb_native.harmonynative", "KNBHarmonyNative"),
        "wx_android": ("mpium.native.wx_native.androidnative", "WXAndroidNative"),
        "wx_ios": ("mpium.native.wx_native.iosnative", "WXIOSNative"),
        "ide": ("mpium.native.wx_native.idenative", "IdeNative"),
    }

    def __getitem__(self, key: str) -> Type[BaseNative]:
        try:
            # Check cache first
            if key in self:
                return super().__getitem__(key)

            # Lazy load if not found
            if key in self._APP_CLASS_MAP:
                module_path, class_name = self._APP_CLASS_MAP[key]
                module = __import__(module_path, fromlist=[class_name])
                cls = getattr(module, class_name)
                self[key] = cls
                return cls

            raise KeyError(f"APPS does not support {key}")
        except ImportError as e:
            raise ImportError(f"Failed to load {key}: {str(e)}") from e


APP = APPS()


def get_native_driver(os_name: str, conf: MiniConfig) -> BaseNative:
    """Get appropriate native driver based on OS and configuration.

    Args:
        os_name: Target operating system (android, ios, ide, harmony)
        conf: Configuration object containing app and device settings

    Returns:
        Appropriate native driver implementation

    Raises:
        RuntimeError: If invalid OS or app is specified
    """
    os_name = os_name.lower()
    if os_name not in [OS_ANDROID, OS_IDE, OS_IOS, OS_HARMONY]:
        raise RuntimeError(f"Unsupported OS: {os_name}")

    if os_name != OS_IDE and conf.get("app") not in [
        APP_WX,
        APP_MMP,
        APP_MSC,
        APP_MRN,
        APP_KNB,
    ]:
        raise RuntimeError(f"Unsupported app: {conf.get('app')}")

    if os_name == OS_IDE:
        return APP["mmp_ide"]({}) if conf.get("app") == "mmp" else APP[os_name]({})

    if conf.device_desire is None:
        logger.warning(f"Platform [{os_name}] has no [device_desire] configured, falling back to IDE native interface")
        return APP[OS_IDE]({})

    json_conf = {"outputs": conf.outputs}
    json_conf.update(conf.device_desire or {})
    return APP[f"{conf.app.lower()}_{os_name}"](json_conf, conf)
