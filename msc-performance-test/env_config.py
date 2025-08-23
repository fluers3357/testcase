import json
import os
from case.common_func import getAndroidDeviceType
from constant import *
import sys

def get_json_data(platform, project_path, device_id, pre_launch_url, task_desc, container_url, package=None):
    if platform == "android":
        filename = "perf_android_config.json"
    elif platform == "harmony":
        filename = "perf_harmony_config.json"
    else:
        filename = "perf_ios_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        deviceDesc = ''
        if pre_launch_url != "":
            params["pre_launch_url"] = pre_launch_url
        if container_url != "":
            params["container_url"] = container_url
        params["task_desc"] = task_desc
        
        # 只有Android平台处理package参数
        if platform == "android" and package is not None:
            # 直接设置到Python环境变量中
            os.environ['CONFIG_PACKAGE_PATH'] = package
        if platform == "android":
            params["os_type"] = 'android'
            params["project_path"] = project_path
            params["device_type"] = getAndroidDeviceType(device_id)
            params["device_desire"]["serial"] = device_id
            deviceDesc = "Android " + getAndroidDeviceType(device_id)
            # iQ008 使用minicap截图
            if device_id == '15674680310015V':
                params["device_desire"]["screen_shot_driver"] = 'minicap'
            else:
                if "screen_shot_driver" in params["device_desire"]:
                    del params["device_desire"]["screen_shot_driver"]
        elif platform == "harmony":
           params["os_type"] = 'harmony'
           params["device_type"] = HARMONY_DEVICE_TYPE_DIC[device_id]
           deviceDesc = "Harmony " + HARMONY_DEVICE_TYPE_DIC[device_id]
           params["device_desire"]["serial"] = device_id
           params["project_path"] = project_path
        else:
            params["os_type"] = 'ios'
            params["device_type"] = IOS_DEVICE_TYPE_DIC[device_id]
            deviceDesc = "iOS " + IOS_DEVICE_TYPE_DIC[device_id]
            params["device_desire"]["device_info"]["udid"] = device_id
            params["project_path"] = project_path
        params["device_desc"] = deviceDesc
        dict = params
    f.close()
    return dict

def set_base_bundle_url(platform, base_bundle_url):
    if platform == "android":
        filename = "list_android_config.json"
    elif platform == "harmony":
        filename = "list_harmony_config.json"
    else:
        filename = "list_ios_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        params["base_bundle_url"] = base_bundle_url
    f.close()
    return params

def get_list_json_data(platform, project_path, device_id, pre_launch_url, test_count):
    if platform == "android":
        filename = "list_android_config.json"
    else:
        filename = "list_ios_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        deviceDesc = ''
        if pre_launch_url != "":
            params["pre_launch_url"] = pre_launch_url
        if platform == "android":
            params["os_type"] = 'android'
            params["device_desire"]["serial"] = device_id
            params["project_path"] = project_path
            params["device_type"] = getAndroidDeviceType(device_id)
            # iQ008 使用minicap截图
            if device_id == '15674680310015V':
                params["device_desire"]["screen_shot_driver"] = 'minicap'
            else:
                if "screen_shot_driver" in params["device_desire"]:
                    del params["device_desire"]["screen_shot_driver"]
        elif platform == "harmony":
            params["os_type"] = 'harmony'
            params["device_type"] = HARMONY_DEVICE_TYPE_DIC[device_id]
            params["device_desire"]["serial"] = device_id
            params["project_path"] = project_path
        else:
            params["os_type"] = 'ios'
            params["device_type"] = IOS_DEVICE_TYPE_DIC[device_id]
            params["device_desire"]["device_info"]["udid"] = device_id
            params["project_path"] = project_path
        params["test_count"] = test_count
        dict = params
    f.close()
    return dict

def set_list_execute_config(platform, action_config, timeDic):
    if platform == "android":
        filename = "list_android_config.json"
    elif platform == "harmony":
       filename = "list_harmony_config.json"
    else:
        filename = "list_ios_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        params["list_action_config"] = action_config
        params["list_time_dic"] = timeDic
        dict = params
    f.close()
    append_config_to_result(action_config, timeDic)
    return dict

def append_config_to_result(action_config, timeDic):
    """将配置参数追加到 result/params.json 文件中"""
    result_dir = "result"
    if not os.path.exists(result_dir):
        os.makedirs(result_dir)
    params_file = os.path.join(result_dir, "params.json")
    if os.path.exists(params_file):
        with open(params_file, 'r') as f:
            try:
                existing_config = json.load(f)
            except Exception:
                existing_config = {}
    else:
        existing_config = {}
    # 创建新的配置字典
    config_to_update = {
        "list_action_config": action_config,  # 直接存储列表
        "list_time_dic": timeDic             # 直接存储字典
    }

    existing_config.update(config_to_update)

    with open(params_file, 'w') as f:
        json.dump(existing_config, f, indent=4, ensure_ascii=False)

def set_webdriver_2_json(appium_server_url, appium_session_id, appPackage):
    filename = "perf_android_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        params["device_desire"]["android_native_driver"] = "appium"
        params["device_desire"]['appium_server_url'] = appium_server_url
        params["device_desire"]['appium_session_id'] = appium_session_id
        params['device_desire']['device_info']["package_name"] = appPackage
        dict = params
    f.close()
    write_json_data("android", dict)

def set_webdriver_list_json(appium_server_url, appium_session_id, appPackage):
    filename = "list_android_config.json"
    with open(filename, 'rb') as f:
        params = json.load(f)
        params["device_desire"]["android_native_driver"] = "appium"
        params["device_desire"]['appium_server_url'] = appium_server_url
        params["device_desire"]['appium_session_id'] = appium_session_id
        params['device_desire']['device_info']["package_name"] = appPackage
        dict = params
    f.close()
    write_list_json_data("android", dict)

def get_json_data2(platform):
    if platform == "android":
        filename = "perf_android_config.json"
    elif platform == "harmony":
        filename = "perf_harmony_config.json"
    else:
        filename = "perf_ios_config.json"
    with open(filename, 'rb') as f:
        return json.load(f)

def write_json_data(platform, dict):
    if platform == "android":
        filename = "perf_android_config.json"
    elif platform == "harmony":
        filename = "perf_harmony_config.json"
    else:
        filename = "perf_ios_config.json"
    with open(filename, 'w') as r:
        json.dump(dict, r, indent=4, ensure_ascii=False)
    r.close()

def write_list_json_data(platform, dict):
    if platform == "android":
        filename = "list_android_config.json"
    elif platform == "harmony":
        filename = "list_harmony_config.json"
    else:
        filename = "list_ios_config.json"
    with open(filename, 'w') as r:
        json.dump(dict, r, indent=4, ensure_ascii=False)
    r.close()


def del_result_file():
    if os.path.exists("result.txt"):
        os.remove("result.txt")


"""
if __name__ == '__main__':
    platform = sys.argv[1]
    project_path = sys.argv[2]
    device_id = sys.argv[3]
    the_revised_dict = get_json_data(platform, project_path, device_id)
    write_json_data(the_revised_dict)
"""
