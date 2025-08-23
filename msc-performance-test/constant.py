#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import os
import re

DEBUG = False

ANDROID_PLATFORM = "android"
IOS_PLATFORM = "ios"
HARMONY_PLATFORM = "harmony"

LOG_FILE_NAME = "container_time.log"

BASE_GROUP = "base"
TEST_GROUP = "test"
PRE_LAUNCH_GROUP = "pre_launch"

BASE_RESULT_FILE_PATH = "/result/base"
TEST_RESULT_FILE_PATH = "/result/test"
PRE_LAUNCH_RESULT_FILE_PATH = "/result/pre_launch"

# 根据这个文件前缀判断性能数据结果文件
BASE_RESULT_FILE_NAME = "result_base.json"
TEST_RESULT_FILE_NAME = "result_test.json"

PARAMS_FILE_PATH = "./result/params.json"

PAGE_DESC = {
    "7122f6e193de47c1": {
        "/pages/detail/index": "闪购详情页",
        "/pages/store/index": "闪购商家页"
    }
}

CASE_NAME_DICT = {
        "test_cold_start": "冷启动",
        "test_pre_hot_start": "预热启动",
        "test_cache_render_command_start": "缓存渲染指令模式",
        "test_hot_start": "热启动",
        "test_env_config": "预启动环境配置",
        "test_business_pre_hot_start": "业务预热",
        "test_cold_start_clean": "冷启动并清理缓存",
        "test_pre_hot_start_warn": "预热启动波动告警",
        "test_preload_shop_hot_start": "预热启动",
        "test_preload_shop_cold_start": "冷启动",
        "test_native_start": "native页面测试",
        "test_all_goods_cold_start": "全部商品页冷启动",
        "test_all_goods_pre_hot_start": "全部商品页预热启动",
        "test_native_env_config": "native预启动",
        "test_all_goods_env_config": "全部商品预启动",
        "test_msc_list": "列表滑动"
    }

REMOVE_FIRST_ENTRY_CASE_BLOCK_LIST = ()

ENABLE_TIMER_MODE_KEY = "enableTimerMode"

MPIUM_MODULE_PATH=os.path.join(os.path.dirname(__file__), 'mpium')

# Python interpreter path for virtual environment
PYTHON_INTERPRETER = os.path.join(os.path.dirname(__file__), 'python3Env', 'bin', 'python')

# tidevice command using virtual environment
TIDEVICE_CMD = f"{PYTHON_INTERPRETER} -m tidevice"

APP_ID_PATTERN = re.compile('.*mscAppId=([^,]+).*')
ANDROID_FP_PATTERN = re.compile(r".*(?:(?:key='msc\.page\.create\.to\.load\.duration'.*value=)|(?:\"key\":\"msc\.page\.create\.to\.load\.duration\".*\"value\":))(-?[\d.]+).*")
IOS_FP_PATTERN = re.compile(".*upload msc.page.create.to.load.duration, value:\s*(-?[\d.]+).*")
HARMONY_FP_PATTERN = re.compile(".*key='msc.page.create.to.load.duration'.*value=(-?[\d.]+).*")

# native 页面的log：MSC-I-weaver-delay-worker-FFP: FFP, value: 2081 , endTimeStamp: 1667456362554 tags: {reachBottom=notReached, costMs=5, tType=native, fType=success, pageUrl=imeituan://www.meituan.com/mmp?appId=mmp_87dffc23944d&targetPath=%2FmtMall%2Fsub_flow%2FcategoryAggregated%2Findex%3FrequestSource%3Dmain_region%26bumpTopSpu%3D1%26g_source%3D262%26poiId%3D155171%26spuId%3D8636568928%26skuId%3D11213437001%26topSpuId%3D8636568928%26selLat%3D40008695%26selLng%3D116487353%26addressType%3D1%26useSearch%3D0%26isSimplePage%3D1, pagePath=imeituan://www.meituan.com/mmp, renderRate=0.0, nPage=com.meituan.mmp.lib.RouterCenterActivity, lType=nStart}
# mmp 页面的 log：MSC-I-weaver-delay-worker-FFP: FFP, value: 10364 , endTimeStamp: 1667456114893 tags: {createMs=1667456114893, mmp_appname=gh_84b9766b95bc, endMs=1.667456114893E12, $sr=0.1, tType=mmp, fType=success, pageNavStart=1.667456104529E12, useFallbackNavStart=false, eType=success, mmp_appid=gh_84b9766b95bc, pagePath=/pages/index/index, nPage=com.meituan.android.pt.homepage.activity.MainActivity, reachBottom=reached, costMs=208, mmp_version=5.28.3.20221031153638, appId=gh_84b9766b95bc, fpTime=1.667456108049E12, pageUrl=/pages/index/index?widgetSize=, isSnapshot=false, renderRate=1.0, lType=c:msc:start}
# 未打印 tags 的log：MSC-I-weaver-delay-worker-FFP: FFP, value: 1356 , endTimeStamp: 1666938087531
ANDROID_FFP_MSC_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([.\d]+)\s*,\s*endTimeStamp:\s*(\d+).*')
ANDROID_FFP_NATIVE_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([.\d]+).*')
IOS_FFP_MSC_LOG_PATTERN = re.compile('.*FFP, value:\\s*([.\\d]+),\\s*isWidget\\s*=\\s*false.*')
IOS_Widget_FFP_MSC_LOG_PATTERN = re.compile(".*upload msc.ffp.stages.aligned, value:\s*(-?[\d.]+).*")
# IOS_Widget_FFP_MSC_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([\d.]+),\s*isWidget\s*=\s*true')
IOS_FFP_NATIVE_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([.\d]+)(,\s*isWidget\s*=\s*false|(?!,.*))$')
HARMONY_FFP_MSC_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([.\d]+)(,\s*isWidget\s*=\s*false|(?!,.*))$')
HARMONY_FFP_NATIVE_LOG_PATTERN = re.compile(r'.*FFP, value:\s*([.\d]+)(,\s*isWidget\s*=\s*false|(?!,.*))$')
# ANDROID_CODE_CACHE_PATTERN = re.compile(r'.*\bmsc\.page\.create\.to\.load\.duration\b.*\bcodeCacheLevel=all\b.*')
ANDROID_CHECK_UPDATE_MODE_PATTERN = re.compile(r'.*FFP:.*checkUpdateMode=cache.*')
ANDROID_PKG_MODE_PATTERN = re.compile(r'.*FFP:.*pkgMode=cache.*')

IOS_PERF_END_LOG = "MSC Perf Log End"
ANDROID_PERF_END_LOG = re.compile(r'.*(MSC Perf Log END|MSC Perf Log End).*')
HARMONY_PERF_END_LOG = "MSC Perf Log End"

FFP_PNG_NAME = "teardown"
FFP_PNG_FILE_NAME = "teardown.png"

# Appium
WDA = 'com.apple.test.WebDriverAgentRunner-Runner'
DEFAULT_PORT = 10000
MAIN_SCRIPT = '/Applications/Appium Server GUI.app/Contents/Resources/app/node_modules/appium/build/lib/main.js'
DEFAULT_SHORT_TIMEOUT = 3 * 60 * 1000  # 3mins
DEFAULT_LONG_TIMEOUT = 10 * 60 * 1000  # 10mins

# Android
DEVICE_TYPE_ANDROID = 'Android'
MEITUAN_PACKAGE_NAME = 'com.sankuai.meituan'
DEMO_PACKAGE_NAME = 'com.meituan.android.msc.sample'
ANDROID_MEITUAN_APP_NAME = 'com.sankuai.meituan'
MEITUAN_MAIN_ACTIVITY = 'com.meituan.android.pt.homepage.activity.MainActivity'
DEMO_MAIN_ACTIVITY = 'com.meituan.msc.lib.hera.sample.SampleActivity'
ANDROID_MEITUAN_ENV = '--es signin YES --es account 40000010 --es password mt40000010 --es countryCode 44 ' \
                      '--es skipAd YES --es isUITest YES --es t3Mock Yes'
ANDROID_PERMISSIONS = ['android.permission.ACCESS_COARSE_LOCATION', 'android.permission.ACCESS_FINE_LOCATION',
                       'android.permission.READ_PHONE_STATE', 'android.permission.READ_EXTERNAL_STORAGE',
                       'android.permission.WRITE_EXTERNAL_STORAGE', 'android.permission.POST_NOTIFICATIONS',
                       'android.permission.READ_MEDIA_AUDIO', 'android.permission.READ_MEDIA_VIDEO',
                       'android.permission.READ_MEDIA_IMAGES']
ANDROID_KEYS = ['start ~ App.attach+', 'App.attach+ ~ App.onCreate-', 'App.onCreate- ~ Main.init',
                'Main.init ~ Main.onResume-', 'Main.onResume- ~ complete', 'T1', 'T2', 'T2 End']
ANDROID_KEYS_SIMPLE = ['start ~ App.attach+', 'App.attach+ ~ App.onCreate-', 'T2 End']

# iOS
DEVICE_TYPE_IOS = 'iOS'
MEITUAN_BUNDLE_ID = 'com.meituan.imeituan'
MEITUAN_BUNDLE_ID_BETA = 'com.meituan.imeituan-beta'
IOS_MEITUAN_APP_NAME = 'imeituan'
IOS_KEYS = ['start ~ FirstObjcLoad', 'FirstObjcLoad ~ FoundationBegin', 'FoundationBegin ~ ForegroundEnd',
            'ForegroundEnd ~ LaunchCompleted', 'T1', 'T2', 'T2 End']
IOS_KEYS_SIMPLE = ['T2 End']
IOS_MEITUAN_ENV = {'launchTimeTest': 'YES', 'skipAd': 'YES', 'signin': 'YES',
                   'account': '40000010', 'password': 'mt40000010', 'countryCode': '44', 'msc_perf_test_enable': 'YES'}

# Harmony
DEVICE_TYPE_HARMONY = 'Harmony'
HMEITUAN_PACKAGE_NAME = 'com.sankuai.hmeituan'


# Device id
DID = {"00008101-001A10EA0C51001E": "iPhone12", "80e6b06258096f918fb443a368d2c37718cefde2": "iPhone8",
       '9bebf0d1': 'Mi10', '9b512987': 'Mi10-2',
       'd7a9c34c': 'Mi10-3', "c724e74963e0866c58213bc5e328b16f0a92fe0d": "xiaoyu",
       'MDX0220422007069': 'HuaweiP40Pro', '72b9d6ce0704': 'Mi5X-7',
       '326158e20504': 'Mi5X-6', '45dcf931': 'Mi10', 'a42f9a720604': 'Mi5X-8',
       '005e0f760804': 'Mi5X', '008c78ea0804': 'Mi5X-2', '0093c4ce0804': 'Mi5X-3',
       '006467d70804': 'Mi5X-4', '00636b520804': 'Mi5X-5',
       '0bc42ed60411': 'Redmi9', '1a56900a0412': 'Redmi9-2',
       '6VPYD21605213934': 'HuaweiCX20SE', '6VPYD21605211433': 'HuaweiCX20SE-2',
       'QDYNW17518002477': 'HuaweiCX7Plus',
       '0161783de5d6aac6': 'GoogleNexus5',
       'c788a2ff': 'Redmi7', 'b2b897690804': 'Mi5X-9',
       'YSE0221A12000799': 'HuaiWeiP50',
       '8XV5T15A20003091': 'HuaWei_Nexus6P',
       '15674680310015V': 'iQOO8',
       '00008030-00124D1811D1402E': 'iPhone11', '00008030-0010793001F9402E': 'iPhone11-2',
       '00008030-001A209C2151402E': 'iPhone11',
       '67e65dba9515a03c714bb03e0c7e44686dd6a03b': 'iphoneX-6',
       'fcca557b3a9280dce1cbbb7bde75ff9deda2350e': 'iPhoneX',
       'd9ee1ab29fdab07b6ba33d2090fc1eb301fafb02': 'iPhoneX-2',
       '88512f46eb162c0bc9535254377b3f162adfd3f2': 'iPhoneX-3',
       '0660f0d6d8c32fe2b813dbc6e3e851b017e91333': 'iPhoneX-4',
       '3594b71a685942b70c534b15282e69cf51a2b531': 'iPhoneX-5',
       '1a11844f850dcb1acc3549dff7922c81b40106c6': 'iPhone8Plus',
       'a1a23b2746b85de721f74d9e277382db385fcba4': 'iPhone8Plus-2',
       'dc76206a99bf12465704fd426804fa218ce0914e': 'iPhone6',
       'a7de964d789196b3738cecf3b571041bdcc940f7': 'iPhone6sPlus',
       'aaf0b2a588c208384eabe8f353b3b3bb18755254': 'iPhone6S',
       '028eccd55a4fae457be30fe6c45b67b6f297371c': 'iPhone6S-2',
       '2459a551e6d17168995c2581f3be297ec8cf46a2': 'iPhone6-1',
       'c732fb511398f8d246949c11115dc0764df80f69': 'iPhone8',
       '23adfbda755c0b50e044c983da0da7e171024245': 'iPhone6Plus', 'b4b0d48d': 'GGTest',
       'AKC7N18716000823': 'test', '00008030-0019688C3604802E': "iPhone11", "00008020-001E2CCE3C52002E": "iPhoneXsMax",
       "fe469148": "Mi9", "d0153163fc761aec8ec9499f906d2a22d8e5da45": "iPhone6", "2NSDU20A29010722": "Honor30Pro",
       "8YL6R19909020121": "荣耀9x",
        "2d774055": "MI 8 Lite（渲染组）",
        "f8442479": "MI 10 Lite（渲染组）",
        "GDBNW19717015887": "荣耀9X（渲染组）",
        "GDBNW19823011211": "荣耀9X-2（渲染组）",
        "GDBVB19B08007485": "荣耀9X-3（渲染组）",
        "YYUBB23720202112": "华为畅享60（渲染组）",
       "45dcf931": "Mi10", "a42f9a720604": "Mi5X-6", "72b9d6ce0704": "Mi5X-7", "b2b897690804": "Mi5X-8",
       "9b512987": "mi10", "b2b5d3ca": "myad", "d9de0cdf": "小米k20"}

DEVICE_LEVEL = {'9bebf0d1': '高端机', '9b512987': '高端机', 'd7a9c34c': '高端机',
                'MDX0220422007069': '高端机', '45dcf931': '高端机',
                'YSE0221A12000799': '高端机',
                '005e0f760804': '低端机', '008c78ea0804': '低端机', '0093c4ce0804': '低端机',
                '006467d70804': '低端机', '00636b520804': '低端机', '326158e20504': '低端机',
                '00ed0af90904': '低端机', '01f90e719905': '低端机',
                '0bc42ed60411': '低端机', '1a56900a0412': '低端机',
                '6VPYD21605213934': '低端机', '6VPYD21605211433': '低端机',
                'QDYNW17518002477': '低端机', '72b9d6ce0704': '低端机',
                '0161783de5d6aac6': '低端机', 'a42f9a720604': '低端机',
                '8XV5T15A20003091': '低端机',
                'c788a2ff': '低端机',
                '15674680310015V': '高端机',
                '00008030-00124D1811D1402E': '高端机', '00008030-0010793001F9402E': '高端机',
                '00008030-001A209C2151402E': '高端机',
                '67e65dba9515a03c714bb03e0c7e44686dd6a03b': '中端机',
                'fcca557b3a9280dce1cbbb7bde75ff9deda2350e': '中端机',
                'd9ee1ab29fdab07b6ba33d2090fc1eb301fafb02': '中端机',
                '88512f46eb162c0bc9535254377b3f162adfd3f2': '中端机',
                '0660f0d6d8c32fe2b813dbc6e3e851b017e91333': '中端机',
                '3594b71a685942b70c534b15282e69cf51a2b531': '中端机',
                '1a11844f850dcb1acc3549dff7922c81b40106c6': '低端机',
                'a1a23b2746b85de721f74d9e277382db385fcba4': '低端机',
                '028eccd55a4fae457be30fe6c45b67b6f297371c': '低端机',
                'dc76206a99bf12465704fd426804fa218ce0914e': '低端机',
                'aaf0b2a588c208384eabe8f353b3b3bb18755254': '低端机',
                'a7de964d789196b3738cecf3b571041bdcc940f7': '低端机',
                '2459a551e6d17168995c2581f3be297ec8cf46a2': '低端机',
                'c732fb511398f8d246949c11115dc0764df80f69': '低端机',
                '23adfbda755c0b50e044c983da0da7e171024245': '低端机', 'b4b0d48d': ' 高端机',
                'AKC7N18716000823': '高端机', "00008030-0019688C3604802E": "高端机", "00008020-001E2CCE3C52002E": "高端机",
                "fe469148": "中端机", "d0153163fc761aec8ec9499f906d2a22d8e5da45": "低端机", "b2b5d3ca": "myad",
                "8YL6R19909020121": "低端机",
                "2d774055": "中端机",
                "f8442479": "中端机",
                "GDBNW19717015887": "低端机",
                "GDBNW19823011211": "低端机",
                "GDBVB19B08007485": "低端机",
                "YYUBB23720202112": "低端机",
                "9b512987": "高端机", "00008101-001A10EA0C51001E": "高端机","d9de0cdf": "中端机"}

# HPX
# https://km.sankuai.com/page/183674476#id-4.4%E6%9F%A5%E8%AF%A2%E6%9F%90%E4%B8%AA%E5%BA%94%E7%94%A8%E7%9A%84%E6%89%93%E5%8C%85%E4%BF%A1%E6%81%AF%E8%AF%A6%E6%83%85
STATUS_NOT_START = 0
STATUS_BUILDING = 1
STATUS_BUILD_SUCCESS = 2
STATUS_BUILD_FAILED = 3
STATUS_BUILD_CANCELED = 4
STATUS_PENDING = 7

# Result
TEST_THRESHOLD = 20  # 20ms

# MSC
CHECK_UPDATE_URL_PARAM = 'checkUpdateUrl'
APP_ID_PARAM = 'appId'
MSC_VERSION_PARAM = 'mscVersion'
PAGE_PATH_PARAM = 'targetPath'
ENABLE_MULTI_PROCESS_PARAM = 'enableMultiProcess'
APP_MOCK_UID_PARAM = 'appMockUid'
USE_MTWEBVIEW_PARAM = 'mtwebview'

MTWEBVIEW_VALUE_DICT = {
    'mtwebview': '2000',
    'mtwebview_system': '0000',
    'chrome': '-1000'
}

IOS_DEVICE_ID_DIC = {
    "高端": "00008101-001A10EA0C51001E",
    "中端": "00008020-001E2CCE3C52002E",
    "低端": "c732fb511398f8d246949c11115dc0764df80f69"
}

ANDROID_DEVICE_ID_DIC = {
    "高端": "35991b17",
    "中端": "5c4e7896",
    "低端": "1d3668050604"
}

IOS_DEVICE_TYPE_DIC = {
    "00008101-001A10EA0C51001E": "高端",
    "c732fb511398f8d246949c11115dc0764df80f69": "低端",
    "00008020-001E2CCE3C52002E": "低端",
    "00008120-001E0CE12EE2201E": "高端",
    "00008030-000178923AE9802E": "中端",
    "5848231d9d3af10321cc04e2e7d4ee83f262c614": "低端",
    "355f1478b86bb6404025d3cb48c8418fc55f2cb5": "低端",
    "d921bc2056a341ed4cb3bfd3688f7ba66e3edba4": "低端",
    "dfa390834c70fb9a808434e7c6ca28047c196523": "低端",
    "17276f670af59dac6e42b5686fe259c5c65b6d6e": "低端",
    "4e06e12cd78b180c235a1009090c058818e5b7b7": "低端",
    "cf960575a69d522dade19ef6280236563da1c1f7": "低端",
    "cc24e957ba6047fa3645094a72dc4d73e2f0c95d": "低端",
    "b11bcae4f7474cdb1d90e2bc2b069d237e6bf188": "低端",
    "cfb86b680b991f7cf8f20ed4273b33e8e9c324a2": "低端",
    "00008110-001969463C33801E": "高端"
}

ANDROID_DEVICE_TYPE_DIC = {
    "35991b17": "高端",
    "5c4e7896": "中端",
    "8YL6R19909020121": "低端",
    "2d774055": "中端",
    "f8442479": "中端",
    "GDBNW19717015887": "低端",
    "GDBNW19823011211": "低端",
    "GDBVB19B08007485": "低端",
    "YYUBB23720202112": "低端",
    "33fcda35":"中端",
    "H4K0221120002650": "中端",
    "94f52ee": "中端",
    "94316db1": "高端",
    "281b5c5f9805": "低端",
    "ABXL6R1712008448": "低端",
    "ABXL6R1611005370": "低端",
    "ABXL6R1611005352": "低端",
    "YYUBB23814204647": "低端",
    "C7Y6R19820004979": "低端",
    "C7Y6R19828000646": "低端",
    "C7Y6R20228006789": "低端",
    "MGFNW19902004605": "低端",
    "C7Y4C19809002138": "低端",
    "985db1c9": "中端",
    "47cc8050": "高端",
    "5DONFAAQEAHUIN9H":"中端",
    "OBKRLB6PHYLZ59YT":"中端",
    "KVGA45PJ49Y5X8JR":"中端",
    "YYUBB23711219986":"低端",
    "YYUBB23913208995":"低端",
    "7NQBB23412000099":"中端",
    "U9XBB23601000070":"中端"
}

HARMONY_DEVICE_TYPE_DIC = {
    "23E0223B10000163": "通用机型",
    "2LQ0223A18025252": "通用机型"
}

CONTIUNE_CLICK_DEVICE_TYPE_DIC = {
    "94f52ee":"低端",
    "94316db1":"高端",
    "985db1c9":"中端"
}