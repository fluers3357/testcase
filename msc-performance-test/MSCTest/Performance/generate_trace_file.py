import os
import json

if __name__ != '__main__':
    from util.test_logger import logger
else:
    import logging
    logger = logging.getLogger(__name__)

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
    sort_events_by_ts(events)
    mapGroupByName = {}
    unpairedEvents = []
    toRemoveEvents = []
    for event in events:
        if event['name'] not in mapGroupByName:
            mapGroupByName[event['name']] = []
        stack = mapGroupByName[event['name']]
        if event['ph'] == 'B':
            stack.append(event)
        elif event['ph'] == 'E':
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

    for event in toRemoveEvents:
        events.remove(event)
        onRemoveEvent(event)

    for stack in mapGroupByName.values():
        for event in stack:
            unpairedEvents.append(event)
    return unpairedEvents


def fix_duration_event(allEvents):
    eventsGroupByTid = {}
    # 按照 tid 分组
    for event in allEvents:
        if event['ph'] in ('B', 'E'):
            tid = event['tid']
            if tid in eventsGroupByTid:
                eventsGroupByTid[tid].append(event)
            else:
                eventsGroupByTid[tid] = [event]

    # 将每个线程中的事件进行配对
    unpairedEvents = []

    for events in eventsGroupByTid.values():
        unpairedEvents.extend(pairEventsInSameThread(events, lambda e: allEvents.remove(e)))

    # 将未配对的时间都改到 Async Event 线程中
    for event in unpairedEvents:
        event['tid'] = 0
        event['tname'] = 'Async Event'


    # 将异步事件中的B和E转换为X事件
    unpairedEvents = pairEventsInSameThread(unpairedEvents, lambda e: allEvents.remove(e))

    # 将不匹配的放到不匹配线程中去
    for event in unpairedEvents:
        event['tid'] = 999999
        event['tname'] = 'Unpaired duration event'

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


def generate_trace_data_from_logs(logs):
    # 将 events 按照ts的时间顺序排序
    sort_events_by_ts(logs)

    events = []
    # event_time = []
    needToHandleUTCTime = None
    for event in logs:
        # 使用 eventId 进行精确配对
        if 'eventId' in event and event['eventId']:
            event['name'] = f"{event['name']}_{event['eventId']}"

        # 时间戳减去一个大数，避免js计算精度问题
        if event['ts'] > UTC_TIME_STAMP:
            event['ts'] -= UTC_TIME_STAMP
            if needToHandleUTCTime is None:
                needToHandleUTCTime = True
            elif not needToHandleUTCTime:
                logger.error('当前trace数据中存在两种不同的时间格式')
        else:
            if needToHandleUTCTime is None:
                needToHandleUTCTime = False
            elif needToHandleUTCTime:
                logger.error('当前trace数据中存在两种不同的时间格式')
            # 删掉ts小于0的值，perfetto不支持
            if event['ts'] < 0:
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

    # 将一些线程池中的打点合并到一个线程中
    handle_fake_events(events)

    # 修复异步事件
    fix_duration_event(events)

    fix_instant_events_with_args(events, EXCLUDE_FIX_INSTANT_EVENTS_WITH_ARGS)

    # 将一些线程池中的打点合并到一个线程中
    merge_threads(events)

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

    traceData = {
        "traceEvents": events
    }
    return traceData


def generate_trace_file(srcLogCatFile, destTraceFile, perLogTag="MSC-I-perf"):
    if os.path.isdir(srcLogCatFile) or os.path.exists(srcLogCatFile) is False:
        logger.error(f"缺失日志 {srcLogCatFile}")
        return False
    """从logcat文件中提取生成perfetto支持的chrome trace文件"""
    # TODO: 多行文本去重
    # 注意：由于确实可能在同一时间点打印多个相同的event，所以不能以行未单位进行去重，如果是因为日志中有大块的重复，可以将连续多行的日志进行去重，而不是单行去重
    logLines = []
    with open(srcLogCatFile) as fh:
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

    if len(logLines) == 0:
        return False

    # json化
    logs = []
    for log in logLines:
        try:
            logs.append(json.loads(log))
        except Exception as e:
            logger.error("解析JSON出错，出错的数据: " + log)
            pass

    traceData = generate_trace_data_from_logs(logs)
    os.makedirs(os.path.dirname(destTraceFile), exist_ok=True)
    with open(destTraceFile, 'w') as ofh:
        json.dump(traceData, ofh, ensure_ascii=False, indent=4)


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