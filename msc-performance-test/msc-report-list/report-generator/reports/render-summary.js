import { mergeArrays, transPose, avg, sigma, variance } from '../utils.js';
const getReportData = (perfData, config) => {


    let reports = [];
    
    perfData.forEach((trace) => {
        let events = extractEvents(trace);
        if (events) {
            if (Object.keys(events).length > 0) {
                let table = convertToTable(events);
                reports.push({
                    data: table,
                    outputFile: config.name + '_round' + trace.round + '_' + trace.group + '.csv'
                });
            }
        }
    });

    return reports;
};


function isRenderSummaryEvent(event) {
    return event['name'] === 'render_fsp';
}

function extractEvents(trace) {
    let load_data = {};
    if (!trace.data) return;
    trace.data.forEach(event => {
        // 检测到结束事件
        if (isRenderSummaryEvent(event)) {
            if (!event.args && event.extra) {
                event.args = event.extra;
            }
            load_data = { group: trace.group, round: trace.round, data: event, FP: trace.FP, FSP: trace.FSP };
            console.debug("====load end====");
        }
    });
    return load_data;
}


function convertToTable(events) {

    let report = [];
    let headerRow = ['name', 'value'];

    let valueCol = [];

    FIX_ORDERD_KEYS.forEach(key => {
        const v = events.data.args[key];
        valueCol.push(v);
    });

    report.push(FIX_ORDERD_KEYS);
    //report.push(FIX_ORDERD_DESC);
    report.push(valueCol);
    report = transPose(report);
    report.unshift(headerRow);
    return report;
}

const FIX_ORDERD_KEYS = [
    "fp",
    "fsp",
    "cascade_process",
    "cssParse",
    "manageChildren",
    "cascade",
    "commandCount",
    "commandProcess",
    "batchCount",
    "fromBatchMax",
    "cascade_setValue",
    "layout",
    "fromBatchLast",
    "updateView",
    "layout_before",
    "commandGap",
    "batchGap",
    "nodeCount",
    "lastBatchToFSP",
    "createView",
    "layout_process",
    "setChildren",
    "layout_setValue",
    "fromBatch"
    
]

// const FIX_ORDERD_DESC = [
//     "首帧渲染",
//     "首屏稳定",
//     "cascade_process",
//     "cssParse",
//     "manageChildren",
//     "cascade",
//     "commandCount",
//     "commandProcess",
//     "batchCount",
//     "fromBatchMax",
//     "cascade_setValue",
//     "layout",
//     "fromBatchLast",
//     "updateView",
//     "layout_before",
//     "commandGap",
//     "batchGap",
//     "nodeCount",
//     "lastBatchToFSP",
//     "createView",
//     "layout_process",
//     "setChildren",
//     "layout_setValue",
//     "fromBatch"
// ]



export default getReportData;


