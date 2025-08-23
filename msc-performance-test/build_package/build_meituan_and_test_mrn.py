"""
自动化步骤
1. 从远程分支拉取一个新的分支
2. 修改新分支的Podfile文件
3. 将该新分支推送到远端
4. 请求HPX接口，打二进制的 ReleaseTest 包
5. 打包完成之后调用 jenkins 自动化性能测试
6. 分析完成删掉测试的分支
"""

import os
import re
import json
import requests
import time
import subprocess
import multiprocessing
import sys
import argparse
import threading
import urllib.parse
from distutils.version import LooseVersion
sys.path.append("..")
from build_package.triggerPerfTest import *
from constant import *
from util.test_logger import logger
from case.common_func import *
from util.nano_api import NanoAPI
import monitor

# 需要在Jenkins Job上配置的参数
# app 平台 ios or android
APP_PLATFORM = ""
# 仓库地址
Git_REPO_URL = 'ssh://git@git.sankuai.com/ios/imeituan.git'
# 二进制重排主要执行人和邮箱
COMMIT_USER = "git_accessor <git_accessor@meituan.com>"
# 获取稳定开发分支的接口
API_FOR_REQUEST_STABLE_RELEASE_BRANCH = ""
# 重签名的bundle id
RESIGN_BUNDLE_ID = "com.meituan.imeituan-beta"

# ipa包的下载地址
app_download_url = ""
# 切出的新分支
check_new_branchs = []

# hpx打包地址baseURl
REQUEST_DOMAIN = "https://hpx.sankuai.com"
# iOS imeituan
# Android com.sankuai.meituan
APP_TARGET_NAME = ""
# hpx打包Content
RECEIVER_MSG_CONTENT = "MSC 自动化性能测试打包"
# iOS 编译配置 Release or DailyBuild
BUILD_CONFIGURATION = "Release"
# debug app_download_url
# release resigned_ipa_path
DOWNLOAD_IPA_KEY = ""
# ios ReleaseTest打包
# android 功能测试包-Release包
BUILD_TYPE_NAME = ''
# hpx打包鉴权Token
AUTORIZATION = "4132FC363C1333C229E0B8FB535C3B9C"

# 异常
execution_exception = None

# 环境地址
def project_path():
    return os.path.abspath(os.path.dirname(os.path.dirname(__file__)))

def get_test_path():
    out_dir = project_path() + "/msc_auto_package_and_perftest/"
    if not os.path.exists(out_dir):
        os.makedirs(out_dir)
    return out_dir

# 修改美团工程的Podfile
def alterPodfileFor_imeituan(podFilePath):
    with open(podFilePath, 'r') as out_file:
        alteredFileLines = []
        in_podInstall_Add = False
        while True:
            line = out_file.readline()
            if not line:
                break
            # 先把原来的添加进去，然后在这个基础上修改
            alteredFileLines.append(line)
            pod_list = ['\'SAKHorn\'', '\'SAKDDDMSCAdaptor\'', '\'MSC\'', '\'MMPCommonSDK\'', '\'MMPMETAdapter\'']
            transferToPodLine = None
            
            # 处理普通pod列表
            for pod in pod_list:
                if pod in line:
                    alteredFileLines.remove(line)
                    transferToPodLine = re.sub('binary_pod', 'pod', line)
                    break
            
            # 处理 MRNDebugKit 和 CocoaLumberjack，移除 configurations 配置
            if transferToPodLine is None:  # 只有在前面没有处理的情况下才处理特殊pod
                special_pod_list = ['\'MRNDebugKit\'', '\'CocoaLumberjack\'', '\'NVDebugNetworkAgent\'']
                for pod in special_pod_list:
                    if pod in line and 'binary_pod' in line:
                        alteredFileLines.remove(line)
                        # 只移除 configurations 部分，保持 binary_pod 不变
                        transferToPodLine = re.sub(r',\s*:configurations\s*=>\s*\[\'[^\']*\',?\s*\'?[^\']*\'?\]', '', line)
                        break
            
            if transferToPodLine:
                alteredFileLines.append(transferToPodLine)
            if line.startswith("post_install"):
                in_podInstall_Add = True
            if in_podInstall_Add:
                if 'post_patch_build_configurations' in line:
                    # 该行需要被替换掉，先移除，然后再添加新的行即可
                    alteredFileLines.remove(line)
                    insertPodSettingsStr = '''
                               
  post_patch_build_configurations(installer) do |config, target, project|

'''
                    alteredFileLines.append(insertPodSettingsStr)
                elif 'config.build_settings[\'GCC_PREPROCESSOR_DEFINITIONS\'] ||= macros' in line:
                    in_podInstall_Add = False
                    # 该行需要被替换掉，先移除，然后再添加新的行即可
                    alteredFileLines.remove(line)
                    insertPodSettingsStr = '''
                             
    release_array = ['MSC', 'MSCNativeRenderer', 'SAKDDDMSCAdaptor', 'SAKHorn', 'MMPMETAdapter', 'MMPCommonSDK']
    condition = (target && release_array.include?(target.name)) || (project && release_array.include?(project.project_name))
    if condition
      macros << 'MSCTEST=1'
      macros << 'SAK_HORN_DEBUG=1'
    end
    config.build_settings['GCC_PREPROCESSOR_DEFINITIONS'] ||= macros
    if condition
      puts "define #{config.build_settings['GCC_PREPROCESSOR_DEFINITIONS']}"
    end

 '''
                    alteredFileLines.append(insertPodSettingsStr)

    # 覆盖文件
    with open(podFilePath, 'w') as out_file:
        for line in alteredFileLines:
            out_file.write(line)

# 修改工程配置
# 修改Podfile文件
def doAlterPodfileAt(podFilePath):
    try:
        alterPodfileFor_imeituan(podFilePath)
    except Exception as exp:
        raise Exception("修改 podfile 出错", exp)

# 查找Podfile文件路径并修改
def alterPodFileAtProjDir(projDirPath):
    for file in os.scandir(projDirPath):
        if file.name == 'Podfile':
            podFilePath = file.path
            logger.info(f"修改 Podfile 文件 {podFilePath}")
            doAlterPodfileAt(podFilePath)
            break

def alterInfoPlist(projDirPath):
    file = open(projDirPath, 'r')
    all_lines = file.readlines()
    file.close()
    file = open(projDirPath, "w+")
    for each_line in all_lines:
        each_line = re.sub('<key>pf</key>', '', each_line)
        each_line = re.sub('<string>\$\(MT_SECURITY_PF\)</string>', '', each_line)
        each_line = re.sub('<key>sf</key>', '', each_line)
        each_line = re.sub('<string>\$\(MT_SECURITY_SF\)</string>', '', each_line)
        file.write(each_line)
    file.close()

def getStableBranchFor_imeituan(resp):
    dataList = resp['data']
    minReleaseBranch = None
    if dataList:
        for dic in dataList:
            branchName = dic["name"]
            if branchName.startswith("release"):
                if minReleaseBranch is None:
                    minReleaseBranch = branchName
                else:
                    minVersion = minReleaseBranch.split('/')[-1]
                    curVersion = branchName.split('/')[-1]
                    if LooseVersion(minVersion) > LooseVersion(curVersion):
                        minReleaseBranch = branchName

    return minReleaseBranch

# 请求HPX操作
# 获取远端的开发分支
def getIntegratableBranch():
    result = requests.get(API_FOR_REQUEST_STABLE_RELEASE_BRANCH)
    content = result.content.decode("utf8")
    content = json.loads(content)
    logger.info(f"请求最新的开发分支 {content}")

    branch = getStableBranchFor_imeituan(content)
    if not branch:
        raise Exception("未解析到稳定的开发分支")
    return branch

# 进行hpx打包, 返回 buildNumber
def requestHPXPackage(args, config):
    params = {
        "os": args.appPlatform,
        "appName": APP_TARGET_NAME,
        "buildTypeName": config["buildType"] if "buildType" in config.keys() else BUILD_TYPE_NAME,
        "branch": config["branch"],
        "messageReceivers": args.messageReceiver.split(","),
        "messageContent": args.description if len(args.description) > 0 else RECEIVER_MSG_CONTENT,
        "integrationList": config["integrationList"] if "integrationList" in config.keys() else []
    }
    if args.appPlatform == ANDROID_PLATFORM:
        params["so_integrity_check_enable"] = False

    if args.appPlatform == IOS_PLATFORM:
        params["resigned_ipa_bundle_id"] = RESIGN_BUNDLE_ID
        params["configuration"] = config["buildConfig"] if "buildConfig" in config.keys() else BUILD_CONFIGURATION
        global DOWNLOAD_IPA_KEY
        if params["configuration"] == "Release":
            params["buildTypeParamName"] = '二进制'
            DOWNLOAD_IPA_KEY = "resigned_ipa_path"
        else:
            DOWNLOAD_IPA_KEY = "app_download_url"
        params["branch"] = config["new_branch"]

    header = {
        "Content-Type": "application/json",
        'Authorization': AUTORIZATION
    }
    logger.info(f"HPX 打包参数 header: {header} params: {params}")
    result = requests.post(REQUEST_DOMAIN + '/api/open/build',
                           data=json.dumps(params),
                           headers=header)
    content = result.content.decode("utf8")
    content = json.loads(content)
    logger.info(f"获取打包信息 {content}")
    type = "Normal"
    if args.extra_info:
        type = "PR_TEST"
    if content['data']:
        data = content['data']
        buildNumber = data['buildNumber']
        # 获取HPX任务地址并上报打包状态
        hpx_task_url = data.get('taskDetailUrl', '')
        if args.nanoJobId and hpx_task_url:
            nano_api = NanoAPI(args.env, args.nanoJobId, "", args.build_url)
            nano_api.package_task_update(
                status=nano_api.STATUS_PACKAGING,
                hpx_task_url=hpx_task_url,
                reason="HPX打包中"
            )
            logger.info(f"已上报打包状态：打包中，HPX任务地址：{hpx_task_url}")
        return observer_package_status(type, 1, config, buildNumber, 60, args)
    else:
        raise Exception(content.get('error').get('message'))

# 触发前端打包
def build_front_end_package(args, bundleConfig):
    logger.info("触发前端打包")
    if bundleConfig is None:
        raise Exception("未获取到需要打包的配置")
    out_dir = get_test_path()
    os.chdir(out_dir)
    logger.info(f"切换到自动化目录 {out_dir}")

    branch = bundleConfig["branch"]
    if branch == "" or branch is None:
        raise Exception("未获取到需要打包的前端分支")
    logger.info(f"需要打包的分支 {branch}")

    # 下载远程仓库分支
    cloneCMD = f'git clone -b {branch} {bundleConfig["repo"]}'
    subprocess.call(cloneCMD, shell=True)
    logger.info(f"下载仓库 {cloneCMD}")

    # 切换到本地仓库目录
    gitRepoName = os.path.splitext(os.path.split(bundleConfig["repo"])[-1])[0]
    projDir = os.path.join(out_dir, gitRepoName)
    os.chdir(projDir)
    logger.info(f"切到仓库目录 {projDir}")

    front_prod = bundleConfig["prod"] == 1 if "prod" in bundleConfig.keys() else True
    if front_prod:
        yarn_cmd = f'yarn && yarn run build'
        subprocess.call(yarn_cmd, shell=True)
    else:
        yarn_cmd = f'yarn && yarn dev'
        process = subprocess.Popen(yarn_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=True)
        while True:
            line = process.stdout.readline()
            if "Watching" in str(line):
                process.terminate()
                break
        logger.info("process close")
    build_cmd = f'msc-cli preview -s dist --sdk-version={bundleConfig["mscSDKVersion"]}'
    logger.info(f"build_cmd {build_cmd}")
    process = os.popen(build_cmd)
    output = process.read()
    logger.info(f"output {output}")
    match_res = re.match(r"[\S\s]*\[upload\] imeituan URL:.*(imeituan://[-A-Za-z0-9+&@#/%?=~_|!:,.;]+[-A-Za-z0-9+&@#/%=~_|])[\S\s]*", output)
    if not match_res:
        raise Exception(f"前端打包失败，未能从输出中解析到包地址: {output}")
    package_url = match_res.group(1)
    if "business_param" in bundleConfig.keys():
        package_url = package_url + "&targetPath=" + urllib.parse.quote("/pages/detail/index?" + bundleConfig["business_param"])
    logger.info(f"package_url {package_url}")
    return package_url

def get_package_url_from_data(data):
    artifactInfo = data['artifactInfo']
    if artifactInfo:
        if APP_PLATFORM == IOS_PLATFORM:
            return artifactInfo[DOWNLOAD_IPA_KEY]
        else:
            download_url = artifactInfo['archives_download_url']
            return download_url['apk_aarch64']

def get_task_version_from_data(data):
    versionName = data['versionName']
    return versionName

# 获取app打包信息, 返回 IPA/APK 链接
def requestHPXTaskInfo(type, url, params, interval, first, get_data_func):
    result = None
    attempts = 0
    success = False
    while attempts < 3 and not success:
        try:
            result = sendHPXRequest(url, params, interval, first, get_data_func)
            success = True
        except:
            attempts += 1
            if attempts == 3:
                break
    tags = {}
    tags["status"] = "success" if success else "fail"
    tags["type"] = type
    monitor.report_package_rate(tags)
    return result

def sendHPXRequest(url, params, interval, first, get_data_func):
    header = {
        "Content-Type": "application/json",
        'Authorization': AUTORIZATION
    }
    result = requests.get(REQUEST_DOMAIN + url,
                          params=params,
                          headers=header)
    content = result.content.decode("utf8")
    content = json.loads(content)
    if first is True:
        logger.info(f"{content}")

    if len(content['data']) != 0:
        data = content['data']
        status = data['status']
        if status == 0:
            logger.info('未开始 😔')
        elif status == 1:
            logger.info('执行中 😊')
            time.sleep(interval)
            return sendHPXRequest(url, params, interval, False, get_data_func)
        elif status == 2:
            logger.info('成功 🤩')
            return get_data_func(data)
        elif status == 3:
            logger.info('失败')
            raise Exception("HPX 任务失败, url:", url)
        elif status == 4:
            logger.info('取消 🥺')
            raise Exception("HPX 任务被取消")
        elif status == 5:
            logger.info('未知 🧐')
            raise Exception("HPX 任务状态未知")
        elif status == 6:
            logger.info('超时 😢')
            raise Exception("HPX 任务超时")
        elif status == 7:
            logger.info('排队中 😄')
            time.sleep(interval)
            return sendHPXRequest(url, params, interval, False, get_data_func)
        else:
            logger.info('等待第三方回执 😅')
            raise Exception(f"HPX 任务状态异常: {status}")

# 修改 podfile 增加 MSCTEST 宏
def modify_podfile(packageConfig):
    out_dir = get_test_path()
    os.chdir(out_dir)
    logger.info(f"切换到自动化目录 {out_dir}")

    branch = packageConfig["branch"]

    gitRepoName = os.path.splitext(os.path.split(Git_REPO_URL)[-1])[0]
    projDir = os.path.join(out_dir, gitRepoName)

    if os.path.exists(projDir) is False:
        # 下载远程仓库分支
        cloneCMD = f'git clone -b {branch} {Git_REPO_URL}'
        subprocess.call(cloneCMD, shell=True)
        logger.info(f"下载仓库 {cloneCMD}")
        # 切换到本地仓库目录
        os.chdir(projDir)
        logger.info(f"切到仓库目录 {projDir}")
    else:
        # 切换到本地仓库目录
        os.chdir(projDir)
        logger.info(f"切到仓库目录 {projDir}")
        checkoutCMD = f'git checkout {branch}'
        subprocess.call(checkoutCMD, shell=True)

    # 获取本地分支名称，用于创建新分支名称
    if len(branch.split('/')) > 1:
        branchName = branch.split("/")[-1]
    else:
        branchName = branch

    dateStr = time.strftime("%Y%m%d_%H%M%S", time.localtime())
    check_new_branch = f'feature/msc_releaseTest_perf_test_{branch}_{dateStr}'
    checkCMD = f'git checkout -b {check_new_branch}'
    subprocess.call(checkCMD, shell=True)
    logger.info(f"从原有分支检出新分支 {checkCMD}")

    # 修改Podfile 文件
    alterPodFileAtProjDir(projDir)

    alterInfoPlist(os.path.join(projDir, gitRepoName) + "/Supporting Files/imeituan-Info.plist")

    # 提交代码到新的分支
    subprocess.call("git add .", shell=True)
    commit_cmd = f'git commit -m "Ones-{branchName} 支持 MSC  releaseTest 自动化性能测试" --author="{COMMIT_USER}"'
    subprocess.call(commit_cmd, shell=True)
    logger.info(f"提交代码到新的分支 {commit_cmd}")
    push_cmd = f'git push origin {check_new_branch}'
    subprocess.call(push_cmd, shell=True)
    logger.info(f"推送到远端 {push_cmd}")
    packageConfig["new_branch"] = check_new_branch
    return packageConfig

def request_snapshot(args, repo):
    params = {
        "os": "android",
        "componentName": "com.meituan.android.msc:interface",
        "buildTypeName": "组件发版-多 Module",
        "branch": repo["branch"],
        "messageReceivers": args.messageReceiver.split(","),
        "messageContent": "自动化性能测试发版",
        "buildTypeParamName": "自动化测试打包"
    }

    header = {
        "Content-Type": "application/json",
        'Authorization': AUTORIZATION
    }
    logger.info(f"HPX 安卓发版参数 header: {header} params: {params}")
    result = requests.post(REQUEST_DOMAIN + '/api/open/build',
                           data=json.dumps(params),
                           headers=header)
    content = result.content.decode("utf8")
    content = json.loads(content)
    logger.info(f"获取发版信息 {content}")
    type = "Normal"
    if args.extra_info:
        type = "PR_TEST"
    if content['data']:
        data = content['data']
        taskId = data['taskId']
        return observer_task_status(type, 1, None, taskId, 60, args)
    else:
        raise Exception(content.get('error').get('message'))

# 进行自动化性能测试流程
def buildPackage(args, packageConfig):
    logger.info("触发客户端打包")
    branch = packageConfig["branch"] if "branch" in packageConfig.keys() else None
    if branch is None or len(branch) <= 0:
        # 拉取远程分支
        branch = getIntegratableBranch()
    if branch == "" or branch is None:
        raise Exception("未获取到需要打包的分支")
    packageConfig["branch"] = branch
    logger.info(f"需要打包的分支 {branch}")

    if args.appPlatform == IOS_PLATFORM:
        packageConfig = modify_podfile(packageConfig)
    else:
        # 判断是 branch 进行 snapshot 打包，应用打包后的版本号
        modify_repo = []
        versionName = None
        if "integrationList" in packageConfig.keys():
            for repo in packageConfig["integrationList"]:
                if "type" in repo.keys() and repo["type"] == "branch" and repo["name"].find("msc") >= 0:
                    task_observer = request_snapshot(args, repo)
                    task_observer.start()
                    task_observer.join()
                    versionName = task_observer.package_version
                    break
            if versionName and len(versionName) > 0:
                integrationList = []
                for repo in packageConfig["integrationList"]:
                    if "type" in repo.keys() and repo["type"] == "branch" and repo["name"].find("msc") >= 0:
                        modify_repo = {}
                        modify_repo["name"] = repo["name"]
                        modify_repo["action"] = repo["action"]
                        modify_repo["type"] = "version"
                        modify_repo["version"] = versionName
                        integrationList.append(modify_repo)
                    else:
                        integrationList.append(repo)
                packageConfig["integrationList"] = integrationList
                logger.info(f"安卓发版后 integrationList {integrationList}")
    # hpx打包
    logger.info('请求hpx打包')
    return requestHPXPackage(args, packageConfig)

# 清空资源
def cleanSource(args):
    global OBSERVER_TEST_PACKAGE
    if args.appPlatform == IOS_PLATFORM:
        if OBSERVER_BASE_PACKAGE is not None:
            clean_branch(OBSERVER_BASE_PACKAGE.packageConfig)
            if OBSERVER_TEST_PACKAGE is not None and OBSERVER_BASE_PACKAGE == OBSERVER_TEST_PACKAGE:
                OBSERVER_TEST_PACKAGE = None
        if OBSERVER_TEST_PACKAGE is not None:
            clean_branch(OBSERVER_TEST_PACKAGE.packageConfig)

def clean_branch(packageConfig):
    if packageConfig is None:
        return
    if "new_branch" not in packageConfig.keys():
        return
    new_branch = packageConfig["new_branch"]
    logger.info(f"开始清理 {new_branch} 分支")

    out_dir = get_test_path() + "imeituan"
    os.chdir(out_dir)
    logger.info(f"切换到美团工程目录 {out_dir}")

    if new_branch is not None:
        # 删除分支
        check_org_branch_cmd = f'git checkout {packageConfig["branch"]}'
        subprocess.call(check_org_branch_cmd, shell=True)
        logger.info(f"切换回原分支 {check_org_branch_cmd}")
        # 等价于git branch --delete --force
        delete_new_branch_cmd = f'git branch -D {new_branch}'
        subprocess.call(delete_new_branch_cmd, shell=True)
        logger.info(f"删除本地分支 {delete_new_branch_cmd}")

        push_delete_cmd = f'git push origin --delete {new_branch}'
        subprocess.call(push_delete_cmd, shell=True)
        logger.info(f"删除远程分支 {push_delete_cmd}")
        global OBSERVER_BASE_PACKAGE
        if OBSERVER_BASE_PACKAGE and equal_config(packageConfig, OBSERVER_BASE_PACKAGE.packageConfig):
            OBSERVER_BASE_PACKAGE = None
        else:
            global OBSERVER_TEST_PACKAGE
            OBSERVER_TEST_PACKAGE = None
    os.chdir("../..")

def equal_config(dic1, dic2):
    if param_valid(dic1) is False or param_valid(dic2) is False:
        return False
    for dic1_list, dic2_list in zip(sorted(dic1), sorted(dic2)):
        if str(dic1[dic1_list]) != str(dic2[dic2_list]):
            return False
    return True

class observer_package_status(threading.Thread):
    def __init__(self, type, threadID, packageConfig, buildNumber, timeout, args):
        threading.Thread.__init__(self)
        self.threadID = threadID
        self.packageConfig = packageConfig
        self.buildNumber = buildNumber
        self.timeout = timeout
        self.package_url = ""
        self.type = type
        self.args = args
    def run(self):
        logger.info(f"开启监听 buildNumber {self.buildNumber}")
        try:
            self.package_url = requestHPXTaskInfo(self.type, '/api/open/getAppPackageInfo', {'appName': APP_TARGET_NAME, 'buildNumber': self.buildNumber}, self.timeout, True, get_package_url_from_data)
            logger.info(f"打包链接: {self.package_url}")
            
            # 打包成功，上报成功状态和包地址
            if self.args.nanoJobId and self.package_url:
                nano_api = NanoAPI(self.args.env, self.args.nanoJobId, "", self.args.build_url)
                nano_api.package_task_update(
                    status=nano_api.STATUS_SUCCESS,
                    test_package_url=self.package_url,
                    reason="打包成功"
                )
                logger.info(f"已上报打包成功状态，包地址：{self.package_url}")
        except Exception as e:
            logger.error(f"打包监听失败: {e}")
            # 打包失败，上报失败状态
            if self.args.nanoJobId:
                nano_api = NanoAPI(self.args.env, self.args.nanoJobId, "", self.args.build_url)
                nano_api.package_task_update(
                    status=nano_api.STATUS_FAILED,
                    reason=f"打包失败: {str(e)}"
                )
                logger.info(f"已上报打包失败状态：{str(e)}")
            raise e

class observer_task_status(threading.Thread):
    def __init__(self, type, threadID, packageConfig, taskId, timeout, args):
        threading.Thread.__init__(self)
        self.threadID = threadID
        self.packageConfig = packageConfig
        self.taskId = taskId
        self.timeout = timeout
        self.package_version = ""
        self.type = type
        self.args = args
    def run(self):
        logger.info(f"开启监听 taskId {self.taskId}")
        self.package_version = requestHPXTaskInfo(self.type, '/api/open/getTaskInfo', {'taskId': self.taskId}, self.timeout, True, get_task_version_from_data)
        logger.info(f"发版版本: {self.package_version}")

OBSERVER_BASE_PACKAGE = None
OBSERVER_TEST_PACKAGE = None

# 进行自动化测试，并保证清理资源
def execute(args):
    global execution_exception

    try:
        tags = {}
        tags["os"] = args.appPlatform
        PerfAPI().init_perf(tags)
        logger.info(f"参数job_type: {args.job_type}")
        logger.info(f"参数scheduler_job_id: {args.scheduler_job_id}")
        if param_valid(args.baseMSCURL) is False and param_valid(args.baseMSCURLConfig) is True:
            logger.info("baseMSCURL is None")
            args.baseMSCURL = build_front_end_package(args, args.baseMSCURLConfig)
        if param_valid(args.testMSCURL) is False:
            logger.info("testMSCURL is None")
            if param_valid(args.testMSCURLConfig) is True or (equal_config(args.baseMSCURLConfig, args.testMSCURLConfig) is False and param_valid(args.baseMSCURLConfig) is True):
                args.testMSCURL = build_front_end_package(args, args.testMSCURLConfig)
            else:
                logger.info(f"实验组前端打包参数复用 URL {args.baseMSCURL}")
                args.testMSCURL = args.baseMSCURL

        logger.info(f"baseMSCURL: {args.baseMSCURL}")
        logger.info(f"testMSCURL: {args.testMSCURL}")

        threads = []
        global OBSERVER_BASE_PACKAGE
        global OBSERVER_TEST_PACKAGE
        if param_valid(args.basePackage) is False and param_valid(args.basePackageConfig) is True:
            logger.info("basePackage is None")
            OBSERVER_BASE_PACKAGE = buildPackage(args, args.basePackageConfig)
            OBSERVER_BASE_PACKAGE.start()
            threads.append(OBSERVER_BASE_PACKAGE)

        if param_valid(args.testPackage) is False:
            logger.info("testPackage is None")
            if param_valid(args.testPackageConfig) is True and equal_config(args.basePackageConfig, args.testPackageConfig) is False:
                OBSERVER_TEST_PACKAGE = buildPackage(args, args.testPackageConfig)
                OBSERVER_TEST_PACKAGE.start()
                threads.append(OBSERVER_TEST_PACKAGE)
            elif OBSERVER_BASE_PACKAGE:
                logger.info("客户端打包参数一致，复用打包任务")
                OBSERVER_TEST_PACKAGE = OBSERVER_BASE_PACKAGE
            else:
                logger.info(f"复用 basePackage {args.basePackage}")
                args.testPackage = args.basePackage

        # 监听打包
        if OBSERVER_BASE_PACKAGE or OBSERVER_TEST_PACKAGE:
            logger.info("监听打包结果")
            # 等待所有线程完成
            for t in threads:
                t.join()
            logger.info("打包结果监听完成")
            if OBSERVER_BASE_PACKAGE is not None:
                args.basePackage = OBSERVER_BASE_PACKAGE.package_url
                if args.basePackage is None or len(args.basePackage) <= 0:
                    raise Exception("对照包打包失败")
            if OBSERVER_TEST_PACKAGE is not None:
                args.testPackage = OBSERVER_TEST_PACKAGE.package_url
                if args.testPackage is None or len(args.testPackage) <= 0:
                    raise Exception("实验包打包失败")

        logger.info(f"basePackage {args.basePackage}")
        logger.info(f"testPackage {args.testPackage}")
        logger.info(f"job_type: {args.job_type}")
        logger.info(f"scheduler_job_id: {args.scheduler_job_id}")
        # 检查是否是定时任务且需要触发每日性能测试
        if (hasattr(args, 'job_type') and args.job_type == 1 and 
            hasattr(args, 'scheduler_job_id') and args.scheduler_job_id is not None and 
            args.scheduler_job_id != ""):
            logger.info("检测到定时任务，触发每日性能测试")
            trigger_data = {
                "schedulerJobId": int(args.scheduler_job_id),
                "testPackageUrl": args.testPackage
            }
            try:
                NanoAPI(args.env).trigger_daily_performance_test(trigger_data)
                logger.info("每日性能测试触发成功")
            except Exception as e:
                logger.error(f"触发每日性能测试失败: {e}")
        
        elif args.operationType == "打包+测试":
            logger.info("触发自动化性能测试")
            deviceIdDic = {}
            deviceTypeDic = {}
            if args.appPlatform == IOS_PLATFORM:
                deviceIdDic = IOS_DEVICE_ID_DIC
                deviceTypeDic = IOS_DEVICE_TYPE_DIC
            else:
                deviceIdDic = ANDROID_DEVICE_ID_DIC
                deviceTypeDic = ANDROID_DEVICE_TYPE_DIC
            deviceIds = []
            for device in args.deviceType.split(","):
                if args.nanoJobId is None:
                    perfTestData = PerfTestData(args.testJobName, args.description, args.baseMSCURL, args.testMSCURL,
                                                args.basePackage, args.testPackage, args.messageReceiver,
                                                args.executeCount, args.caseName, deviceIdDic[device], args.branch,
                                                None, args.containerUrl)
                    triggerPerfTest(perfTestData)
                if device in deviceIdDic.keys():
                    deviceIds.append(deviceIdDic[device])
                elif device in deviceTypeDic.keys():
                    deviceIds.append(device)
            osType = "Android"
            if args.appPlatform == IOS_PLATFORM:
                osType = "iOS"
            # 构建 create_task 参数，安全处理新增的可选参数
            task_params = {
                "os": osType,
                "mis": args.messageReceiver.split(",")[0],
                "deviceId": deviceIds,
                "runTime": int(args.executeCount),
                "caseType": get_case_id(args.caseName),
                "jobType": 0,
                "messageReceivers": args.messageReceiver.split(","),
                "description": args.description,
                "basePackageUrl": args.basePackage,
                "baseBundleUrl": args.baseMSCURL,
                "testPackageUrl": args.testPackage,
                "testBundleUrl": args.testMSCURL,
                "containerUrl": args.containerUrl,
                "branch": args.branch,
                "pageType": args.pageType,
                "isDisableDebug": 1
            }
            
            # 添加可选的新参数
            if hasattr(args, 'job_type') and args.job_type is not None:
                task_params["jobType"] = args.job_type
            if hasattr(args, 'scheduler_job_id') and args.scheduler_job_id is not None:
                task_params["schedulerJobId"] = args.scheduler_job_id
                
            NanoAPI(args.env).create_task(task_params)
        return args
    except Exception as exp:
        logger.error(f"执行异常: {exp}")
        execution_exception = exp
        # 在异常发生时立即上报失败状态
        if args.nanoJobId:
            logger.info("执行异常，上报失败状态")
            nano_api = NanoAPI(args.env, args.nanoJobId, "", args.build_url)
            nano_api.package_task_update(
                status=nano_api.STATUS_FAILED,
                reason=f"执行失败: {str(exp)}"
            )
    finally:
        if args.nanoJobId:
            logger.info("上报任务结束")
            success = execution_exception is None
            # 构造最终状态数据
            final_data = {
                "status": 1 if success else 0,
                "reason": "执行成功" if success else f"执行失败: {str(execution_exception)}" if execution_exception else "执行失败",
                "result": 1 if success else 0
            }
            
            # 如果执行成功且有测试包地址，添加到结束状态中
            if success and hasattr(args, 'testPackage') and args.testPackage:
                final_data["testPackageUrl"] = args.testPackage
            
            # 始终调用 package_task_end 让后端更新结束时间
            NanoAPI(args.env, args.nanoJobId, "", args.build_url).package_task_end(final_data)
                
        cleanSource(args)
        if execution_exception:
            raise execution_exception

def modify_config(config, platform=None):
    if param_valid(config) is False:
        return
    if "integrationList" in config.keys():
        for repo in config["integrationList"]:
            if repo["name"] not in ["MSC", "SAKDDDMSCAdaptor", "SAKHorn", "MMPCommonSDK", "MMPMETAdapter"]:
                continue
            if "type" in repo.keys() and repo["type"] == "version":
                repo["type"] = "tag"
            if "version" in repo.keys():
                repo["tag"] = repo["version"]
                del repo["version"]
        
        # iOS平台默认组件
        if platform == IOS_PLATFORM:
            # 默认添加 RCFDebugKit 组件
            config["integrationList"].append({
                "action": "update",
                "name": "RCFDebugKit",
                "type": "branch",
                "branch": "feature/debug_C"
            })
            
            # 默认添加 SAKBaseModel 组件
            config["integrationList"].append({
                "action": "update", 
                "name": "SAKBaseModel",
                "type": "branch",
                "branch": "feature/PTYF-90570527/appmock_for_releaseTest"
            })
            config["integrationList"].append({
                "action": "update",
                "name": "METLauncher",
                "type": "branch",
                "branch": "feature/PTYF-90570527/appmock_for_releaseTest"
            })

            # 默认添加 MRNDebugKit 组件
            config["integrationList"].append({
                "action": "update",
                "name": "MRNDebugKit",
                "type": "branch",
                "branch": "feature/PTYF-90533055/mrn_release_lock"
            })
            
            # 默认添加 MRN 组件
            config["integrationList"].append({
                "action": "update",
                "name": "MRN",
                "type": "branch",
                "branch": "feature/PTYF-90533055/mrn_release_loc"
            })
        
        # Android平台默认组件
        elif platform == ANDROID_PLATFORM:
            # 默认添加 com.meituan.android.mrn:mrn 组件
            config["integrationList"].append({
                "action": "update",
                "name": "com.meituan.android.mrn:mrn",
                "type": "version",
                "version": "3.1238.204-link6"
            })
        
        if "branch" in config.keys() and ('12.3.400' in config["branch"] or '12.4.200' in config["branch"]):
            config["integrationList"].append({
                "action": "update",
                "name": "CIPFSPService",
                "type": "branch",
                "branch": "feature/ONES-60219919/FFP上报日志"
            })
    else:
        # 如果没有 integrationList，创建一个并添加默认组件
        config["integrationList"] = []
        
        # iOS平台默认组件
        if platform == IOS_PLATFORM:
            config["integrationList"].extend([
                {
                    "action": "update",
                    "name": "RCFDebugKit", 
                    "type": "branch",
                    "branch": "feature/debug_C"
                },
                {
                    "action": "update",
                    "name": "MRNDebugKit",
                    "type": "branch",
                    "branch": "feature/PTYF-90533055/mrn_release_lock"
                },
                {
                    "action": "update",
                    "name": "SAKBaseModel",
                    "type": "branch", 
                    "branch": "feature/PTYF-90570527/appmock_for_releaseTest"
                },
                {
                    "action": "update",
                    "name": "METLauncher",
                    "type": "branch", 
                    "branch": "feature/PTYF-90570527/appmock_for_releaseTest"
                },
                {
                    "action": "update",
                    "name": "MRN",
                    "type": "branch",
                    "branch": "feature/PTYF-90533055/mrn_release_loc"
                }
            ])
        
        # Android平台默认组件
        elif platform == ANDROID_PLATFORM:
            config["integrationList"].append({
                "action": "update",
                "name": "com.meituan.android.mrn:mrn",
                "type": "version",
                "version": "3.1238.204-link6"
            })
    
    return config

def setInputParameters(args):
    global APP_PLATFORM
    APP_PLATFORM = args.appPlatform

    global APP_TARGET_NAME
    if args.appPlatform == IOS_PLATFORM:
        APP_TARGET_NAME = "imeituan"
    else:
        APP_TARGET_NAME = "com.sankuai.meituan"

    global API_FOR_REQUEST_STABLE_RELEASE_BRANCH
    API_FOR_REQUEST_STABLE_RELEASE_BRANCH = f"https://hpx.sankuai.com/api/open/getIntegratableBranches?appName={APP_TARGET_NAME}"

    global BUILD_TYPE_NAME
    if args.appPlatform == IOS_PLATFORM:
        BUILD_TYPE_NAME = "ReleaseTest打包"
    else:
        BUILD_TYPE_NAME = "功能测试包-Release包"

    has_test_bundle = args.testMSCURL or args.testMSCURLConfig
    has_test_package = args.baseMSCURL or args.basePackageConfig
    if (has_test_bundle or has_test_package) == False:
        args.testPackage = args.basePackage
        args.testPackageConfig = args.basePackageConfig
        args.testMSCURL = args.baseMSCURL
        args.testMSCURLConfig = args.baseMSCURLConfig
        args.baseMSCURL = None
        args.baseMSCURLConfig = None
        args.basePackage = None
        args.basePackageConfig = None

    args.basePackageConfig = transferStrToJson(args.basePackageConfig)
    args.testPackageConfig = transferStrToJson(args.testPackageConfig)
    args.baseMSCURLConfig = transferStrToJson(args.baseMSCURLConfig)
    args.testMSCURLConfig = transferStrToJson(args.testMSCURLConfig)

    if args.appPlatform == IOS_PLATFORM:
        args.basePackageConfig = modify_config(args.basePackageConfig, IOS_PLATFORM)
        args.testPackageConfig = modify_config(args.testPackageConfig, IOS_PLATFORM)
    else:
        # Android平台也需要处理默认组件
        args.basePackageConfig = modify_config(args.basePackageConfig, ANDROID_PLATFORM)
        args.testPackageConfig = modify_config(args.testPackageConfig, ANDROID_PLATFORM)

    return args

def buildPackageAndTest(args):
    args = setInputParameters(args)
    return execute(args)

def init():
    parser = argparse.ArgumentParser(description="auto create IPA and execute perf test")

    parser.add_argument("--operationType",
                        help="操作类型",
                        required=True)

    parser.add_argument("--appPlatform",
                        help="App平台",
                        required=True)

    parser.add_argument("--basePackage",
                        help="对照组美团应用包",
                        required=False)

    parser.add_argument("--testPackage",
                        help="实验组美团应用包",
                        required=False)

    parser.add_argument("--basePackageConfig",
                        help="实验组美团应用包打包配置",
                        required=False)

    parser.add_argument("--testPackageConfig",
                        help="实验组美团应用包打包配置",
                        required=False)

    parser.add_argument("--baseMSCURL",
                        help="对照 MSC 链接",
                        required=False)

    parser.add_argument("--testMSCURL",
                        help="实验 MSC 链接",
                        required=False)

    parser.add_argument("--baseMSCURLConfig",
                        help="对照 MSC 业务包打包配置",
                        required=False)

    parser.add_argument("--testMSCURLConfig",
                        help="实验 MSC 业务包打包配置",
                        required=False)

    parser.add_argument("--caseName",
                        help="用例")

    parser.add_argument("--description",
                        help="任务描述")

    parser.add_argument("--messageReceiver",
                        help="接收人")

    parser.add_argument("--executeCount",
                        help="性能测试执行次数")

    parser.add_argument("--deviceType",
                        help="测试设备类型，高端,中端,低端 或者 deviceId 逗号隔开")

    parser.add_argument("--branch",
                        help="MSC 性能测试仓库分支")

    parser.add_argument("--containerUrl",
                        help="widget 容器 url")

    parser.add_argument("--nanoJobId",
                        help="nano 任务 id",
                        required=False)

    parser.add_argument("--pageType",
                        help="页面类型")

    parser.add_argument('--build-url',
                        help='build url of jenkins job',
                        required=True)

    parser.add_argument('--build-number',
                        help='build number of jenkins job',
                        required=True)
    parser.add_argument('--env',
                        help='nano 环境',
                        default="prod",
                        required=False)
    parser.add_argument('--extra-info',
                        help='PR 性能测试信息',
                        required=False)

    parser.add_argument('--job-type',
                        help='任务类型',
                        type=int,
                        required=False)

    parser.add_argument('--scheduler-job-id',
                        help='定时任务id',
                        required=False)

    args = parser.parse_args()
    name = 'msc_performance_test/监测工具回归测试'
    if os.getenv('MSCProd') == "1":
        name = 'msc_performance_test/MSC_Perf_Test'
    args.testJobName = name
    logger.info(f"传入的参数 {args}")

    if args.nanoJobId:
        logger.info("上报任务开始")
        NanoAPI(args.env, int(args.nanoJobId), "", args.build_url).package_task_start()
    buildPackageAndTest(args)

if __name__ == "__main__":
    init()