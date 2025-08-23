import os
from util.test_logger import logger
import json
import re
from util.json_helper import loadJsonFromFile

def process_data(logFile):
    if os.path.exists(logFile) is False:
        logger.warn(f"阶段耗时分析日志不存在 {logFile}")
        return []
    sessionList = []
    durationList = []
    allEvents = {}
    result = loadJsonFromFile(logFile, {})
    events = result["traceEvents"] if "traceEvents" in result.keys() else []
    for event in events:
        if "name" in event.keys() and event["name"] == "MSC Perf Log Begin" and "sid" in event.keys():
            sessionList.append(event["sid"])
    sessionId = sessionList[-1] if len(sessionList) > 0 else ""
    stageBeginTime = 0
    stageFPTime = 0
    for event in events:
        if "sid" in event.keys() and event["sid"] == sessionId:
            if event["name"] == "FP":
                stageFPTime = event["ts"]
            elif event["name"] == "MSC Perf Log Begin":
                stageBeginTime = event["ts"]
    for event in events:
        if "sid" in event.keys() and event["sid"] == sessionId:
            if "ph" not in event.keys():
                continue
            if event["ph"] == "X":
                durationList.append({
                    "name" : event["name"] if "name" in event.keys() else "",
                    "dur": event["dur"] if "dur" in event.keys() else "",
                    "stage": "start-FP" if event["ts"] < stageFPTime else "FP-FSP"
                })
            if "name" in event.keys() and "ts" in event.keys():
                allEvents[event["name"] + "_" + event["ph"]] = event
    instantEventMap = {
        "service_ready_i" : "init_js_engine_E",
        "send_app_route_i": "service_ready_i",
        "receive_app_route_i": "send_app_route_i",
        "receive_first_render_i": "receive_app_route_i",
        "first_render_i": "launch_B",
        "send_first_render_i": "receive_first_render_i",
        "first_render_v2_i": "launch_B"
    }
    for key in allEvents:
        if key.endswith("_E"):
            endEvent = allEvents[key]
            beginEventName = endEvent["name"] + "_" + "B"
            beginEvent = allEvents[beginEventName] if beginEventName in allEvents.keys() else None
            if beginEvent:
                durationList.append({
                    "name": endEvent["name"],
                    "dur": endEvent["ts"] - beginEvent["ts"],
                    "stage": "start-FP" if beginEvent["ts"] < stageFPTime else "FP-FSP"
                })
    for key,value in instantEventMap.items():
        if key in allEvents.keys() and value in allEvents.keys():
            keyEvent = allEvents[key]
            valueEvent = allEvents[value]
            durationList.append({
                "name": keyEvent["name"],
                "dur": keyEvent["ts"] - valueEvent["ts"],
                "stage": "start-FP" if keyEvent["ts"] < stageFPTime else "FP-FSP"
            })
    return durationList