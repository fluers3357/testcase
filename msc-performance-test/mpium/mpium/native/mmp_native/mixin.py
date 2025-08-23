import time
import logging
import json
import requests
from ...lib import url_util

class Mixin:
    def __init__(self):
        pass

    # 登录
    def mt_login(self, account, password, timeout=3):
        def login():
            return self.mt_input_login(account, password, timeout)
        return self.mini.app.call_block_wx_method("mtLogin", None, login)

    # 修改mmpsdk版本
    def change_sdk_version(self, mini, version=None):
        if version is None:
            logging.warning("Please input sdk version in the method")
            return False
        bundle = {}
        next_bundle = { "bundles": [] }
        test_mmpsdk = "https://msstest-corp.sankuai.com/v1/mss_YYj7uWYVx0aZutA5O5LKww==/mmp/mmpsdk.%s.json" % version
        prod_mmpsdk = "https://portal-portm.meituan.com/mmp/versions/%s" % version
        check_update_url = url_util.get_query_arg(self.qr_code, "checkUpdateUrl")
        response = None
        try:
            # 先获取test环境mmpsdk, 如果获取失败则获取prod环境mmpsdk
            response = requests.get(test_mmpsdk)
            if response.status_code != 200:
                response = requests.get(prod_mmpsdk)
        except Exception as e:
            logging.warning("Please check the mmp version exists of you set")
        data = response.json()
        dist = data.get("dist")
        mmpsdk = dist.get("zip")
        dioMmpsdk = dist.get("dio")
        try:
            last_update_data = requests.get(check_update_url)
            if last_update_data.status_code == 200:
                last_data = last_update_data.json()
                bundle = last_data.get("bundles")[0]
                bundle["mmpsdk"] = mmpsdk
                bundle["dioMmpsdk"] = dioMmpsdk
                next_bundle["bundles"].append(bundle)
        except Exception as e:
            logging.warning("The last update data was not obtained")
        # 把新生成的checkUpdateUrl写入portm
        url = "http://portm.sankuai.com/api/nisper"
        uri = "http://portal-portm.sankuai.com/test/jiangqifan/mmpium/%s" % int(round(time.time() * 1000))
        payload = json.dumps([
            "files.save",
            {
                "uri": uri,
                "type": 1,
                "value": json.dumps(next_bundle)
            }
        ])
        headers = {
            'Portm-AppKey': 'com.sankuai.fe.portm.manager',
            'Portm-AppSecret': 'a14c3323-ddf0-48fe-8e91-e0fdd46001d0',
            'Portm-token': 'bb1de849-db6a-4d7f-ac1d-adc7b343851c',
            'Content-Type': 'application/json'
        }
        response = requests.request("POST", url, headers=headers, data=payload)
        self.qr_code = url_util.update_query_args(self.qr_code, ["checkUpdateUrl", uri, "reload", "true"])
        self.mt_open_url(mini, self.qr_code)

    def check_location(self, params):
        providers = ["gps", "wifi", "network", "unkonwn"]
        result = None
        for k, v in params.items():
            if k == "provider":
                if v not in providers:
                    result = (f"provider expect to get one of {providers}, but '{v}'")
            else:
                if not isinstance(v, (int, float)):
                    result = (f"{k} expect type was <class 'int'> or <class 'float'>, but {type(v)}")
        return result

    # mock location
    def mt_mock_location(self, mini, params=None):
        if params is None or not isinstance(params, dict):
            raise Exception(f"mt_mock_location: params expect type was <class 'dict'>, but {type(params)}")
        check_result = self.check_location(params)
        if check_result is not None:
            raise Exception(f"mt_mock_location: {check_result}")
        mini.app.connection.send("MMPNative.mockLocation", params)

    # restore location
    def mt_restore_location(self, mini):
        mini.app.connection.send("MMPNative.restoreLocation", {})

    # set location sequence
    def mt_set_location_sequence(self, mini, params=None):
        if params is None or not isinstance(params, dict):
            raise Exception(f"mt_set_location_sequence: params expect type was <class 'dict'>, but {type(params)}")
        locations = params["locations"]
        for i in range(len(locations)):
            location = locations[i]
            check_result = self.check_location(location)
            if check_result is not None:
                raise Exception(f"mt_set_location_sequence: {check_result}")
        mini.app.connection.send("MMPNative.setLocationSequence", params)

    # open url
    def mt_open_url(self, mini, url=None):
        if url is None:
            raise Exception(f"mt_open_url: url is empty")
        mini.app.connection.send("MMPNative.openUrl", { "url": url })