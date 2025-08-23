import argparse
import json
import os
import shutil
import subprocess
import sys
import time

from mpium.lib import base_util


def read_config(path):
    with open(path) as f:
        read_data = f.read()
        return json.loads(read_data)
    f.closed


def copy_dir(source, target):
    if os.path.exists(target):
        shutil.rmtree(target)
    shutil.copytree(source, target)


parser = argparse.ArgumentParser()

parser.add_argument("-p", "--pack", help="打包", action="store_true", default=False)
parser.add_argument("-u", "--upload", help="上传", action="store_true", default=False)
parser.add_argument("-v", "--version", help="版本号", default=None)
parser.add_argument("-t", "--tag", help="添加tag", action="store_true", default=False)
parser.add_argument("-a", "--autoTest", help="开启自动测试", action="store_true", default=False)
parser.add_argument("-c", "--config", help="自动测试配置路径", default=None)
parser.add_argument("-r", "--replace", help="替换自动化测试结果展示页面", action="store_true", default=False)

args = parser.parse_args()

version = ""

if args.replace:
    source = os.path.join(os.getcwd(), "html/dist")
    target = os.path.join(os.getcwd(), "mpium/framework/dist")
    if os.path.exists(source):
        copy_dir(source, target)
    else:
        print("Please make sure source dir exists")
    sys.exit()

if args.tag:
    tag_version = "v" + base_util.get_package_version()
    subprocess.call(
        "git commit -m 'chore(release): %s' && git tag -a %s -m 'chore(release): %s' && git push && git push origin %s"
        % (tag_version, tag_version, tag_version, tag_version),
        shell=True,
    )
    print("The tag %s has been pushed to the remote" % tag_version)
    sys.exit()

if args.version:
    version = args.version
    package_json_path = os.path.join(os.getcwd(), "mpium/package.json")
    with open(package_json_path, "w") as f:
        json.dump({"version": version}, f, ensure_ascii=False, indent=4)
else:
    version = base_util.get_package_version()

version_file_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "mpium/miniprogram/base_driver/version.json"
)
version_info = {
    "version": version,
    "revision": subprocess.check_output(["git", "rev-parse", "HEAD"], encoding="utf-8")[:-1],
    "branch": subprocess.check_output(["git", "symbolic-ref", "--short", "-q", "HEAD"], encoding="utf-8")[:-1],
    "update_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
}
json.dump(version_info, open(version_file_path, "w"))

set_up_path = os.path.join(os.getcwd(), "setup.py")

egg_path = os.path.join(os.getcwd(), "mpium.egg-info")

dist_path = os.path.join(os.getcwd(), "dist")

if os.path.exists(dist_path):
    shutil.rmtree(dist_path)

if os.path.exists(egg_path):
    shutil.rmtree(egg_path)

if args.pack:
    subprocess.call("pip3 install build", shell=True)
    # subprocess.call("python3 -m build", shell=True)
    subprocess.call("python3 %s sdist" % (set_up_path,), shell=True)

if args.upload:
    subprocess.call("twine upload -r prod dist/mpium-%s.tar.gz --verbose" % (version), shell=True)

if args.autoTest:
    auto_config = args.config
    if auto_config is None:
        json_path = os.path.join(os.getcwd(), "auto_config.json")
        if os.path.exists(json_path):
            auto_config = read_config(json_path)
    else:
        if os.path.exists(auto_config):
            auto_config = read_config(auto_config)
        else:
            print("The auto config path is not exists")
            sys.exit()
    command = auto_config.get("command", None)
    package = auto_config.get("package", None)
    if command is None or package is None:
        print("Can not find command or package in auto config, please check them")
        sys.exit()
    else:
        subprocess.call("pip3 uninstall mpium -y && pip3 install %s && %s" % (package, command), shell=True)
