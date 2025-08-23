import os
import json
import logging
logger = logging.getLogger(__name__)

JS_SERVICE_THREAD_ID = 100000
WEBVIEW_THREAD_ID = 100001

UTC_TIME_STAMP = 1657090876366
CATEGORY_ASYNC_EVENT = "async"
# 需要将多个同一名字但不同tid的线程merge到一个线程的线程名
MERGE_THREAD_NAME = ('msc-log', 'msi', 'CB-msc')
# 需要置顶显示的线程名
TOP_ORDER_THREAD_NAME = ('main', 'msc_native_modules', 'msc_js', '[Merge]msi')
# 不需要修复带参数的i事件的事件名
EXCLUDE_FIX_INSTANT_EVENTS_WITH_ARGS = ('FFP', 'FP', 'PageStart', 'FFPStart', 'FFPEnd')

# 一些event不是真实存在的，是由人为制造的，只是为了展示在perfetto中，将这些事件都放到单独的线程中
FAKE_EVENT_NAME = ('render_fsp',)

def fix_instant_events_with_args(events, exclude_event_name):
    """Perfftto 不支持展示i事件带参数，需要将其转换为X事件"""
    for event in events:
        if event['ph'] == 'i' and 'args' in event and event['args'] and event['name'] not in exclude_event_name:
            event['ph'] = 'X'
            event['dur'] = 1
            event['tname'] = 'Instant Event with Args'
            event['tid'] = 1


def sort_events_by_ts(events):
    def sortByTs(event):
        return event['ts'] if 'ts' in event else 0
    events.sort(key=sortByTs)


def pairEventsInSameThread(events, onRemoveEvent):
    """对同一个线程中的所有事件进行配对"""
    logger.info(f"开始配对事件，共 {len(events)} 个")
    sort_events_by_ts(events)
    mapGroupByName = {}
    unpairedEvents = []
    toRemoveEvents = []

    # 统计事件类型
    b_count = 0
    e_count = 0

    for event in events:
        if event['name'] not in mapGroupByName:
            mapGroupByName[event['name']] = []
        stack = mapGroupByName[event['name']]
        if event['ph'] == 'B':
            b_count += 1
            stack.append(event)
        elif event['ph'] == 'E':
            e_count += 1
            if not stack:
                # 栈为空，当前元素不匹配
                unpairedEvents.append(event)
            else:
                beginEvent = stack.pop()
                # 将 B 和 E 事件合并为X事件
                beginEvent['ph'] = 'X'
                beginEvent['dur'] = event['ts'] - beginEvent['ts']
                if 'args' in beginEvent or 'args' in event:
                    beginEvent['args'] = {**('args' in beginEvent and beginEvent['args'] or {}), **('args' in event and event['args'] or {})}
                toRemoveEvents.append(event)

    logger.info(f"事件配对统计: B事件 {b_count} 个, E事件 {e_count} 个, 成功配对 {len(toRemoveEvents)} 对")

    for event in toRemoveEvents:
        events.remove(event)
        onRemoveEvent(event)

    # 处理未配对的B事件
    unpaired_b_count = 0
    for stack in mapGroupByName.values():
        unpaired_b_count += len(stack)
        for event in stack:
            unpairedEvents.append(event)

    logger.info(f"未配对事件: B事件 {unpaired_b_count} 个, E事件 {len(unpairedEvents) - unpaired_b_count} 个")
    return unpairedEvents


def fix_duration_event(allEvents):
    logger.info("开始修复持续时间事件")
    eventsGroupByTid = {}
    # 按照 tid 分组
    for event in allEvents:
        if event['ph'] in ('B', 'E'):
            tid = event['tid']
            if tid in eventsGroupByTid:
                eventsGroupByTid[tid].append(event)
            else:
                eventsGroupByTid[tid] = [event]

    logger.info(f"按线程分组完成，共 {len(eventsGroupByTid)} 个线程")

    # 将每个线程中的事件进行配对
    unpairedEvents = []

    for tid, events in eventsGroupByTid.items():
        logger.info(f"处理线程 {tid} 的事件，共 {len(events)} 个")
        unpaired = pairEventsInSameThread(events, lambda e: allEvents.remove(e))
        unpairedEvents.extend(unpaired)
        logger.info(f"线程 {tid} 处理完成，有 {len(unpaired)} 个未配对事件")

    # 将未配对的时间都改到 Async Event 线程中
    logger.info(f"处理未配对事件，共 {len(unpairedEvents)} 个")
    for event in unpairedEvents:
        event['tid'] = 0
        event['tname'] = 'Async Event'

    # 将异步事件中的B和E转换为X事件
    unpaired_async = pairEventsInSameThread(unpairedEvents, lambda e: allEvents.remove(e))
    logger.info(f"异步事件配对后，仍有 {len(unpaired_async)} 个未配对")

    # 将不匹配的放到不匹配线程中去
    for event in unpaired_async:
        event['tid'] = 999999
        event['tname'] = 'Unpaired duration event'

    logger.info("持续时间事件修复完成")


def handle_fake_events(events):
    for event in events:
        if 'name' in event and event['name'] in FAKE_EVENT_NAME:
            event['tid'] = 3
            event['tname'] = 'Fake Event'

def merge_threads(events):
    """将一些线程池中的打点合并到一个线程中"""
    current_tid_counter = 100001
    merge_thread_tid = {}
    for event in events:
        if 'tname' in event.keys() and event['tname'] in MERGE_THREAD_NAME:
            # 合并
            tname = event['tname']
            if tname not in merge_thread_tid:
                merge_thread_tid[tname] = current_tid_counter
                current_tid_counter += 1
            event['tid'] = merge_thread_tid[tname]
            event['tname'] = '[Merge]' + tname


def handleJSServiceEvents(events):
    for event in events:
        args = event['args'] if 'args' in event else {}
        domain = args['domain'] if 'domain' in args else ''
        newThreadId = None
        if domain == 'service':
            newThreadId = JS_SERVICE_THREAD_ID
        elif domain == 'webview':
            newThreadId = WEBVIEW_THREAD_ID
        else:
            pass
        if newThreadId is not None:
            event['tid'] = newThreadId
            event['tname'] = domain


def generate_trace_data_from_logs(logs):
    logger.info("开始生成 trace 数据")
    # 将 events 按照ts的时间顺序排序
    sort_events_by_ts(logs)
    logger.info(f"按时间戳排序完成，共 {len(logs)} 条数据")

    events = []
    # event_time = []
    needToHandleUTCTime = None
    utc_count = 0
    non_utc_count = 0

    for event in logs:
        # 使用 eventId 进行精确配对
        if 'ph' in event and (event['ph'] == 'B' or event['ph'] == 'E') and 'eventId' in event and event['eventId']:
            event['name'] = f"{event['name']}_{event['eventId']}"

        # 时间戳减去一个大数，避免js计算精度问题
        if 'ts' not in event:
            logger.warning(f"事件缺少时间戳: {event}")
            continue

        if event['ts'] > UTC_TIME_STAMP:
            event['ts'] -= UTC_TIME_STAMP
            utc_count += 1
            if needToHandleUTCTime is None:
                needToHandleUTCTime = True
                logger.info("检测到 UTC 时间格式")
            elif not needToHandleUTCTime:
                logger.error('当前trace数据中存在两种不同的时间格式')
        else:
            non_utc_count += 1
            if needToHandleUTCTime is None:
                needToHandleUTCTime = False
                logger.info("检测到非 UTC 时间格式")
            elif needToHandleUTCTime:
                logger.error('当前trace数据中存在两种不同的时间格式')
            # 删掉ts小于0的值，perfetto不支持
            if event['ts'] < 0:
                logger.warning(f"忽略负时间戳事件: {event}")
                continue

        # 分类中有 async 的话，在name中加上标志 
        if 'cat' in event and CATEGORY_ASYNC_EVENT in event['cat']:
            event['name'] = '[A]' + event['name']

        if 'ts' in event:
            # 将ms单位改为μs
            event['ts'] *= 1000
        if "dur" in event:
            # 将ms单位改为μs
            event['dur'] *= 1000
        if 'ph' in event and event['ph'] == 'i' and 's' not in event:
            # 修复 InstantEvent
            event['s'] = 'p'
        events.append(event)

    logger.info(f"时间戳处理完成: UTC格式 {utc_count} 条, 非UTC格式 {non_utc_count} 条")
    logger.info(f"处理后事件总数: {len(events)}")

    # 将一些线程池中的打点合并到一个线程中
    handle_fake_events(events)
    logger.info("处理虚拟事件完成")

    # 将前端打点报到单独的线程中
    handleJSServiceEvents(events)
    logger.info("处理JS服务事件完成")

    # 修复异步事件
    fix_duration_event(events)
    logger.info("修复持续时间事件完成")

    fix_instant_events_with_args(events, EXCLUDE_FIX_INSTANT_EVENTS_WITH_ARGS)
    logger.info("修复带参数的即时事件完成")

    # 将一些线程池中的打点合并到一个线程中
    merge_threads(events)
    logger.info("合并线程完成")

    # 在页面左侧加上线程名
    thread_name_dict = {}
    for event in events:
        name_args = {
            "name": event['tname'] if 'tname' in event else None,
        }
        pid = event['pid'] if 'pid' in event else None
        thread_name_dict[f"{pid}_{event['tid']}"] = {
            "name": "thread_name",
            "ph": "M",
            "pid":  pid,
            "tid": event['tid'],
            "args": name_args
        }
    thread_info_list = thread_name_dict.values()
    events.extend(thread_info_list)
    logger.info(f"添加线程名称完成，共 {len(thread_info_list)} 个线程")

    # 将 main, msc_native_modules, msc_js, [Merge]msi 放到前面
    # FIXME 当前还有问题，Perffto 不生效
    thread_order_list = []
    order_count = -1
    for thread_info in reversed(thread_info_list):
        if thread_info['args']['name'] in TOP_ORDER_THREAD_NAME:
            sort_index = {
                'sort_index': order_count
            }
            order_count -= 1
            thread_order_list.append({
                "name": "thread_sort_index",
                "ph": "M",
                "pid":  pid,
                "tid": thread_info['tid'],
                "args": sort_index
            })
    events.extend(thread_order_list)
    logger.info(f"设置线程排序完成，共 {len(thread_order_list)} 个置顶线程")

    traceData = {
        "traceEvents": events
    }
    logger.info(f"生成 trace 数据完成，共 {len(events)} 个事件")
    return traceData


def generate_trace_file(srcLogCatFile, destTraceFile, perLogTag=None):
    logger.info(f"开始处理 trace 文件: 源文件 {srcLogCatFile}, 目标文件 {destTraceFile}")

    if os.path.isdir(srcLogCatFile) or os.path.exists(srcLogCatFile) is False:
        logger.error(f"缺失日志 {srcLogCatFile}")
        return False
    """从logcat文件中提取生成perfetto支持的chrome trace文件"""
    # TODO: 多行文本去重
    # 注意：由于确实可能在同一时间点打印多个相同的event，所以不能以行未单位进行去重，如果是因为日志中有大块的重复，可以将连续多行的日志进行去重，而不是单行去重
    logLines = []
    try:
        with open(srcLogCatFile) as fh:
            logger.info(f"成功打开源文件: {srcLogCatFile}")
            for line in fh:
                if perLogTag is None:
                    logLines.append(line)
                else:
                    subStrings = line.split(perLogTag)
                    if len(subStrings) == 2:
                        contentStr = subStrings[1]
                        # ios的tag带有中括号，需要去掉
                        if contentStr.startswith(']{') or contentStr.startswith(':'):
                            contentStr = contentStr[1:]
                            contentStr = contentStr.replace('\\134', '')  # 去掉 iOS 特殊字符
                            logLines.append(contentStr)
        logger.info(f"读取完成，共读取 {len(logLines)} 行数据")
    except Exception as e:
        logger.error(f"读取源文件失败: {e}", exc_info=True)
        return False

    if len(logLines) == 0:
        logger.error("没有读取到有效的日志行")
        return False

    # json化
    logs = []
    error_count = 0
    for i, log in enumerate(logLines):
        try:
            logs.append(json.loads(log))
        except Exception as e:
            error_count += 1
            if error_count <= 5:  # 只显示前5个错误，避免日志过多
                logger.error(f"解析JSON出错 (行 {i+1}): {e}, 出错的数据: {log[:100]}...")
            pass

    logger.info(f"JSON解析完成，共解析 {len(logs)} 条有效数据，{error_count} 条无效数据")

    try:
        traceData = generate_trace_data_from_logs(logs)
        logger.info(f"生成 trace 数据成功，包含 {len(traceData['traceEvents'])} 个事件")

        os.makedirs(os.path.dirname(destTraceFile), exist_ok=True)
        logger.info(f"创建目标目录: {os.path.dirname(destTraceFile)}")

        with open(destTraceFile, 'w') as ofh:
            json.dump(traceData, ofh, ensure_ascii=False, indent=4)
            logger.info(f"成功写入目标文件: {destTraceFile}")
        return True
    except Exception as e:
        logger.error(f"生成或写入 trace 数据失败: {e}", exc_info=True)
        return False


def find_event(events, event_name, need_reversed=True):
    if need_reversed:
        events = reversed(events)
    for event in events:
        if 'name' in event and event['name'] == event_name:
            return event
    return None


def cut_events(events, start_time_stamp, end_time_stamp):
    if start_time_stamp is None:
        start_time_stamp = 0
    if end_time_stamp is None:
        end_time_stamp = 1e16
    result = []
    for event in events:
        if 'ts' in event and event['ts'] >= start_time_stamp and event['ts'] <= end_time_stamp:
            result.append(event)
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Convert MSC Perf log to Chrome Trace Format file')
    parser.add_argument('-f', '--file', help='log file', required=True)
    parser.add_argument('-o', '--output', help='output trace file', required=True)
    args = parser.parse_args()
    traceFile=None
    if os.path.isdir(args.output):
        traceFile = os.path.join(args.output, os.path.basename(args.file))
    else:
        traceFile = args.output

    generate_trace_file(args.file, traceFile, None)