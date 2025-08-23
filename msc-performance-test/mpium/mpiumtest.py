#!/usr/local/opt/python@3.9/bin/python3.9
# -*- coding: utf-8 -*-
"""
mpiumtest.py - main entry point for mpium
"""

import re
import sys
from mpium.framework.loader import main

if __name__ == "__main__":
    # TODO: 目的是去除文件名末尾可能的这些后缀(-script.pyw, .exe), 但是使用场景在哪里? 可以考虑简化
    sys.argv[0] = re.sub(r"(-script\.pyw|\.exe)?$", "", sys.argv[0])
    sys.exit(main())
