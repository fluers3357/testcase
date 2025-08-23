#!/bin/bash

# 获取脚本所在目录的绝对路径
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
echo "脚本目录：$SCRIPT_DIR"

# 检查并尝试安装 jenkins 模块
echo "检查jenkins模块..."
if ! python -c "import jenkins" &>/dev/null; then
    echo "尝试安装jenkins模块..."
    pip install python-jenkins --user || echo "无法安装jenkins模块，但脚本将继续使用模拟模块"
fi

# 运行脚本，使用脚本所在目录的相对路径
echo "开始执行Android打包和测试脚本..."
cd "$SCRIPT_DIR" && python3 bulid_and_test_Android.py
# 如果上面的命令失败，尝试使用 python 命令
if [ $? -ne 0 ]; then
    echo "尝试使用python命令..."
    cd "$SCRIPT_DIR" && python bulid_and_test_Android.py
fi