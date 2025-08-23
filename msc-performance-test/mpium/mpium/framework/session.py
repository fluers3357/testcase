#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import logging.handlers
import sys
import time
import traceback
from multiprocessing import Process, Queue
from queue import Empty

import mpium
import mpium.miniprogram.base_driver.minium_log as minum_log
from mpium.framework import minitest, report
from mpium.framework.libs.unittest import TestCase

from .miniconfig import MiniConfig

logger = logging.getLogger("minium.SESSION")
FILENAME_SUMMARY = "summary.json"


class Session(Process):
    """
    管理多机多账号运行
    """

    def __init__(self, conf: dict, queue: Queue, generate_report: bool = False):
        """
        初始化
        :param conf: 配置
        :param queue: 用例队列
        :param generate_report: 是否生成报告
        """
        super(Session, self).__init__()
        self.port = conf.get("port")
        self.nick_name = conf.get("account_info", {}).get("wx_nick_name", None)
        self.open_id = conf.get("account_info", {}).get("open_id", None)
        self.device_id = conf.get("device_desire", {}).get("device_info", {}).get("udid", None)
        if self.device_id is None:
            self.device_id = conf.get("device_desire", {}).get("device_info", {}).get("serial", None)
        self.os_type = conf.get("platform")
        self.platform = conf.get("app")
        # bug 预警: 多线程中传入不能被序列化的类时，在 spawn 模式下会导致线程启动失败
        self.conf = json.dumps(conf)
        self.queue = queue
        self.mini = None
        self.native = None
        self.generate_report = generate_report

    def run(self) -> None:
        minitest.AssertBase.CONFIG = MiniConfig(json.loads(self.conf))
        minitest.AssertBase.setUpConfig()
        while True:
            try:
                tests = self.queue.get(timeout=2)
                result = self.run_case(tests=tests)
                result.dumps(minitest.AssertBase.CONFIG.outputs)
            except Empty:
                logger.info(f"case queue is empty, test complete, release {self.device_id}")
                break
            except Exception as e:
                logger.info("run case error")
                logger.exception(e)
                exc_type, exc_value, exc_traceback = sys.exc_info()
                ep_data = {}
                ep_data["TimeStamp"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                ep_data["Type"] = str(exc_type)
                ep_data["Args"] = str(exc_value)
                ep_data["Trace"] = repr(traceback.format_tb(exc_traceback))
                minum_log.report_exception(ep_data)
                break

        try:
            minitest.full_reset()
        except Exception as e:
            logger.error("reset error")
            logger.exception(e)

        # gen report
        if self.generate_report:
            report.imp_main(minitest.AssertBase.CONFIG.outputs)

    @staticmethod
    def run_case(tests):
        """
        执行用例（支持重试）
        TODO: 当前重试机制的 TestSuite 的声明周期由手动管理, 后续看一下是否有更优的方案
        :return:
        """
        result = mpium.MiniResult()
        config = minitest.AssertBase.CONFIG

        # 是否启用重试机制
        is_retry_enabled = (
            config
            and hasattr(config, "retry_enabled")
            and config.retry_enabled
            and hasattr(config, "retry_count")
            and config.retry_count > 0
        )

        # 原有逻辑，不重试
        if not is_retry_enabled:
            tests.run(result)
            result.print_shot_msg()
            return result

        # 重试逻辑：需要递归处理TestSuite中的每个TestCase
        # 跟踪已执行tearDownClass的类
        executed_teardown_classes = set()

        def run_with_retry(test_item):
            # 如果是TestSuite，递归处理其中的每个测试
            if not isinstance(test_item, TestCase):
                for sub_test in test_item:
                    run_with_retry(sub_test)
                return

            # 如果是单个TestCase，进行重试
            test_class = test_item.__class__
            # 1次原始执行 + N次重试
            max_attempts = config.retry_count + 1

            for attempt in range(max_attempts):
                # 创建临时结果对象来检测这次执行是否成功
                temp_result = mpium.MiniResult()

                # 确保类级别的设置已经执行
                # 检查是否需要执行setUpClass（无论是第一次还是重试）
                if hasattr(test_class, "_miniClassSetUp") and (
                    not hasattr(test_class, "native") or test_class.native is None
                ):
                    logger.debug(f"Attempt {attempt}: executing setUpClass for {test_class.__name__}")
                    try:
                        # 执行框架级别的类设置
                        test_class._miniClassSetUp()

                        # 执行用户定义的类设置
                        if hasattr(test_class, "setUpClass"):
                            test_class.setUpClass()

                    except Exception as e:
                        logger.error(f"setUpClass failed during attempt {attempt}: {e}")
                        # 如果setUpClass失败，直接记录错误并跳出
                        result.testsRun += 1
                        result.errors.append((test_item, (type(e), e, e.__traceback__)))
                        return

                test_item.run(temp_result)

                # 检查是否成功（没有失败和错误）
                if len(temp_result.failures) == 0 and len(temp_result.errors) == 0:
                    # 成功了，记录到最终结果
                    # 直接更新testsRun计数，避免触发文件生成
                    result.testsRun += 1
                    result.addSuccess(test_item)
                    if attempt > 0:
                        # 记录重试成功
                        result.addRetriedSuccess(test_item, attempt)
                    break
                elif attempt == max_attempts - 1:
                    # 最后一次尝试仍然失败，记录失败/错误
                    # 直接更新testsRun计数，避免触发文件生成
                    result.testsRun += 1
                    result.failures.extend(temp_result.failures)
                    result.errors.extend(temp_result.errors)
                else:
                    # 还有重试机会，等待1秒后重试
                    logger.info(f"Test {test_item} failed, retrying... (attempt {attempt + 1}/{max_attempts})")
                    time.sleep(1)

        # 处理测试套件
        # 递归展开TestSuite，收集所有TestCase
        def collect_test_cases(test_suite):
            test_cases = []
            for test in test_suite:
                if isinstance(test, TestCase):
                    test_cases.append(test)
                else:
                    # 如果是嵌套的TestSuite，递归展开
                    test_cases.extend(collect_test_cases(test))
            return test_cases

        # 收集所有TestCase
        all_test_cases = collect_test_cases(tests)
        logger.debug(f"Found {len(all_test_cases)} test cases")

        # 统计每个测试类的测试方法数量
        class_test_count = {}
        for test_case in all_test_cases:
            test_class = test_case.__class__

            if test_class not in class_test_count:
                class_test_count[test_class] = 0
            class_test_count[test_class] += 1

        # 执行测试
        logger.debug(f"Class test count: {[(cls.__name__, count) for cls, count in class_test_count.items()]}")
        for test_case in all_test_cases:
            run_with_retry(test_case)

            # 检查是否是该类的最后一个测试
            test_class = test_case.__class__
            if test_class not in class_test_count:
                continue

            class_test_count[test_class] -= 1
            logger.debug(f"After {test_class.__name__} test, remaining count: {class_test_count[test_class]}")

            # 如果该类仍有剩余测试 或者 已经执行过 tearDownClass, 则不处理
            if class_test_count[test_class] != 0 or test_class in executed_teardown_classes:
                continue

            # 如果该类没有剩余测试，执行 tearDownClass
            executed_teardown_classes.add(test_class)
            if hasattr(test_class, "tearDownClass"):
                try:
                    logger.debug(f"Executing tearDownClass for {test_class.__name__}")
                    test_class.tearDownClass()
                except Exception as e:
                    logger.error(f"tearDownClass failed for {test_class.__name__}: {e}")
            else:
                logger.debug(f"No tearDownClass found for {test_class.__name__}")

        result.print_shot_msg()
        return result
