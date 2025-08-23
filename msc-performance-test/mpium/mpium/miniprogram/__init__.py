#!/usr/local/bin/python3
# -*- coding: utf-8 -*-
"""
Author:         lockerzhang
Filename:       __init__.py
Create time:    2019/11/28 15:59
Description:

"""

from .wx_minium import WXMinium
from .mmp_minium import MMPMinium
from .msc_minium import MSCMinium
from .mrn_minium import MRNMinium
from .knb_minium import KNBMinium


APP = {
    "wx": WXMinium,
    "mmp": MMPMinium,
    "msc": MSCMinium,
    "mrn": MRNMinium,
    "knb": KNBMinium,
}


def get_minium_driver(conf, *args, **kwargs):
    """
    获取 minium
    """
    if conf is None:
        conf = {}
    application = conf.get("app", "wx")
    if application not in APP:
        raise RuntimeError(f"{application} is not supported yet")
    return APP[application](conf, *args, **kwargs)
