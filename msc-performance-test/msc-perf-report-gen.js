const fs = require('fs');

const readline = require('readline');

const path = require('path');

console.debug = () => {

}

const LOAD_TASKS = [
    {
        id: "preload",
        name: "预热"
    },
    {
        id: "launch",
        name: "启动"
    },
    {
        id: "container_create",
        name: "容器创建"
    },
    {
        id: "container_will_appear",
        name: "容器即将可见"
    },
    {
        id: "create_view",
        name: "容器可见"
    },
    {
        id: "init_runtime",
        name: "运行时初始化"
    },
    {
        id: "init_js_engine",
        name: "JS引擎初始化"
    },
    {
        id: "create_renderer",
        name: "创建渲染器"
    },
    {
        id: "fetch_meta_info",
        name: "获取元信息"
    },
    {
        id: "fetch_biz_package",
        name: "获取业务包"
    },
    {
        id: "fetch_base_package",
        name: "获取基础包"
    },
    {
        id: "inject_biz_js",
        name: "注入业务包JS"
    },
    {
        id: "inject_base_js",
        name: "注入基础包JS"
    },
    {
        id: "render",
        name: "Native渲染"
    },
    {
        id: "app_launch",
        name: "应用启动"
    },
    {
        id: "page_launch",
        name: "页面启动"
    },
    {
        id: "page_rn_load",
        name: "加载RN业务代码"
    },
    {
        id: "page_viewconfig",
        name: "获取ViewConfig"
    },
    {
        id: "page_subtree",
        name: "挂载组件"
    }
];

const LOAD_EVENTS = [
    {
        id: "service_ready",
        name: "JS引擎创建-->JS加载完成"
    },
    {
        id: "send_app_route",
        name: "service_ready-->发送onAppRoute"
    },
    {
        id: "receive_app_route",
        name: "发送onAppRoute-->接收onAppRoute"
    },
    {
        id: "send_first_render",
        name: "接收onAppRoute-->发送首次渲染指令"
    },
    {
        id: "receive_first_render",
        name: "前端接收到AppRoute-->原生接收首次渲染指令"
    },
    {
        id: "first_render",
        name: "运行时创建-->首次渲染结束"
    }
]

// 从文件中提取日志
async function extractPerfLog(files, group, tag) {
    let result = [];
    for (let i = 0; i < files.length; i++) {
        const current_path = files[i]
        //fileName = LOG_FILE_NAME || path.relative(path.resolve(files[i], '../../../'), files[i]);
        fileName = path.relative(path.resolve(files[i], '../../../'), files[i]);
        fileName = fileName.replace(/\//g, '_');
        if (fs.existsSync(current_path)) {
            try {
                const sessionList = await extractSessionList(files[i], group, tag, "MSC Perf Log Begin")
                let sessionIdToEvents = {}
                for (var index in sessionList) {
                    let sessionId = sessionList[index];
                    const res = await extractPerfLogInner(files[i], group, tag, sessionId);
                    sessionIdToEvents[sessionId] = res;
                }
                if (sessionList.length == 0) {
                    const res = await extractPerfLogInner(files[i], group, tag, "");
                    sessionIdToEvents["None"] = res;
                    result.push({ fileName: fileName, log: sessionIdToEvents, systemInfo: [] });
                } else {
                    const systemInfo = await extractSystemInfo(files[i], group, tag);
                    result.push({ fileName: fileName, log: sessionIdToEvents, systemInfo: systemInfo });
                }
            } catch (err) { console.error(err) };
        } else {
            console.error('file not found: ' + current_path);
        }

    }
    return result;
}

async function extractSystemInfo(file_path, group, tag) {
    return new Promise((resolve, reject) => {
        let result = [];
        try {
            let inputstream = fs.createReadStream(file_path);
            let linestream = readline.createInterface({
                input: inputstream
            });
            linestream.on('line', function (line) {
                if (tag) {
                    let subStrings = line.split(tag);
                    if (subStrings.length == 2) {
                        try {
                            let contentStr = subStrings[1];
                            // ios 的 tag 带有中括号，需要去掉
                            if ((contentStr.startsWith(']{') || contentStr.startsWith(':')) && contentStr.indexOf("systemInfo_") > -1) {
                                contentStr = contentStr.slice(1);
                                result.push(JSON.parse(contentStr));
                            }
                        } catch (err) {
                            console.error(err);
                        }
                    }
                } else {
                    try {
                        result.push(JSON.parse(line.replace(/\'/gi, "\"")));
                    } catch (err) {
                        console.error(err);
                    }
                }
            });
            linestream.on('close', () => {
                resolve(result);
            });
            inputstream.on('end', () => {
                linestream.close();
            });
        } catch (e) {
            reject(e);
        }
    })
}

// 从文件中提取日志
async function extractPerfLogInner(file_path, group, tag, identifier) {
    return new Promise((resolve, reject) => {
        let result = [];
        try {
            let log_end = false
            let inputstream = fs.createReadStream(file_path);
            let linestream = readline.createInterface({
                input: inputstream
            });
            linestream.on('line', function (line) {
                if (line.indexOf("MSC Perf Log End") > -1) {
                    log_end = true
                }
                if (log_end) {
                    linestream.close()
                    return
                }

                if (tag) {
                    let subStrings = line.split(tag);
                    if (subStrings.length == 2) {
                        try {
                            let contentStr = subStrings[1];
                            // ios 的 tag 带有中括号，需要去掉
                            if ((contentStr.startsWith(']{') || contentStr.startsWith(':')) && (identifier.length <= 0 || contentStr.indexOf(identifier) > -1)) {
                                contentStr = contentStr.slice(1);
                                contentStr = contentStr.replace(/\\134/g, '') // 去掉 iOS 特殊字符
                                result.push(JSON.parse(contentStr));
                            }

                        } catch (err) {
                            console.error(err);
                        }
                    }
                } else {
                    try {
                        result.push(JSON.parse(line.replace(/\'/gi, "\"")));
                    } catch (err) {
                        console.error(err);
                    }
                }
            });
            linestream.on('close', () => {
                result = result.sort((a, b) => a.ts - b.ts);
                resolve(result);
            });
            inputstream.on('end', () => {
                linestream.close();
            });
        } catch (e) {
            reject(e);
        }

    })

}

async function extractSessionList(file_path, group, tag, indentifier) {
    return new Promise((resolve, reject) => {
        let sessionList = [];
        try {
            let inputstream = fs.createReadStream(file_path);
            let linestream = readline.createInterface({
                input: inputstream
            });
            linestream.on('line', function (line) {
                let subStrings = line.split(tag);
                if (subStrings.length == 2) {
                    try {
                        let contentStr = subStrings[1];
                        // ios 的 tag 带有中括号，需要去掉
                        if ((contentStr.startsWith(']{') || contentStr.startsWith(':')) && contentStr.indexOf(indentifier) > -1) {
                            contentStr = contentStr.slice(1);
                            contentStr = contentStr.replace(/\\134/g, '') // 去掉 iOS 特殊字符
                            contentJson = JSON.parse(contentStr)
                            sessionList.push(contentJson.sid)
                        }
                    } catch (err) {
                        console.error(err);
                    }
                }
            });
            linestream.on('close', () => {
                resolve(sessionList);
            });
            inputstream.on('end', () => {
                linestream.close();
            });
        } catch (e) {
            reject(e);
        }
    })
}

const is_preload_start = (event) => event['name'] === "preload" && event['ph'] == 'B'
const is_container_create = (event) => event['name'] === "container_create" && event['ph'] == 'B'
const is_launch_start = (event) => event['name'] === "launch" && event['ph'] == 'B'
const is_launch_end = (event) => event['name'] === "launch" && event['ph'] == 'E'
const is_runtime_init = (event) => event['name'] === "init_runtime" && event['ph'] == 'B'
const is_container_show = (event) => event['name'] === "first_render" && event['ph'] == 'i'
const is_ffp_end = (event) => event['name'] === "render_fsp" && event['ph'] == 'X'
const is_render_batch_end = (event) => event['name'] === "render_batch" && event['ph'] == 'X'

const checkFlag = (event, flag) => event['name'] === flag;

// 日志提取，取出从开始加载到FP/FFP的过程，将日志分类，排序。
function classify_events(group, excludeAbnormalLog, events) {
    const result = []
    events.forEach((trace, index) => {
        let sessionIdList = Object.keys(trace.log)
        let sessionId = sessionIdList[0]
        let fp_end = false
        let FP_timestamp = 0
        let FFP_timestamp = 0
        let load_events = []
        let render_events = []
        let fp2ffp_events = []
        var perfLog = trace.log[sessionId];
        let FFPIndex = perfLog.findIndex(event => checkFlag(event, 'FFP'));
        hasFFPEnd = FFPIndex > 0;
        if (!hasFFPEnd) {
            FFP_timestamp = 0;
        } else {
            FFP_timestamp = perfLog[FFPIndex].ts;
        }

        perfLog.forEach(event => {
            if (checkFlag(event, 'FP')) {
                console.debug("====fp end====", event)
                FP_timestamp = event.ts;
                fp_end = true;
            } else if (fp_end && event['ph'] === 'X') {
                if(event.ts > FP_timestamp && event.ts + event.dur < FFP_timestamp){
                    fp2ffp_events.push(event);
                }
            } else if (event.name.startsWith('render_')) {
                console.debug("---render event---", event);
                render_events.push(event);
            } else {
                console.debug("---load event---", event);
                load_events.push(event);
            }
        })
        let systemInfoDic = {}
        trace.systemInfo.forEach(event => {
        if (!systemInfoDic[event.name]) {
            systemInfoDic[event.name] = [];
        }
        //else console.debug("???unknown event???", event)
        })
        let parsedFileName = group + "_traceId_" + index + "_sessionId_" + sessionId;
        if (!excludeAbnormalLog || EXCEPTION_LOGS.indexOf(parsedFileName) < 0) {
            result.push({ fileName: parsedFileName, sessionId: sessionId, data: load_events, renderData: render_events, systemInfoDic: systemInfoDic, fp2ffp: fp2ffp_events });
        }
    })

    return result;
}

function collect_event_time(events_group, key, phase) {
    const data = [];
    events_group.forEach(events => {
        data.push(find_event_time(events.data, key, phase));
    });

    const avg = data.reduce((acc, x) => acc + x, 0) / data.length;

    const sigma = data.reduce((acc, x) => acc + Math.abs(x - avg), 0) / data.length;

    const variance = Math.sqrt(data.reduce((acc, x) => acc + Math.pow(x - avg, 2), 0) / data.length) / avg;
    // [阶段名，阶段类型，变异系数，标准差，平均值， 完整数据]
    return [key, phase, isNaN(variance) ? 0 : (variance * 100).toFixed(2) + "%", isNaN(sigma) ? 0 : sigma.toFixed(2), avg.toFixed(2)].concat(data);
}

const find_event_time = (events, key, phase) => {
    let result = 0;
    events.forEach(event => {
        if ((event['name'] === key) && event['ph'] === phase && event['ts'] != undefined) {
            result = event['ts'];
            return;
        }
    })
    return result;
}

function prepareData(events_group) {
    let report = []
    let column = []

    events_group.forEach(events => {
        events.data.forEach(event => {
            if (column.indexOf(event.name + ";" + event.ph) < 0) {
                column.push(event.name + ";" + event.ph);
            }
        })
    })

    column.forEach(event => {
        item = event.split(';')
        const begin_data = collect_event_time(events_group, item[0], item[1]);
        report.push(begin_data);
    })

    // LOAD_TASKS.forEach(item => {
    //     const event_name = item.id;
    //     const begin_data = collect_event_time(events_group, event_name, 'B');
    //     report.push(begin_data);
    //     const end_data = collect_event_time(events_group, event_name, 'E');
    //     report.push(end_data);
    // })

    // LOAD_EVENTS.forEach(item => {
    //     const event_name = item.id;
    //     const begin_data = collect_event_time(events_group, event_name, 'i');
    //     report.push(begin_data);
    // })

    report.sort(
        (a, b) => {
            return a[4] - b[4];
        }
    );

    return report;
}

function prepareRenderData(events_group) {

    let renderData = [];

    events_group.forEach(events => {
        let trace = {};
        trace.fileName = events.fileName;
        trace.data = [];
        events.renderData.forEach(event => {
            let item = {};
            // console.debug(JSON.stringify (event.extra))

            if (event.args instanceof Object) {
                event.extra = event.args;
            } else if (!(event.extra instanceof Object)) {
                event.extra = JSON.parse(event.extra);
            }

            //console.debug(event.extra);

            // 处理 batch_end事件
            if (is_render_batch_end(event)) {
                item.duration = event.dur;
                item.name = 'batch_' + event.extra.batchId;
                item.ts = event.ts;
                Object.keys(event.extra).forEach(key => {
                    if (key !== 'batchId') item[key] = event.extra[key];
                });
                trace.data.push(item);
            }

            // 处理 ffp_end事件
            if (is_ffp_end(event)) {
                item.name = event.name;
                item.duration = event.dur;
                item.ts = event.ts;
                Object.keys(event.extra).forEach(key => {
                    item[key] = event.extra[key];
                });
                trace.data.push(item);
            }
        })
        renderData.push(trace);
    });
    return renderData;
}

function prepareFp2FFPData(events_group) {

    let result = [];

    events_group.forEach(events => {
        let trace = {};
        trace.fileName = events.fileName;
        trace.data = [];
        events.fp2ffp.forEach(event => {
            if (event.name === 'render_fsp')
                if (!(event.extra instanceof Object) && event.extra != undefined) {
                    event.extra = JSON.parse(event.extra);
                }
            let item = trace.data.find((x) => x.name === event.name);
            if (!item) {
                item = { name: event.name, count: 1, totalcost: event.dur };
                trace.data.push(item);
            } else {
                item.count += 1;
                item.totalcost += event.dur;
            }

        })
        trace.data = trace.data.map(x => [x.name, x.count, x.totalcost]);
        result.push(trace);
    });

    return result;

}

function mergeCSVReport(report1, report2, file_path) {

    const data1 = report1.data;
    const data2 = report2.data
    let header = []
    header.push("事件名")
    header.push("事件类型")
    header.push("对照组变异系数");
    header.push("实验组变异系数");
    header.push("对照组平均值");
    header.push("实验组平均值");
    header.push("差值");
    header.push("差值/对照组平均值");
    let data = [];

    for (let i = 0; i < data1.length; i++) {
        data[i] = [];
        data[i][0] = data1[i][0];
        data[i][1] = data1[i][1];
        data[i][2] = data1[i][2];
        data[i][3] = data2[i][2];
        data[i][4] = data1[i][4];
        data[i][5] = data2[i][4];
        data[i][6] = (data2[i][4] - data1[i][4]).toFixed(2);
        data[i][7] = data2[i][4] === 0 ? 0 : ((data1[i][4] - data2[i][4]) / data2[i][4] * 100).toFixed(2) + "%";
    }
    fs.writeFileSync(file_path, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    data.forEach(item => {
        fs.writeFileSync(file_path, item.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    });
}

function mergeCSVTaskReport(data1, data2, file_path) {
    let header = []
    header.push("任务名")
    header.push("说明")
    header.push("对照组变异系数");
    header.push("实验组变异系数");
    header.push("对照组平均耗时")
    header.push("实验组平均耗时")
    header.push("差值");
    header.push("差值/对照组平均耗时");

    let data = [];

    for (let i = 0; i < data1.length; i++) {
        data[i] = [];
        data[i][0] = data1[i][0];
        data[i][1] = data1[i][1];
        data[i][2] = data1[i][2];
        data[i][3] = data2[i][2];
        data[i][4] = data1[i][4];
        data[i][5] = data2[i][4];
        data[i][6] = (data2[i][4] - data1[i][4]).toFixed(2);
        data[i][7] = data1[i][4] === 0 ? 0 : ((data2[i][4] - data1[i][4]) / data1[i][4] * 100).toFixed(2) + "%";
    }

    fs.writeFileSync(file_path, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    data.forEach(item => {
        fs.writeFileSync(file_path, item.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    });
}

function generateCSVReport(report, file_path) {
    if (report.data[0] === undefined) {
        return;
    }
    
    let header = []
    header.push("事件名")
    header.push("事件类型")
    header.push("变异系数");
    header.push("标准差");
    header.push("平均值");
    
    for (let i = 5; i < Object.keys(report.data[0]).length; i++) {
        header.push("data" + (i + 1 - 5));
    }

    fs.writeFileSync(file_path, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    report.data.forEach(item => {
        fs.writeFileSync(file_path, item.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    });

}

function prepareSystemData(events_group, phaseList) {
    if (phaseList.length <= 0) {
        return {
            nameColumn: [],
            avgList: [],
            valueColumns: []
        };
    }
    var nameColumnSet = new Set();
    var valueColumns = [];
    var avgList = [];
    // 收集所有出现过的内容行
    for (let i = 0; i < events_group.length; i++) {
        events = events_group[i];
        nameColumnSet = new Set([...nameColumnSet, ...new Set(Object.keys(events.systemInfoDic))]);
    }
    let phaseLength = phaseList.length;
    // 收集在开始事件和结束事件之间的 cpu 数据，并计算平均值
    for (let i = 0; i < events_group.length; i++) { // 前五个分别为阶段名、平均值等
        phaseList = phaseList.sort((a,b)=>a[i + 5] - b[i + 5])
        beginTime = phaseList[0][i + 5];
        endTime = phaseList[phaseLength - 1][i + 5];
        if (beginTime <= 0) {
            phaseList.forEach(phaseInfo => {
                if (beginTime <= 0 && phaseInfo[i + 5] > 0) {
                    beginTime = phaseInfo[i + 5]
                }
            })
        }
        events = events_group[i];
        valueColumn = [];
        for (const key of nameColumnSet)
        {
            newArray = [];
            value = 0.0;
            systemInfoArray = events.systemInfoDic[key];
            if (systemInfoArray != undefined) {
                systemInfoArray.forEach(systemInfo => {
                    if (systemInfo.ts >= beginTime && systemInfo.ts <= endTime) {
                        newArray.push(systemInfo);
                        value += systemInfo.value;
                    }
                });
            }
            avg = 0;
            if (newArray.length > 0) {
                avg = parseFloat((value/newArray.length).toFixed(2));
            }
            valueColumn.push(avg);
        }
        valueColumns.push(valueColumn);
    }
    nameColumnList = [];
    avgList = [];
    index = 0;
    for (const name of nameColumnSet) {
        avgSum = 0.0;
        hasValidData = false;
        valueColumns.forEach(array => {
            avgSum += array[index];
            if (array[index] > 0) {
                hasValidData = true;
            }
        });
        if (hasValidData) {
            nameColumnList.push(name);
            avgList.push(parseFloat((avgSum/valueColumns.length).toFixed(2)));
        } else {
            valueColumns.forEach(array => {
                array.splice(index, 1);
            });
        }
        index++;
    }

    return {
        nameColumn: nameColumnList,
        avgList: avgList,
        valueColumns: valueColumns
    };
}

function generateFP2FFPReport(reportData) {
    let header = [];
    header.push("name");
    header.push("count");
    header.push("totalDur");

    // 写每一个单独的文件
    let avgData = {};
    reportData.forEach(events => {
        let rows = {}
        let filepath = path.join(ROOTPATH, REPORT_PATH, FP2FFP_REPORT_PATH, "FP-FFP阶段日志_" + events.fileName + ".csv")
        fs.writeFileSync(filepath, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
        events.data.forEach(row => {
            rows[row[0]] = row.slice(1);
            fs.writeFileSync(filepath, row.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
        })
        Object.keys(rows).forEach(key => {
            if (!avgData[key]) {
                avgData[key] = []
            }
            avgData[key].push(rows[key]);
        })
    })

    // 写平均值文件
    let avgObj = {}
    Object.keys(avgData).forEach(key => {
        avgObj[key] = transPose(avgData[key]);
        avgObj[key] = avgObj[key].map(cols => {
            let sum = 0;
            let count = 0;
            cols.forEach(item => {
                sum += item === undefined ? 0 : item;
                count += item === undefined ? 0 : 1;
            });
            return sum / count;
        }).map(x => isNaN(x) ? '' : x);;
    });

    let result = []

    Object.keys(avgObj).forEach(key => {
        avgObj[key].unshift(key)
        result.push(avgObj[key]);
    })

    let filepath = path.join(ROOTPATH, REPORT_PATH, FP2FFP_REPORT_PATH, "FP-FFP阶段日志_平均值.csv")
    fs.writeFileSync(filepath, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    result.forEach(row => {
        fs.writeFileSync(filepath, row.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    })
}

function generateRenderReport(group, renderData) {

    let header = []

    // 固定顺序的表头
    header.push("name")
    header.push("duration")
    header.push("ffp")
    header.push("fp")
    header.push("fromBatch")
    header.push("fromBatchMax")
    header.push("fromBatchLast")
    header.push("batchGap")
    header.push("commandProcess")
    header.push("setChildren")
    header.push("createView")
    header.push("manageChildren")
    header.push("cascade")
    header.push("cascade_process")
    header.push("cascade_setValue")
    header.push("layout")
    header.push("layout_before")
    header.push("layout_process")
    header.push("layout_setValue")

    header.push("cssParse")
    header.push("lastBatchToFFP")
    header.push("batchCount")
    header.push("nodeCount")

    // 其他自定义字段加在后面

    renderData.forEach(events => {
        events.data.forEach(event => {
            Object.keys(event).forEach(key => {
                if (header.indexOf(key) === -1) {
                    header.push(key);
                }
            })
        });

    })


    //写每一个独立文件
    let avgData = {};
    renderData.forEach(events => {
        let rows = {}
        let filepath = path.join(ROOTPATH, REPORT_PATH, RENDER_REPORT_PATH, "渲染日志_" + events.fileName + ".csv")
        fs.writeFileSync(filepath, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
        events.data.forEach(event => {
            let row = [];
            header.forEach(col => {
                row.push(event[col]);
            })
            rows[event.name] = row.slice(1);
            fs.writeFileSync(filepath, row.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
        })
        Object.keys(rows).forEach(key => {
            if (!avgData[key]) {
                avgData[key] = []
            }
            avgData[key].push(rows[key]);
        })
    })


    // 写平均值文件
    let avgObj = {}
    Object.keys(avgData).forEach(key => {
        avgObj[key] = transPose(avgData[key]);
        avgObj[key] = avgObj[key].map(cols => {
            let sum = 0;
            let count = 0;
            cols.forEach(item => {
                sum += item === undefined ? 0 : item;
                count += item === undefined ? 0 : 1;
            });
            return sum / count;
        }).map(x => isNaN(x) ? '' : x);;
    });

    let result = []

    Object.keys(avgObj).forEach(key => {
        avgObj[key].unshift(key)
        result.push(avgObj[key]);
    })
    let filepath = path.join(ROOTPATH, REPORT_PATH, RENDER_REPORT_PATH, "渲染日志_平均值.csv")
    fs.writeFileSync(filepath, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    result.forEach(row => {
        fs.writeFileSync(filepath, row.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    })

}

function transPose(array) {
    let result = []
    for (let i = 0; i < array[0].length; i++) {
        let row = []
        for (let j = 0; j < array.length; j++) {
            row.push(array[j][i])
        }
        result.push(row)
    }
    return result
}

function generateReport(excludeAbnormalLog, report) {
    generateCSVReport(report, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "事件打点_剔除异常.csv" : "事件打点.csv"));

    generateCSVTaskReport(prepareTaskReportData(report), path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "任务耗时_剔除异常.csv" : "任务耗时.csv"));

    generateRenderReport(report.group, report.renderData);

    generateFP2FFPReport(report.fp2ffp);
}

function generateComparisonReport(excludeAbnormalLog, report1, report2) {
    generateCSVReport(report1, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "事件打点_对照组_剔除异常.csv" : "事件打点_对照组.csv"));
    generateCSVReport(report2, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "事件打点_实验组_剔除异常.csv" : "事件打点_实验组.csv"));

    const taskData1 = prepareTaskReportData(report1);
    const taskData2 = prepareTaskReportData(report2);
    generateCSVTaskReport(taskData1, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "任务耗时_对照组_剔除异常.csv" : "任务耗时_对照组.csv"));
    generateCSVTaskReport(taskData2, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "任务耗时_实验组_剔除异常.csv" : "任务耗时_实验组.csv"));

    generateRenderReport(report1.group, report1.renderData);
    generateRenderReport(report2.group, report2.renderData);

    mergeCSVReport(report1, report2, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "事件打点_对比_剔除异常.csv" : "事件打点_对比.csv"));
    mergeCSVTaskReport(taskData1, taskData2, path.join(ROOTPATH, REPORT_PATH, excludeAbnormalLog ? "任务耗时_对比_剔除异常.csv" : "任务耗时_对比.csv"));
}

function getFiles(url, ext) {
    return new Promise((resolve, reject) => {
        let allMatched = [];
        fs.readdir(url, function (err, files) {
            if (err) {
                reject(err);
            }
            files.forEach(function (file, index) {
                fs.stat(url + file, (err, stats) => {
                    if (stats.isFile()) {
                        if (path.extname(url + file) === ext) {
                            allMatched.push(file);
                        }
                    }
                    if (index === files.length - 1) {
                        resolve(allMatched);
                    }
                });
            });
        });
    })
}

async function getTestResults() {
    let testResults = [];
    let baseFiles = BASE_LOGS;
    let testFiles = TEST_LOGS;

    if (baseFiles.length > 0) {
        testResults.push({ group: 'base', logFiles: baseFiles });
    }
    if (testFiles.length > 0) {
        testResults.push({ group: 'test', logFiles: testFiles });
    }
    return testResults;
}

async function extractData(excludeAbnormalLog, group, logFiles) {
    if (!logFiles || logFiles.length == 0) {
        console.error("log files missing");
    }
    let events;
    try {
        events = await extractPerfLog(logFiles, group, "MSC-I-perf")
//        返回数据示例
//        [{
//            "fileName": "fileName",
//            "log": [{
//                "sessionId": [{
//                    "ph": "B",
//                    ...
//                }]
//            "cpuUsage": {
//                "all": "",
//                "thread_1": ""
//            }
//            }]
//        },...]
    }
    catch (err) {
        console.error("extract Log failed", err);
    }
    const result = classify_events(group, excludeAbnormalLog, events)
//    返回数据示例
//    [{
//        "fileName": "fileName",
//        "sessionId": "sessionId",
//        "data": [{
//                "ph": "B",
//                ...
//        }],
//        "renderData"": [{
//                "ph": "B",
//                ...
//        }]
//    },...]
    phaseList = prepareData(result)
    return { fileNames: result.map(x => x.fileName), 'result': phaseList, 'renderData': prepareRenderData(result), 'systemInfo': prepareSystemData(result, phaseList), 'fp2ffp': prepareFp2FFPData(result) };
}

async function main() {
    // 不去除异常运行
    let excludeAbnormalLog = false;
    await processData(excludeAbnormalLog);

    // if (EXCEPTION_LOGS.length > 0) {
    //     // 去除异常后重新运行
    //     excludeAbnormalLog = true;
    //     await processData(excludeAbnormalLog);
    //     console.debug("report generated successfully")
    // }
}

async function processData(excludeAbnormalLog) {

    console.debug('start process data ', excludeAbnormalLog ? 'excluding abnormal log' : '');
    if (excludeAbnormalLog) {
        console.error("Abnomral Logs:", EXCEPTION_LOGS);
    }
    let testResults = await getTestResults();
    console.debug('test result set', testResults);

    let report = {};

    if (testResults.length == 1) {
        let res = await extractData(excludeAbnormalLog, testResults[0].group, testResults[0].logFiles);
        report['fileName'] = res.fileNames
        report['data'] = res.result;
        report['renderData'] = res.renderData;
        report['fp2ffp'] = res.fp2ffp;
        report['systemInfo'] = res.systemInfo;
        report['group'] = testResults[0].group;
        generateReport(excludeAbnormalLog, report);
    }

    else if (testResults.length == 2) {
        let res1 = await extractData(excludeAbnormalLog, testResults[0].group, testResults[0].logFiles);
        let report1 = {};
        report1['fileName'] = res1.fileNames
        report1['data'] = res1.result;
        report1['renderData'] = res1.renderData;
        report1['fp2ffp'] = res1.fp2ffp;
        report1['systemInfo'] = res1.systemInfo;
        report1['group'] = testResults[0].group;
        generateReport(excludeAbnormalLog, report1);

        let report2 = {};
        let res2 = await extractData(excludeAbnormalLog, testResults[1].group, testResults[1].logFiles);
        report2['fileName'] = res2.fileNames
        report2['data'] = res2.result;
        report2['renderData'] = res2.renderData;
        report2['fp2ffp'] = res2.fp2ffp;
        report2['systemInfo'] = res2.systemInfo;
        report2['group'] = testResults[1].group;
        generateReport(excludeAbnormalLog, report2);
        generateComparisonReport(excludeAbnormalLog, report1, report2);
    }
}

const read_records = (data, index) => {
    const result = []
    data.forEach(item => {
        result.push([item[0], item[1], item[index]]);
    })
    return result
}

const find_record_timestamp = (records, key, phase) => {
    let result = 0;
    records.forEach(record => {
        if (record[0] === key && record[1] == phase) {
            result = record[2];
            return;
        }
    })
    return result;
}

const compute_task_time = (records, name) => {

    if (name === "service_ready") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "init_js_engine", 'E')
    }

    if (name === "send_app_route") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "service_ready", 'i')
    }

    if (name === "receive_app_route") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "send_app_route", 'i')
    }

    if (name === "receive_first_render") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "receive_app_route", 'i')
    }

    if (name === "first_render") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "launch", 'B')
    }

    if (name === "send_first_render") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "receive_first_render", 'i')
    }

    if (name === "first_render_v2") {
        return find_record_timestamp(records, name, 'i') - find_record_timestamp(records, "launch", 'B')
    }

    const begin_stamp = find_record_timestamp(records, name, 'B')
    const end_stamp = find_record_timestamp(records, name, 'E')
    return end_stamp - begin_stamp
}

const generate_task_time_column = (data, columnIndex, names) => {
    const column = []
    records = read_records(data, columnIndex)
    names.forEach(name => {
        column.push(Math.round(compute_task_time(records, name)))
    })
    return column
}

const generate_task_column = (report) => {
    let column = []
    report.data.forEach(row => {
        if (column.indexOf(row[0]) < 0) {
            column.push(row[0]);
        }
    })
    // LOAD_TASKS.forEach(item => {
    //     column.push(item.id);
    // });
    // LOAD_EVENTS.forEach(item => {
    //     column.push(item.id);
    // });
    return column;
}

const generate_task_desc_column = (name_column) => {

    let column = []
    name_column.forEach(row => {

        let desc = LOAD_TASKS.find(item => item.id == row);
        if (!desc) {
            desc = LOAD_EVENTS.find(item => item.id == row);
        }

        column.push(desc ? desc.name : '');
    })
    return column;
}

// 生成任务耗时数据
function prepareTaskReportData(report) {
    let header = []
    const name_column = generate_task_column(report);
    const desc_column = generate_task_desc_column(name_column)
    //const mrn_column = generate_task_time_column("mrn_load_time.csv")
    const msc_columns = []

    //header.push("mrn耗时")

    msc_columns.push(name_column.concat(report.systemInfo.nameColumn));
    msc_columns.push(desc_column.concat("cpu 平均值"));
    msc_columns.push(generate_task_time_column(report.data, 4, name_column).concat(report.systemInfo.avgList));
    if (report.data[0] === undefined) {
        return [];
    }
    
    for (let i = 5; i < report.data[0].length; i++) {
        header.push("data" + (i - 4));
        msc_columns.push(generate_task_time_column(report.data, i, name_column).concat(report.systemInfo.valueColumns[i-5]));
    }

    const result = msc_columns[0].map((col, i) => {
        return msc_columns.map(row => {
            return row[i]
        })
    });
    result.forEach(row => {
        const data = row.slice(3, row.length);
        const avg = (row[2]).toFixed(2);
        const sigma = Math.sqrt(data.reduce((acc, x) => acc + Math.pow(x - avg, 2), 0) / data.length);
        const variance = sigma / avg;
        row.splice(2, 0, isNaN(variance) ? 0 : (variance * 100).toFixed(2) + "%", isNaN(sigma) ? 0 : sigma.toFixed(2));
    });

    const lastRow = result[result.length - 1];
    const sigma = parseFloat(lastRow[3]);
    const avg = lastRow[4];

    // 放入异常集合
    for (let i = 5; i < lastRow.length; i++) {
        let isAbnormal = false;
        // if (lastRow[i] > 6000) {
        //     isAbnormal = true;
        // }


        if (Math.abs(lastRow[i] - avg) > 2 * sigma) {
            isAbnormal = true;
        }

        if (isAbnormal && EXCEPTION_LOGS.indexOf(report.fileName[i - 5]) < 0) {
            console.debug(i, report.fileName[i - 5]);
            EXCEPTION_LOGS.push(report.fileName[i - 5])
        }
    }

    return result;
}

// 生成任务耗时报告
function generateCSVTaskReport(data, file_path) {
    if (data[0] === undefined) {
        return;
    }
    let header = []
    header.push("任务名")
    header.push("说明")
    header.push("变异系数");
    header.push("标准差");
    header.push("平均耗时")
    for (let i = 5; i < Object.keys(data[0]).length; i++) {
        header.push("data" + (i + 1 - 5));
    }
    fs.writeFileSync(file_path, header.join() + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    data.forEach(item => {
        fs.writeFileSync(file_path, item.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    });
}

// 输入参数解析，脚本入口
const args = process.argv.splice(2);
console.debug(args);
const ROOTPATH = (args && args[0]) ? args[0] : './';
const BASE_LOGS = (args && args[1] && args[1] != "null") ? args[1].split(",") : [];
const TEST_LOGS = (args && args[2] && args[2] != "null") ? args[2].split(",") : [];

const LOG_FILE_NAME = (args && args[3]) ? args[3] : undefined;
const EXCEPTION_LOGS = [];
const REPORT_PATH = "originReport"
const RENDER_REPORT_PATH = "render";
const FP2FFP_REPORT_PATH = "fp2ffp";

if (!fs.existsSync(path.join(ROOTPATH, REPORT_PATH))) {
    fs.mkdirSync(path.join(ROOTPATH, REPORT_PATH), () => { });
}
if (!fs.existsSync(path.join(ROOTPATH, REPORT_PATH, RENDER_REPORT_PATH))) {
    fs.mkdirSync(path.join(ROOTPATH, REPORT_PATH, RENDER_REPORT_PATH), () => { });
}
if (!fs.existsSync(path.join(ROOTPATH, REPORT_PATH, FP2FFP_REPORT_PATH))) {
    fs.mkdirSync(path.join(ROOTPATH, REPORT_PATH, FP2FFP_REPORT_PATH), () => { });
}

main();
