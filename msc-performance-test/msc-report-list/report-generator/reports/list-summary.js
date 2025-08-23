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


function isListSummaryEvent(event) {
    return event['name'] === 'MSC-List-Perf-Summary';
}

function extractEvents(trace) {
    let load_data = {};
    if (!trace.data) return;
    trace.data.forEach(event => {
        // 检测到结束事件
        if (isListSummaryEvent(event)) {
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
    // console.log(events.data);
    let report = [];
    let headerRow = ['name', 'desc', 'value', 'avg', 'totalTime', 'max', 'min', 'count'];

    let valueCol = [];
    let avgCol = [];
    let totalTimeCol = [];
    let maxCol = [];
    let minCol = [];
    let countCol = [];

    FIX_ORDERD_KEYS.forEach(key => {
        const v = events.data.args[key];
        valueCol.push((v && !(v instanceof Object)) ? v.toFixed(2) : '');
        avgCol.push((v && v.avg !== undefined) ? v.avg.toFixed(2) : '');
        totalTimeCol.push((v && v.totalTime !== undefined) ? v.totalTime.toFixed(2) : '');
        maxCol.push((v && v.max !== undefined) ? v.max.toFixed(2) : '');
        minCol.push((v && v.min !== undefined) ? v.min.toFixed(2) : '');
        countCol.push((v && v.count !== undefined) ? v.count.toFixed(2) : '');
    });

    report.push(FIX_ORDERD_KEYS);
    report.push(FIX_ORDERD_DESC);
    report.push(valueCol);
    report.push(avgCol);
    report.push(totalTimeCol);
    report.push(maxCol);
    report.push(minCol);
    report.push(countCol);

    report = transPose(report);
    report.unshift(headerRow);
    return report;
}

const FIX_ORDERD_KEYS = [
    "load_total",
    "load_expression",
    "load_append",
    "load_slice",
    "load_update",
    "load_scrollToIndex",
    "load_remove",
    "load_new_cell",
    "load_virtual_dom",
    "load_shadow",
    "load_cascade",
    "load_layout",

    "slide_cell",

    "slide_new_cell",
    "slide_new_virtual_dom",
    "slide_new_shadow",
    "slide_new_cascade",
    "slide_new_layout",

    "slide_reuse_cell",
    "slide_reuse_virtual_dom",
    "slide_reuse_shadow",
    "slide_reuse_cascade",
    "slide_reuse_layout",

    "slide_cell_reuse_ratio",
    "slide_view_reuse_ratio",
    "slide_shadow_reuse_ratio",
    "slide_mv_finger_speed",
    "slide_mv_decelerate_speed"
]

const FIX_ORDERD_DESC = [
    "加载长列表总耗时",
    "表达式解析总耗时",
    "append数据处理总耗时",
    "slice数据处理总耗时",
    "update数据处理总耗时",
    "scrollToIndex总耗时",
    "remove数据处理总耗时",
    "创建Cell总耗时",
    "virtual dom构建总耗时",
    "ShadowView创建总耗时",
    "cascade总耗时",
    "layout总耗时",

    "滑动时单Cell布局耗时",

    "滑动时新建单cell耗时",
    "滑动时新建单cell virtual dom构建耗时",
    "滑动时新建单cell ShadowView创建耗时",
    "滑动时新建单cell cascade耗时",
    "滑动时新建单cell cascade耗时",

    "滑动时复用单cell耗时",
    "滑动时复用单cell virtual dom构建耗时",
    "滑动时复用单cell ShadowView创建耗时",
    "滑动时复用单cell cascade耗时",
    "滑动时复用单cell cascade耗时",

    "滑动Cell复用率",
    "滑动View复用率",
    "滑动Shadow View复用率",
    "拖拽滑动速率",
    "离屏滑动速率"
]



export default getReportData;


