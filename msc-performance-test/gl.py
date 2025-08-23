ERROR_TYPE = {}
BASE_DATA_RATE = 0
TEST_DATA_RATE = 0
BASE_CASE_ERROR = {}
TEST_CASE_ERROR = {}
CASE_ERROR_INFO = {"crash": "crash",
                   "MiniAppError": "mpium执行用例过程中报错",
                   "read_EOF": "存在丢日志",
                   "value_invalid": "存在FSP小于FP或FP/FSP小于0",
                   "timeout": "超时未拿到数据",
                   "read line fail": "日志存在某些行读取失败问题",
                   "log file not found": "日志文件没有找到"
                   }


def should_report_exception():
    not_report_exception_key = [
        "parameter_error",
        "CV_higher"
    ]
    should_report = False
    report_key = "unknown"
    detail = ""
    for exception_key in ERROR_TYPE:
        report_key = exception_key
        detail = ERROR_TYPE[report_key]
        if exception_key not in not_report_exception_key:
            should_report = True
        if should_report:
            break
    return should_report, report_key, detail


def should_interrupt_exception(exception_key):
    not_interrupt_exception_key = [
        "CV_higher",
        "monitor_fail",
        "pre_test_env_fail",
        "pre_test_fail",
        "mpium_fail",
        "fatal_fail",
        "deal_data_fail"
    ]
    should_interrupt = True
    if exception_key in not_interrupt_exception_key:
        should_interrupt = False

    return should_interrupt


def should_throw_exception():
    for item in ERROR_TYPE.keys():
        if should_interrupt_exception(item):
            raise Exception(ERROR_TYPE[item])


def get_exception_desc(exception_key):
    exception_dic = {
        "pytest_fail": "pytest执行异常",
        "parameter_error": "参数错误",
        "device_offline": "设备不在线",
        "data_rate_lower": "数据获取成功率低于 90%",
        "unknown_error": "未知错误",
        "CV_higher": "变异系数超过 15%",
        "wda_fail": "设备连接失败",
        "package_download_failed": "包下载失败",
        "monitor_fail": "上报模块失败",
        "tidevice_fail": "tidevice命令执行异常",
        "pre_test_env_fail": "准备预启动环境报错",
        "pre_test_fail": "预启动测试执行失败",
        "mpium_fail": "mpium执行case失败",
        "fatal_fail": "执行case出现fatal异常",
        "deal_parm_fail": "执行case前参数处理出现异常",
        "case_test_fail": "执行case阶段出现异常",
        "deal_data_fail": "数据处理阶段出现异常",
        "page_fail": "执行case中未打开页面"
    }
    if exception_key not in exception_dic.keys():
        return "未知错误"
    return exception_dic[exception_key]


def add_exception(exception_key, exception_detail):
    ERROR_TYPE[exception_key] = exception_detail
    if should_interrupt_exception(exception_key):
        raise SystemError(exception_detail)
    else:
        print("出现异常", exception_key, exception_detail)
