#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Android自动打包和测试脚本
流程：
1. 读取config_Android.json配置文件
2. 调用build_meituan_and_test.py中的打包逻辑
3. 获取并显示打包结果URL
4. 使用打包结果和配置创建测试任务
"""

import os
import sys
import json
import argparse
import logging
import time
import traceback
import datetime
import requests
import subprocess
import re
from urllib.parse import quote

# 显示环境信息
print("Python版本:", sys.version)
print("Python路径:", sys.executable)
print("当前工作目录:", os.getcwd())

# 尝试导入numpy，并提供详细错误信息
try:
    import numpy
    print(f"成功导入numpy {numpy.__version__}")
except ImportError as e:
    print("=" * 60)
    print(f"无法导入numpy: {e}")
    print(f"Python路径: {sys.executable}")
    print(f"Python路径列表: {sys.path}")
    print("请运行以下命令安装numpy:")
    print(f"{sys.executable} -m pip install numpy")
    print("=" * 60)
    sys.exit(1)

# 检查必要的依赖库
def check_dependencies():
    missing_packages = []
    required_packages = ['requests', 'colorama']
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"成功导入 {package}")
        except ImportError:
            missing_packages.append(package)
            print(f"无法导入 {package}")
    
    return missing_packages

# 检查依赖并提供反馈
missing_packages = check_dependencies()
if missing_packages:
    print("=" * 60)
    print("缺少必要的依赖库:")
    for package in missing_packages:
        print(f"  - {package}")
    print("\n请通过以下命令安装缺失的依赖库:")
    print(f"{sys.executable} -m pip install {' '.join(missing_packages)}")
    print("=" * 60)
    sys.exit(1)  # 直接退出，避免继续执行导致更多错误

# 初始化日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Android_Build")

# 尝试导入colorama，如果不可用则使用无颜色版本
try:
    from colorama import Fore, Style, init
    init(autoreset=True)
    has_colorama = True
    
    # 创建彩色日志类
    class ColoredLogger:
        def __init__(self, name):
            self.logger = logging.getLogger(name)
            self.logger.setLevel(logging.INFO)
            
        def info(self, msg):
            self.logger.info(f"{Fore.GREEN}{msg}{Style.RESET_ALL}")
        
        def error(self, msg):
            self.logger.error(f"{Fore.RED}{msg}{Style.RESET_ALL}")
        
        def warning(self, msg):
            self.logger.warning(f"{Fore.YELLOW}{msg}{Style.RESET_ALL}")
            
except ImportError:
    has_colorama = False
    
    # 创建无颜色日志类
    class ColoredLogger:
        def __init__(self, name):
            self.logger = logging.getLogger(name)
            self.logger.setLevel(logging.INFO)
            
        def info(self, msg):
            self.logger.info(msg)
        
        def error(self, msg):
            self.logger.error(msg)
        
        def warning(self, msg):
            self.logger.warning(msg)

# 使用自定义日志类
logger = ColoredLogger("Android_Build")

# 添加上级目录到路径
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
print(f"添加上级目录到路径: {parent_dir}")
sys.path.append(parent_dir)

# 创建 jenkins 模块的模拟类，如果实际模块不存在
try:
    import jenkins
    print("成功导入 jenkins 模块")
except ImportError:
    print("jenkins 模块不存在，创建模拟模块...")
    # 创建一个模拟的 jenkins 模块
    class JenkinsMock:
        def __init__(self):
            self.name = "JenkinsMock"
        
        def build_job(self, *args, **kwargs):
            print(f"模拟 Jenkins 构建任务: args={args}, kwargs={kwargs}")
            return None
    
    # 动态创建模块
    import types
    jenkins = types.ModuleType('jenkins')
    jenkins.Jenkins = JenkinsMock
    sys.modules['jenkins'] = jenkins
    print("已创建 jenkins 模块模拟类")

# 尝试导入项目依赖
try:
    from constant import ANDROID_PLATFORM
    from case.common_func import param_valid
    from build_meituan_and_test import buildPackage, setInputParameters
    has_project_dependencies = True
    print("成功导入项目依赖模块")
except ImportError as e:
    error_msg = f"导入项目模块失败: {e}"
    error_trace = traceback.format_exc()
    print("=" * 60)
    print(error_msg)
    print("Python路径:")
    for p in sys.path:
        print(f"  - {p}")
    print("请确保您在正确的项目目录中运行此脚本。")
    
    # 检查问题文件是否存在
    constant_path = os.path.join(parent_dir, 'constant.py')
    common_func_path = os.path.join(parent_dir, 'case', 'common_func.py')
    build_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_meituan_and_test.py')
    
    print("尝试检查以下目录是否存在:")
    print(f"  - {constant_path} - {'存在' if os.path.exists(constant_path) else '不存在'}")
    print(f"  - {common_func_path} - {'存在' if os.path.exists(common_func_path) else '不存在'}")
    print(f"  - {build_file_path} - {'存在' if os.path.exists(build_file_path) else '不存在'}")
    
    print("错误详情:")
    print(error_trace)
    print("=" * 60)
    sys.exit(1)  # 直接退出，避免继续执行导致更多错误

class BuildArgs:
    """构建参数对象，用于传递给打包函数"""
    def __init__(self):
        self.appPlatform = ANDROID_PLATFORM  # 使用常量
        self.description = ""
        self.messageReceiver = ""
        self.basePackage = None
        self.testPackage = None
        self.basePackageConfig = None
        self.testPackageConfig = None
        self.baseMSCURL = None
        self.testMSCURL = None
        self.baseMSCURLConfig = None
        self.testMSCURLConfig = None
        self.caseName = None
        self.executeCount = None
        self.deviceType = None
        self.branch = "master"
        self.containerUrl = ""
        self.nanoJobId = None
        self.pageType = None
        self.build_url = None
        self.env = "prod"
        self.extra_info = None
        self.operationType = "打包"

# 全局变量，用于存储成功的设备ID格式
successful_device_id_format = None

def load_config(config_path="config_Android.json"):
    """加载Android配置文件"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return config
    except FileNotFoundError:
        logger.error(f"配置文件 {config_path} 不存在")
        sys.exit(1)
    except json.JSONDecodeError:
        logger.error(f"配置文件 {config_path} 格式错误，无法解析JSON")
        sys.exit(1)
    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        sys.exit(1)

# 获取当前是今年的第几周
def get_current_week():
    today = datetime.datetime.now()
    return f"week{today.isocalendar()[1]}"

# 根据caseName转换为caseType
def get_case_type(case_name):
    case_map = {
        "test_cold_start": 0,
        "test_hot_start": 1,
        "test_pre_hot_start": 2,
        "test_business_pre_hot_start": 3,
        "test_native_start": 4,
        "test_cache_render_command_start": 5,  # 这个可能需要确认
        "test_msc_list": 7
    }
    
    # 如果无法映射，输出警告并默认使用冷启动
    if case_name not in case_map:
        logger.warning(f"未知的用例类型: {case_name}，将使用默认值0(冷启动)")
        return 0
        
    return case_map.get(case_name)

# 创建测试任务
def create_test_task(package_url, config, page, task):
    """
    创建测试任务
    :param package_url: 打包URL
    :param config: 配置文件
    :param page: 页面配置
    :param task: 任务配置
    """
    global successful_device_id_format
    
    # 准备API请求数据
    week_number = get_current_week()
    description = f"{week_number}-{task['description']}"
    
    # 解析messageReceiver
    message_receiver = config.get('messageReceiver', 'it_nano,liushuai90')
    message_receivers = message_receiver.split(',')
    
    # 准备设备ID - 使用之前成功的格式（如果有）
    if successful_device_id_format:
        logger.info(f"使用先前成功的设备ID格式: {successful_device_id_format['type']}")
        device_ids = successful_device_id_format['format']
    else:
        # 准备设备ID - 确保格式正确且为列表
        device_ids_raw = task['deviceId'].split(',')
        device_ids = []
        for device_id in device_ids_raw:
            device_id = device_id.strip()
            if device_id:  # 只添加非空ID
                device_ids.append(device_id)
    
        if not device_ids:
            logger.error(f"未找到有效的设备ID: {task['deviceId']}")
            return False
    
    # 获取caseType
    case_type = get_case_type(task['caseName'])
    
    # 获取msculr并清除可能的前导空格
    msculr = page.get('msculr', '').strip()
    
    # 准备API请求数据 - 按照成功的curl命令格式
    api_data = {
        "containerUrl": "",  # 使用空字符串
        "branch": "",        # 使用空字符串
        "messageReceivers": [message_receivers[0].strip()],  # 只使用第一个接收者，以数组形式
        "mis": "it_nano",    # 固定使用it_nano
        "os": "Android",     # 修改为Android
        "deviceId": device_ids,
        "caseType": case_type,
        "jobType": 0,
        "isDisableDebug": 1,
        "runTime": int(task.get('executeCount', 5)),
        "basePackageUrl": "",
        "baseBundleUrl": "",
        "testPackageUrl": package_url,
        "testBundleUrl": msculr,
        "description": description,
        "pageType": ""       # 保留pageType字段，但使用空字符串
    }
    
    # 打印完整的请求数据，用于调试（更详细的格式）
    print("\n" + "="*80)
    print(f"【请求详情】任务: {description}")
    print("-"*80)
    print("请求URL: http://nano.fe.test.sankuai.com/api/msc/fore/build")
    print("请求方法: POST")
    print("请求头: {'Content-Type': 'application/json'}")
    print("-"*80)
    print("请求体 (JSON格式):")
    print(json.dumps(api_data, indent=2, ensure_ascii=False))
    print("="*80 + "\n")
    
    # 发送API请求
    api_url = "http://nano.fe.test.sankuai.com/api/msc/fore/build"
    logger.info(f"创建测试任务: {description}")
    logger.info(f"测试URL: {msculr}")
    logger.info(f"设备ID: {device_ids}")
    logger.info(f"执行次数: {api_data['runTime']}")
    
    try:
        response = requests.post(api_url, json=api_data, timeout=30)
        response_data = response.json()
        
        # 打印完整的响应数据，用于调试
        print("\n" + "="*80)
        print(f"【响应详情】任务: {description}")
        print("-"*80)
        print(f"状态码: {response.status_code}")
        print(f"响应头: {dict(response.headers)}")
        print("-"*80)
        print("响应体 (JSON格式):")
        print(json.dumps(response_data, indent=2, ensure_ascii=False))
        print("="*80 + "\n")
        
        if response.status_code == 200 and response_data.get('status') == 0:
            logger.info(f"任务创建成功: {description}")
            return True
        else:
            logger.error(f"任务创建失败: {description}")
            logger.error(f"错误信息: {response_data}")
            
            # 不再尝试简化参数，直接返回失败
            return False
    except requests.exceptions.Timeout:
        logger.error(f"API请求超时: {description}")
        return False
    except Exception as e:
        logger.error(f"API请求异常: {e}")
        return False

# 使用curl命令创建测试任务
def create_test_task_with_curl(package_url, config, page, task):
    """
    使用curl命令创建测试任务（备用方法）
    :param package_url: 打包URL
    :param config: 配置文件
    :param page: 页面配置
    :param task: 任务配置
    """
    global successful_device_id_format
    
    try:
        # 准备API请求数据
        week_number = get_current_week()
        description = f"{week_number}-{task['description']}"
        
        # 解析messageReceiver
        message_receiver = config.get('messageReceiver', 'it_nano,liushuai90')
        message_receivers = message_receiver.split(',')
        
        # 准备设备ID - 使用之前成功的格式（如果有）
        if successful_device_id_format:
            logger.info(f"使用先前成功的设备ID格式: {successful_device_id_format['type']}")
            device_ids = successful_device_id_format['format']
        else:
            # 准备设备ID - 确保格式正确且为列表
            device_ids_raw = task['deviceId'].split(',')
            device_ids = []
            for device_id in device_ids_raw:
                device_id = device_id.strip()
                if device_id:  # 只添加非空ID
                    device_ids.append(device_id)
            
            if not device_ids:
                logger.error(f"未找到有效的设备ID: {task['deviceId']}")
                return False
            
        # 获取caseType
        case_type = get_case_type(task['caseName'])
        
        # 获取msculr并清除可能的前导空格
        msculr = page.get('msculr', '').strip()
        
        # 准备API请求数据 - 按照成功的curl命令格式
        api_data = {
            "containerUrl": "",  # 使用空字符串
            "branch": "",        # 使用空字符串
            "messageReceivers": [message_receivers[0].strip()],  # 只使用第一个接收者，以数组形式
            "mis": "it_nano",    # 固定使用it_nano
            "os": "Android",     # 修改为Android
            "deviceId": device_ids,
            "caseType": case_type,
            "jobType": 0,
            "isDisableDebug": 1,
            "runTime": int(task.get('executeCount', 5)),
            "basePackageUrl": "",
            "baseBundleUrl": "",
            "testPackageUrl": package_url,
            "testBundleUrl": msculr,
            "description": description,
            "pageType": ""       # 保留pageType字段，但使用空字符串
        }
        
        # 将API数据转换为JSON字符串
        json_data = json.dumps(api_data)
        
        # 打印curl请求详情
        print("\n" + "="*80)
        print(f"【CURL请求详情】任务: {description}")
        print("-"*80)
        print("请求URL: http://nano.fe.test.sankuai.com/api/msc/fore/build")
        print("请求方法: POST")
        print("请求头: {'Content-Type': 'application/json'}")
        print("-"*80)
        print("请求体 (JSON格式):")
        print(json.dumps(api_data, indent=2, ensure_ascii=False))
        print("="*80 + "\n")
        
        # 准备curl命令
        curl_cmd = [
            "curl", "-X", "POST",
            "http://nano.fe.test.sankuai.com/api/msc/fore/build",
            "-H", "Content-Type: application/json",
            "-d", json_data
        ]
        
        logger.info(f"使用curl创建测试任务: {description}")
        logger.info(f"curl命令: {' '.join(curl_cmd)}")
        
        # 执行curl命令
        result = subprocess.run(curl_cmd, capture_output=True, text=True)
        
        # 打印curl响应详情
        print("\n" + "="*80)
        print(f"【CURL响应详情】任务: {description}")
        print("-"*80)
        print(f"退出码: {result.returncode}")
        print("-"*80)
        print("标准输出:")
        print(result.stdout)
        
        if result.stderr:
            print("-"*80)
            print("标准错误:")
            print(result.stderr)
        
        print("="*80 + "\n")
        
        # 尝试解析JSON响应
        try:
            response_json = json.loads(result.stdout)
            print("\n" + "="*80)
            print(f"【CURL响应解析】任务: {description}")
            print("-"*80)
            print("响应体 (JSON格式):")
            print(json.dumps(response_json, indent=2, ensure_ascii=False))
            print("="*80 + "\n")
            
            # 检查成功响应
            if response_json.get('status') == 0 and response_json.get('msg') == "success":
                logger.info(f"使用curl任务创建成功: {description}")
                return True
            else:
                logger.error(f"使用curl任务创建失败: {description}")
                logger.error(f"响应: {response_json}")
                return False
                
        except json.JSONDecodeError:
            print("\n" + "="*80)
            print(f"【CURL响应解析失败】任务: {description}")
            print("响应不是有效的JSON格式")
            print("="*80 + "\n")
            
            # 直接检查输出中是否包含"success"
            if "success" in result.stdout:
                logger.info(f"使用curl任务创建成功: {description}")
                return True
        
        # 如果前面没有返回，则默认视为失败
        logger.error(f"使用curl任务创建失败: {description}")
        if result.stderr:
            logger.error(f"curl错误: {result.stderr}")
        return False
            
    except Exception as e:
        logger.error(f"使用curl创建任务异常: {e}")
        return False


# 新增获取最新分支的函数
def get_latest_branch(platform='iOS'):
    """
    从API获取最新的分支
    :param platform: 平台名称，'iOS'或'Android'
    :return: 最新的分支名称
    """
    try:
        if platform.lower() == 'ios':
            api_url = "http://nano.fe.test.sankuai.com/api//branches/ios"
        else:
            api_url = "http://nano.fe.test.sankuai.com/api//branches/android"
            
        logger.info(f"正在获取{platform}最新分支信息...")
        response = requests.get(api_url, timeout=30)
        
        if response.status_code != 200:
            logger.error(f"获取分支信息失败，状态码: {response.status_code}")
            return None
            
        data = response.json()
        
        if data.get('status') != 0 or not data.get('data'):
            logger.error(f"获取分支信息失败，响应: {data}")
            return None
            
        # 获取所有分支
        branches = data.get('data', [])
        
        if not branches:
            logger.error("未获取到有效的分支信息")
            return None
            
        # 提取版本号并排序
        version_pattern = r'release[_/](\d+)\.(\d+)\.(\d+)'
        branch_versions = []
        
        for branch in branches:
            match = re.match(version_pattern, branch)
            if match:
                major, minor, patch = map(int, match.groups())
                branch_versions.append((major, minor, patch, branch))
                
        if not branch_versions:
            logger.error(f"未能从分支列表中提取有效的版本号: {branches}")
            return branches[0]  # 如果无法解析版本号，返回第一个分支
            
        # 按版本号排序（降序）
        branch_versions.sort(reverse=True)
        latest_branch = branch_versions[0][3]
        
        logger.info(f"获取到最新的{platform}分支: {latest_branch}")
        return latest_branch
    except Exception as e:
        logger.error(f"获取最新分支异常: {e}")
        logger.error(traceback.format_exc())
        return None

def main():
    """
    主函数，处理打包和创建测试任务的流程
    注意：
    1. API请求的格式需要严格遵循特定格式，特别是以下字段：
       - "containerUrl": "" 使用空字符串
       - "branch": "" 使用空字符串
       - "messageReceivers": 必须是数组格式
       - "mis": "it_nano" 固定使用it_nano
       - "pageType": "" 保留但使用空字符串
    2. 设备ID必须使用数组格式，即使只有一个设备ID，如 ["5c4e7896"]
    3. 不接受字符串格式的设备ID，所有格式为字符串的请求(如单独ID或逗号分隔)均会返回400错误
    """
    try:
        # 解析命令行参数
        parser = argparse.ArgumentParser(description="Android自动打包和测试工具")
        parser.add_argument("--config", default="config_Android.json", help="配置文件路径")
        parser.add_argument("--build-url", default="", help="构建URL")
        args = parser.parse_args()
        
        # 获取配置文件路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(script_dir, args.config)
        
        # 加载配置
        logger.info(f"正在加载配置文件: {config_path}")
        config = load_config(config_path)
        
        # 创建打包参数
        build_args = BuildArgs()
        
        # 从配置文件中提取参数
        package_config = config.get('package', {})
        build_args.description = package_config.get('description', 'Android自动打包')
        build_args.messageReceiver = config.get('messageReceiver', '')  # 修改messageReceiver的读取位置
        build_args.basePackageConfig = package_config.get('packageConfig', {})
        
        # 获取最新的分支名称（而不是从配置中读取）
        latest_branch = get_latest_branch('Android')
        # 如果无法获取最新分支，则使用配置文件中的分支作为备选
        build_args.branch = latest_branch if latest_branch else config.get('branch', 'master')
        
        build_args.containerUrl = config.get('containerUrl', '')
        build_args.build_url = args.build_url
        
        # 显示打包配置信息
        logger.info(f"打包应用平台: {build_args.appPlatform}")
        logger.info(f"描述: {build_args.description}")
        logger.info(f"消息接收者: {build_args.messageReceiver}")
        logger.info(f"分支: {build_args.branch}")
        logger.info(f"构建URL: {build_args.build_url}")
        
        # 设置输入参数全局变量
        setInputParameters(build_args)
        
        # 执行打包
        logger.info("开始Android应用打包...")
        start_time = time.time()
        
        # 创建打包观察者
        observer = buildPackage(build_args, build_args.basePackageConfig)
        
        # 启动观察者线程
        observer.start()
        
        # 等待打包完成，不显示进度条
        logger.info("打包进行中，请耐心等待...")
        try:
            # 等待观察者线程完成
            observer.join()
        except KeyboardInterrupt:
            logger.warning("用户中断，但打包过程仍在后台继续...")
            
        # 确保线程已完成
        logger.info("等待打包任务完成...")
        observer.join()
        
        # 打包完成
        end_time = time.time()
        elapsed_time = end_time - start_time
        
        # 获取打包URL
        package_url = observer.package_url
        
        # 显示打包结果
        if param_valid(package_url):
            if has_colorama:
                print("\n" + "="*60)
                print(f"{Fore.GREEN}Android打包成功!{Style.RESET_ALL}")
                print(f"耗时: {elapsed_time:.2f}秒")
                print(f"包下载地址: {Fore.CYAN}{package_url}{Style.RESET_ALL}")
                print("="*60 + "\n")
            else:
                print("\n" + "="*60)
                print("Android打包成功!")
                print(f"耗时: {elapsed_time:.2f}秒")
                print(f"包下载地址: {package_url}")
                print("="*60 + "\n")
                
            # 创建测试任务
            logger.info("开始创建测试任务...")
            pages = config.get('pages', [])
            
            success_count = 0
            total_tasks = 0
            
            for page in pages:
                page_name = page.get('name', '未命名页面')
                page_type = page.get('type', 'webview')
                tasks = page.get('tasks', [])
                
                logger.info(f"处理页面: {page_name} (类型: {page_type})")
                
                for task in tasks:
                    total_tasks += 1
                    task_desc = task.get('description', '未命名任务')
                    
                    logger.info(f"创建任务: {task_desc}")
                    
                    # 首先尝试使用Python请求创建
                    success = create_test_task(package_url, config, page, task)
                    
                    # 如果Python请求失败，尝试使用curl
                    if not success:
                        logger.info(f"Python请求失败，尝试使用curl创建任务: {task_desc}")
                        success = create_test_task_with_curl(package_url, config, page, task)
                    
                    if success:
                        success_count += 1
            
            # 显示任务创建汇总
            if has_colorama:
                print("\n" + "="*60)
                print(f"{Fore.GREEN}测试任务创建完成!{Style.RESET_ALL}")
                print(f"总任务数: {total_tasks}")
                print(f"成功创建: {success_count}")
                print(f"失败数量: {total_tasks - success_count}")
                print("="*60 + "\n")
            else:
                print("\n" + "="*60)
                print("测试任务创建完成!")
                print(f"总任务数: {total_tasks}")
                print(f"成功创建: {success_count}")
                print(f"失败数量: {total_tasks - success_count}")
                print("="*60 + "\n")
                
            return True
        else:
            logger.error("未获取到有效的打包URL")
            return False
            
    except KeyboardInterrupt:
        logger.error("用户中断操作")
        return False
    except Exception as e:
        logger.error(f"打包失败: {e}")
        logger.error(traceback.format_exc())
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)