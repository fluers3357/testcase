import argparse
import json
import re
from build_package.build_meituan_and_test import *
from build_package.build_meituan_and_test import transferStrToJson

# 对比 PR 合并前后性能差异
def pr_update_test(args):
    # 示例数据
    # {
    #     "pr_global_id": 7090597,
    #     "pr_id": 10,
    #     "version": 1,
    #     "title": "test ",
    #     "description": "* test; * test; * test; * test; * test; * test",
    #     "source_ref": {
    #         "project": "~DONGXIAOYU02",
    #         "repo": "ComboTest2",
    #         "ssh_url": "ssh://git@git.sankuai.com/~dongxiaoyu02/combotest2.git",
    #         "branch": "test",
    #         "commit": "1c882bf843491dd73df6ee379c0d44a501dbfe29"
    #     },
    #     "target_ref": {
    #         "project": "~DONGXIAOYU02",
    #         "repo": "ComboTest2",
    #         "ssh_url": "ssh://git@git.sankuai.com/~dongxiaoyu02/combotest2.git",
    #         "branch": "release/9.13.800",
    #         "commit": "384fc837d7a181eb2db607e9e1fd949a81786cb8"
    #     },
    #     "tmp_merge_ref": {
    #         "project": "~DONGXIAOYU02",
    #         "repo": "ComboTest2",
    #         "ssh_url": "ssh://git@git.sankuai.com/~dongxiaoyu02/combotest2.git",
    #         "branch": "refs/pull-requests/10/merge",
    #         "commit": "38ee6174913721c25647a10ac6d3733163967678"
    #     },
    #     "first_created": true,
    #     "author": {
    #         "name": "dongxiaoyu02"
    #     },
    #     "operator": "dongxiaoyu02",
    #     "reviewers": [],
    #     "hook_id": 7,
    #     "callback_id": "204ac0ffa8b347289283da3be0d69e6d",
    #     "message_id": "71ea449c-0599-4fb5-9992-3ec8567c9b28"
    # }

    args.responseData = transferStrToJson(args.responseData)
    args.userName = args.responseData["author"]["name"]
    args.fromBranch = args.responseData["source_ref"]["branch"]
    args.fromBranchCommit = args.responseData["source_ref"]["commit"]
    args.toBranch = args.responseData["target_ref"]["branch"]
    args.toBranchCommit = args.responseData["target_ref"]["commit"]
    args.operationType = "打包"
    args.description = args.fromBranch + "-PR性能测试"
    args.executeCount = 2
    args.messageReceiver = "dongxiaoyu02"
    args.deviceType = "低端"  # 待优化，寻找闲置设备测试
    args.caseName = "test_preload_shop_hot_start"  # 待优化，支持执行多个 case
    args.repo = args.responseData["target_ref"]["repo"]
    args.baseMSCURL = ""
    args.testMSCURL = ""
    args.basePackage = ""
    args.testPackage = ""
    args.baseMSCURLConfig = ""
    args.testMSCURLConfig = ""
    args.basePackageConfig = ""
    args.testPackageConfig = ""
    if args.repo.find("ios") > 0:
        args.appPlatform = "ios"
        # 仅测试合并到 master 和 release/* 分支的 pr
        if args.toBranch != "master" and args.toBranch.find("release/") == -1:
            logger.info("执行结果:目标分支不是 master 和 release 不进行性能测试")
            return args
        # args.basePackageConfig = {
        #     "integrationList": [{
        #         "action": "update",
        #         "name": "MSC",
        #         "type": "branch",
        #         "branch": args.toBranch
        #     }]
        # }

        args.testPackageConfig = {
            "integrationList": [{
                "action": "update",
                "name": "MSC",
                "type": "branch",
                "branch": args.fromBranch
            }]
        }
    else:
        args.appPlatform = "android"
        # 仅测试合并到 develop 和 stage 分支的 pr
        if args.toBranch != "develop" and args.toBranch != "stage":
            logger.info("执行结果:目标分支不是 develop 和 stage 不进行性能测试")
            return args
        # args.basePackageConfig = {
        #     "integrationList": [{
        #         "action": "update",
        #         "name": "com.meituan.android.msc:msc-plugin-devtools",
        #         "type": "branch",
        #         "branch": args.toBranch
        #     }, {
        #         "action": "update",
        #         "name": "com.meituan.android.msc:msc-mt",
        #         "type": "branch",
        #         "branch": args.toBranch
        #     }]
        # }

        args.testPackageConfig = {
            "integrationList": [{
                "action": "update",
                "name": "com.meituan.android.msc:msc-plugin-devtools",
                "type": "branch",
                "branch": args.fromBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:msc-mt",
                "type": "branch",
                "branch": args.fromBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:interface",
                "type": "branch",
                "branch": args.fromBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:library",
                "type": "branch",
                "branch": args.fromBranch
            }]
        }

    # print("处理完的 args", args)
    # args = buildPackageAndTest(args)
    # print("执行结果:已触发打包")
    # deviceIdDic = {}
    # caseList = ["test_cold_start", "test_pre_hot_start"]
    # if args.appPlatform == IOS_PLATFORM:
    #     deviceIdDic = IOS_DEVICE_ID_DIC
    #     caseList = ["test_preload_shop_hot_start", "test_preload_shop_cold_start"]
    # else:
    #     deviceIdDic = ANDROID_DEVICE_ID_DIC
    # for deviceID in deviceIdDic.values():
    #     for case in caseList:
    #         extraInfo = {
    #             "user": args.userName,
    #             "fromBranch": args.fromBranch,
    #             "toBranch": args.toBranch
    #         }
    #         perfTestData = PerfTestData("msc_performance_test/监测工具回归测试", "MSC 性能测试功能回归", "", args.testMSCURL,
    #                                     "", args.testPackage, args.messageReceiver, args.executeCount,
    #                                     case, deviceID, "feature/ONES-60219919/PR性能测试优化", json.dumps(extraInfo))
    #         print("触发功能回归 case", case, "deviceId", deviceID)
    #         triggerPerfTest(perfTestData)

# 测试合并后的性能
def pr_merge_test(args):
    # 示例数据
    # {
    #     "merge_request_id": 7321155,
    #     "user_name": "yinweijie",
    #     "operator": "huzhaoxu",
    #     "title": "fix: 修复礼品卡页面的红屏问题，问题原因是调了redBox的展示等级从error降到了warning ",
    #     "description": "",
    #     "private_token": "",
    #     "source": {
    #         "name": "msc-ios",
    #         "slug": "msc-ios",
    #         "ssh_url": "ssh://git@git.sankuai.com/msc/msc-ios.git",
    #         "http_url": "不再提供 http 协议的 git clone url，请使用 ssh 协议的 git clone url",
    #         "namespace": "MSC"
    #     },
    #     "target": {
    #         "name": "msc-ios",
    #         "slug": "msc-ios",
    #         "ssh_url": "ssh://git@git.sankuai.com/msc/msc-ios.git",
    #         "http_url": "不再提供 http 协议的 git clone url，请使用 ssh 协议的 git clone url",
    #         "namespace": "MSC"
    #     },
    #     "user_mail": "yinweijie@meituan.com",
    #     "assignee_name": "dongxiaoyu02",
    #     "assignee_mail": "dongxiaoyu02@meituan.com",
    #     "job_name": "Merged-MSC-msc-ios-release/12.2.400-7",
    #     "reponame": "msc-ios",
    #     "from": "refs/heads/feature/msclist-comment-bugfix",
    #     "to": "refs/heads/release/12.2.400",
    #     "merge_request_scope_id": 647,
    #     "merge_request_uuid": 7321155,
    #     "branchname": "release/12.2.400",
    #     "message_id": "28426a66-b780-4526-9ab2-cc9d49dd676d",
    #     "merged_commit": "2d19cb96b784979986ac998858947a66392ecb5e"
    # }

    args.responseData = transferStrToJson(args.responseData)
    args.userName = args.responseData["user_name"]
    args.fromBranch = args.responseData["from"].replace("refs/heads/", "")
    args.toBranch = args.responseData["to"].replace("refs/heads/", "")
    args.operationType = "打包"
    args.description = f"{args.toBranch} merge {args.fromBranch}-{args.userName}"
    args.executeCount = 15
    args.messageReceiver = "dongxiaoyu02"
    args.repo = args.responseData["reponame"]
    args.baseMSCURL = ""
    args.testMSCURL = ""
    args.basePackage = ""
    args.testPackage = ""
    args.baseMSCURLConfig = ""
    args.testMSCURLConfig = ""
    args.basePackageConfig = ""
    args.testPackageConfig = ""
    args.nanoJobId = ""
    args.extra_info = {
        "user": args.userName,
        "fromBranch": args.fromBranch,
        "toBranch": args.toBranch
    }

    args.prTestConfig = transferStrToJson(args.prTestConfig)

    if args.repo.find("ios") > 0:
        args.appPlatform = IOS_PLATFORM
        args.testPackageConfig = {
            "integrationList": [{
                "action": "update",
                "name": "MSC",
                "type": "branch",
                "branch": args.toBranch
            }]
        }
    else:
        args.appPlatform = ANDROID_PLATFORM
        args.testPackageConfig = {
            "integrationList": [{
                "action": "update",
                "name": "com.meituan.android.msc:msc-plugin-devtools",
                "type": "branch",
                "branch": args.toBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:msc-mt",
                "type": "branch",
                "branch": args.toBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:interface",
                "type": "branch",
                "branch": args.toBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:library",
                "type": "branch",
                "branch": args.toBranch
            }, {
                "action": "update",
                "name": "com.meituan.android.msc:common-interface",
                "type": "branch",
                "branch": args.toBranch
            }]
        }
    testConfig = None
    # 判断是否是 PR 性能测试的目标分支
    branchValid = False
    branchDic = args.prTestConfig[args.appPlatform]
    for key, value in branchDic.items():
        matchResult = re.compile(key).match(args.toBranch)
        if matchResult and len(matchResult.group(0)) == len(args.toBranch):
            branchValid = True
            testConfig = value
            break
    if branchValid is False:
        logger.info(f"执行结果:目标分支 {args.toBranch} 不在配置内，不进行性能测试")
        return

    logger.info(f"处理完的 args {args}")
    args = buildPackageAndTest(args)
    logger.info("执行结果:已触发打包")

    identifyId = args.responseData["merge_request_id"]
    os.chdir("../../../../MSC_PR_TEST") # 切换到 MSC 目录
    for config in testConfig:
        logger.info(f"存储测试配置 {config}")
        content = {
            "appPlatform": args.appPlatform,
            "jobName": "msc_performance_test/MSC仓库PR性能测试任务",
            "description": args.description,
            "messageReceiver": args.messageReceiver,
            "testMSCURL": config["msc_url"],
            "testPackage": args.testPackage,
            "executeCount": args.executeCount,
            "fromBranch": args.fromBranch,
            "toBranch": args.toBranch,
            "user": args.userName,
            "caseName": config["case_name"]
        }
        dumpJsonToFile(content, os.path.join(os.getcwd(), str(identifyId) + config["case_name"] + ".json"))

def pr_merge_perf_test():
    os.chdir("../../../../MSC_PR_TEST")  # 切换到 MSC 目录
    count = 1
    for file_name in os.listdir(os.getcwd()):
        if count > 24:
            logger.info(f"最多执行 24 个任务，避免占用工作时间资源")
            return
        count = count + 1
        if file_name.find(".json") == -1:
            continue
        content = loadJsonFromFile(file_name, {})
        deviceIdDic = ANDROID_DEVICE_ID_DIC
        if content["appPlatform"] == IOS_PLATFORM:
            deviceIdDic = IOS_DEVICE_ID_DIC
        for deviceID in deviceIdDic.values():
            extraInfo = {
                "user": content["user"],
                "fromBranch": content["fromBranch"],
                "toBranch": content["toBranch"]
            }
            perfTestData = PerfTestData("msc_performance_test/MSC仓库PR性能测试任务", content["description"], "",
                                        content["testMSCURL"],
                                        "", content["testPackage"], content["messageReceiver"],
                                        content["executeCount"],
                                        content["caseName"], deviceID, None,
                                        json.dumps(extraInfo))
            logger.info(f"{content['toBranch']} 分支触发 case {content['caseName']}")
            triggerPerfTest(perfTestData)

        os.remove(file_name)

def setInputParameters(args):
    logger.info(f"触发 taskType {args.taskType}")
    if args.taskType == "pr_update_test":
        logger.info("触发 pr_update_test")
        pr_update_test(args)
    elif args.taskType == "pr_merge_test":
        logger.info("触发 pr_merge_test")
        pr_merge_test(args)
    elif args.taskType == "pr_merge_perf_test":
        logger.info("触发 pr_merge_perf_test")
        pr_merge_perf_test()
    else:
        logger.info("未知任务类型")

def init():
    parser = argparse.ArgumentParser(description="PR merge trigger perf test")

    parser.add_argument("--responseData",
                        help="PR请求数据",
                        required=True)

    parser.add_argument("--taskType",
                        help="任务类型",
                        required=True)

    parser.add_argument("--prTestConfig",
                        help="PR性能测试配置",
                        required=True)

    parser.add_argument('--extra-info',
                        help='PR 性能测试信息',
                        required=False)

    args = parser.parse_args()
    logger.info(f"传入的参数 {args}")
    setInputParameters(args)

if __name__ == "__main__":
    init()