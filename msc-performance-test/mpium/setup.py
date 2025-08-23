#!/usr/bin/env python3
import sys
import subprocess
from os import path
from json import loads
from setuptools import setup, find_packages

def do_shell(cmd):
    p = subprocess.Popen(cmd, shell=True, stderr=subprocess.STDOUT, stdout=subprocess.PIPE)
    result = []
    for line in iter(p.stdout.readline, b""):
        line = line.rstrip().decode("utf8")
        result.append(line)
    return result

def get_package_version():
    lib_path = path.dirname(path.abspath(__file__))
    package_json_path = path.join(lib_path, "mpium", "package.json")
    with open(package_json_path) as f:
        read_data = f.read()
        return loads(read_data).get("version")

__version__ = get_package_version()


# We do not support Python <3.9.6
if sys.version_info < (3, 9):
    print(
        "Unfortunately, your python version is not supported!\n"
        "Please upgrade at least to Python 3.9.6!",
        file=sys.stderr,
    )
    sys.exit(1)

def install_mmp_studio_cli(version):
    result = do_shell("msc --version")
    if version not in result:
        package = "@mtfe/mmp-studio-cli@%s" % (version)
        print("Installing %s" % (package))
        do_shell("npm install -g %s --registry=http://r.npm.sankuai.com" % (package))
        print("Installed %s" % (package))

def install_msc_studio_cli(version):
    result = do_shell("msc-studio-cli --version")
    if version not in result:
        package = "@mtfe/msc-studio-cli@%s" % (version)
        print("Installing %s" % (package))
        do_shell("npm install -g %s --registry=http://r.npm.sankuai.com" % (package))
        print("Installed %s" % (package))

install_mmp_studio_cli("0.16.4")
install_msc_studio_cli("1.0.4")

install_requires = [
    "ddt",
    "pyyaml",
    "websocket_client",
    "requests",
    "uiautomator2==2.16.17",
    # "facebook-wda",
    # "matplotlib",
    "future",
    "tidevice",
    "pyee",
    "psutil",
    # 更高版本会报错
    "urllib3==1.26.13",
    #===  图像识别相关开始
    "opencv_python==4.5.4.58",
    "scikit-image==0.19.1",
    "imageio==2.13.4",
    "numpy==1.21.2",
    #===  图像识别相关结束
    "python-socketio",
    "python-engineio",
    # === harmony相关依赖
    "jinja2"

]

entry_points = {
    "console_scripts": [
        "mpiumtest=mpium.framework.loader:main",
        "mpiumreport=mpium.framework.report:main",
        "mpiumsyslog=mpium.lib.syslog:main",
        "mpiumErrorReport=mpium.framework.errorReport:main",
        "mpiumnative=mpium.native.nativeapp:start_server",
        "mpiumutil=mpium.lib.util_cli:main",
    ]
}


config_path = "miniprogram/base_driver/version.json"
package_data = {
    "mpium": [
        config_path,
        "framework/dist/*",
        "framework/dist/*/*",
        "native/wx_native/*/*",
        "native/qq_native/*/*",
        "native/*/*",
        "native/*/*/*/*",
        "native/*/*/*/*/*",
        "native/*/*/*/*/*/*",
        "utils/js/min/*",
        "utils/js/es5/*",
        "harmony_resources/*",
        "package.json"
    ]
}

exclude_package_data = {"": ["*pyc", "README.md", "build.py"]}

if __name__ == "__main__":
    setup(
        name="mpium",
        version=__version__,
        url="https://km.sankuai.com/page/1200509711",
        packages=find_packages(exclude=["tests"]),
        description="mpium is the best MiniProgram auto test framework for MMP and weixin miniprogram.",
        long_description="""专业的小程序UI自动化测试框架，支持MMP和微信小程序""",
        package_data=package_data,
        exclude_package_data=exclude_package_data,
        entry_points=entry_points,
        install_requires=install_requires,
        setup_requires=["setuptools"],
        python_requires=">=3.9",
        author="jiangqifan",
        author_email="jiangqifan@meituan.com",
        platforms=["MacOS", "Windows"],
        keywords=["mpium", "MMP", "WeApp", "MiniProgram", "Automation", "Test"],
        test_suite="tests",
    )
