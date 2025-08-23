import argparse
from constant import *
from build_package.triggerPerfTest import *
from util.test_logger import logger

DEVICE_NAME = ["高端", "中端", "低端"]

def setInputParameters(args):
    args.deviceType = args.deviceType.split(",") if len(args.deviceType) > 0 else DEVICE_NAME
    args.messageReceivers = args.messageReceivers if args.messageReceivers else "dongxiaoyu02"
    return args

def execute(args):
    name = 'msc_performance_test/监测工具回归测试'

    if os.getenv('MSCProd') == "1":
        name = 'msc_performance_test/MSC_Perf_Test'
    if args.iosTestBundle:
        for device in args.deviceType:
            description = args.description if len(args.description) > 0 else f"iOS{device}机定时任务"
            testMSCURL = args.iosTestMSCURL if args.iosTestMSCURL else args.testMSCURL
            perfTestData = PerfTestData(name, description, args.baseMSCURL, testMSCURL,
                                        args.iosBaseBundle, args.iosTestBundle, args.messageReceivers, args.count,
                                        args.caseName, IOS_DEVICE_ID_DIC[device], args.branch)
            triggerPerfTest(perfTestData)
    if args.androidTestBundle:
        for device in args.deviceType:
            description = args.description if len(args.description) > 0 else f"Android{device}机定时任务"
            testMSCURL = args.androidTestMSCURL if args.androidTestMSCURL else args.testMSCURL
            perfTestData = PerfTestData(name, description, args.baseMSCURL, testMSCURL,
                                        args.androidBaseBundle, args.androidTestBundle, args.messageReceivers, args.count,
                                        args.caseName, ANDROID_DEVICE_ID_DIC[device], args.branch)
            triggerPerfTest(perfTestData)

def init():
    parser = argparse.ArgumentParser(description="trigger perf test")

    parser.add_argument("--messageReceivers",
                        required=True)
    parser.add_argument("--description",
                        required=True)
    parser.add_argument("--androidTestBundle",
                        required=True)
    parser.add_argument("--iosTestBundle",
                        required=True)
    parser.add_argument("--testMSCURL",
                        required=False)
    parser.add_argument("--caseName",
                        required=True)
    parser.add_argument("--count",
                        required=True)
    parser.add_argument("--deviceType",
                        required=True)
    parser.add_argument("--branch",
                        required=True)
    parser.add_argument("--androidBaseBundle",
                        required=False)
    parser.add_argument("--baseMSCURL",
                        required=False)
    parser.add_argument("--iosBaseBundle",
                        required=False)
    parser.add_argument("--iosTestMSCURL",
                        required=False)
    parser.add_argument("--androidTestMSCURL",
                        required=False)

    args = parser.parse_args()
    logger.info(f'传入的参数 {args}')
    args = setInputParameters(args)
    execute(args)

if __name__ == "__main__":
    init()