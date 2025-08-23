import argparse
import json
import re
from build_package.build_meituan_and_test import *
from build_package.build_meituan_and_test import transferStrToJson
from case.common_func import *
from util.nano_api import NanoAPI

def triggerNanoTest(osType, deviceIds, executeCount, caseName, description, testPackage, testMSCURL):
    NanoAPI().create_task({
        "os": osType,
        "mis": "dongxiaoyu02",
        "deviceId": deviceIds,
        "runTime": int(executeCount),
        "caseType": get_case_id(caseName),
        "jobType": 1,
        "messageReceivers": ["dongxiaoyu02"],
        "description": description,
        "basePackageUrl": "",
        "baseBundleUrl": "",
        "testPackageUrl": testPackage,
        "testBundleUrl": testMSCURL,
        "containerUrl": "",
        "branch": "",
        "pageType": "",
        "isDisableDebug": 1
    })

def init():
    parser = argparse.ArgumentParser(description="week perf test")

    parser.add_argument('--weekCount',
                        help='周数',
                        required=True)

    parser.add_argument('--pageDesc',
                        help='页面描述',
                        required=True)

    parser.add_argument("--iOSPackageUrl",
                        help="iOS 应用链接",
                        required=True)

    parser.add_argument("--androidPackageUrl",
                        help="Android 应用链接",
                        required=True)

    parser.add_argument('--pageUrl',
                        help='页面链接',
                        required=True)

    parser.add_argument('--iOSCaseList',
                        help='iOS 测试用例',
                        required=True)

    parser.add_argument('--androidCaseList',
                        help='android 测试用例',
                        required=True)

    parser.add_argument('--count',
                        help='执行次数',
                        required=True)

    args = parser.parse_args()
    logger.info(f"传入的参数 {args}")

    for case in args.iOSCaseList.split(","):
        logger.info(f"触发测试 {args.pageDesc}_{CASE_NAME_DICT[case]}")
        triggerNanoTest("iOS", list(IOS_DEVICE_ID_DIC.values()), args.count, case,
                        f"{args.weekCount}_{args.pageDesc}_{CASE_NAME_DICT[case]}", args.iOSPackageUrl, args.pageUrl)
    for case in args.androidCaseList.split(","):
        logger.info(f"触发测试 {args.pageDesc}_{CASE_NAME_DICT[case]}")
        triggerNanoTest("Android", list(ANDROID_DEVICE_ID_DIC.values()), args.count, case, f"{args.weekCount}_{args.pageDesc}_{CASE_NAME_DICT[case]}", args.androidPackageUrl, args.pageUrl)

if __name__ == "__main__":
    init()