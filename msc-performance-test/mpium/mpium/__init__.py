#!/usr/bin/env python3
# Created by xiazeng on 2019-06-24
from .miniprogram.base_driver.minium import build_version
from .miniprogram import get_minium_driver
from .miniprogram.base_driver.page import Page
from .miniprogram.base_driver.app import App
from .miniprogram.base_driver.element import BaseElement
from .framework.minitest import MiniTest
from .framework.assertbase import *
from .framework.miniddt import *
from .framework.miniretry import retry
from .framework.miniresult import MiniResult
from .framework.exception import *
from .native import *
from .lib import base_util


def MPium(conf=None, *args, **kwargs):
    return get_minium_driver(conf, *args, **kwargs)


__version__ = base_util.get_package_version()
project_dir = os.path.dirname(os.path.abspath(__file__))
