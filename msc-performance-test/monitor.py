import argparse
import os
import gl
from util.perf_api import PerfAPI
from util.test_logger import logger

def report_duration(report_key, duration):
    try:
        duration = duration / 1000 / 60  # 转换为 min 单位
        PerfAPI().addLog("msc_perf_test_task_time", duration, {
            "type": report_key
        })
    except Exception as e:
        gl.add_exception("monitor_fail", f"执行时长上报失败 {e}")

def report_package_rate(tags):
    try:
        if tags['status'] == 'success':
            PerfAPI().addLog("msc_perf_test_package_success_count", 1, tags)
        else:
            PerfAPI().addLog("msc_perf_test_package_fail_count", 1, tags)
        PerfAPI().report()
        logger.info(f'性能测试打包结果上报 {tags["status"]} 携带 tags: {tags}')
    except Exception as e:
        gl.add_exception("monitor_fail", f"性能测试打包上报失败 {e}")

def report_data_rate(tags,platform):
    try:
        if tags['status'] == 'success':
            PerfAPI().addLog("msc_perf_test_data_success_count", 1)
        else:
            PerfAPI().addLog("msc_perf_test_data_fail_count", 1)
        if platform != "harmony":
            PerfAPI().report()
        logger.info(f'性能测试数据获取率上报 {tags["status"]} 携带 tags: {tags}')
    except Exception as e:
        gl.add_exception("monitor_fail", f"数据获取率上报失败 {e}")

def report_rate(tags):
    try:
        if tags['status'] == 'success':
            PerfAPI().addLog("msc_perf_test_task_success_count", 1, tags)
        else:
            PerfAPI().addLog("msc_perf_test_task_fail_count", 1, tags)
    except Exception as e:
        gl.add_exception("monitor_fail", f"成功率上报失败 {e}")

def report_error_type(tags):
    try:
        PerfAPI().addLog("msc_perf_test_data_result_type", 1, {
            "type": tags["type"]
        })
    except Exception as e:
        gl.add_exception("monitor_fail", f"失败类型上报失败 {e}")

def report_repo_perf_data(tags, value):
    try:
        if value <= 0:
            return
        PerfAPI().addLog("msc_perf_test_repo_page_load", value, tags)
    except Exception as e:
        gl.add_exception("monitor_fail", f"PR 性能数据上报失败 {e}")

def report_perf_data(tags, value):
    try:
        if value <= 0:
            return
        PerfAPI().addLog("msc_week_perf_data", value, tags)
    except Exception as e:
        gl.add_exception("monitor_fail", f"每周性能数据上报失败 {e}")

def report_cv(cv, type, count):
    try:
        PerfAPI().addLog("msc_perf_test_data_cv", cv, {
            "type": type
        })
        if count >= 10:
            PerfAPI().addLog("msc_perf_test_data_more_than_ten_cv", cv, {
                "type": type
            })
        else:
            PerfAPI().addLog("msc_perf_test_data_less_than_ten_cv", cv, {
                "type": type
            })
    except Exception as e:
        gl.add_exception("monitor_fail", f"变异系数上报失败 {e}")

def main():
    parser = argparse.ArgumentParser(description='report success rate')
    parser.add_argument('--status', help='execute status', required=True)
    parser.add_argument('--device-id', help='device id', required=False)
    args = parser.parse_args()
    tags = {}
    tags["status"] = args.status
    tags["device"] = args.device_id

    report_rate(tags)

if __name__ == '__main__':
    main()
