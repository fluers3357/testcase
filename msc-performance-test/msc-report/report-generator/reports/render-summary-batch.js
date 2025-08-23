import { mergeArrays, transPose, avg, sigma, variance } from '../utils.js';
const getReportData = (perfData, config) => {


    // extract Data between start event and end event
    let testEvents = extractEvents('test', perfData);
    let baseEvents = extractEvents('base', perfData);




    // calculate all timestamps relative to launch time

    let testEventsTable = [];
    let baseEventsTable = [];

    if (testEvents.length > 0) {
        testEventsTable = convertToTable(testEvents);
    }

    if (baseEvents.length > 0) {
        baseEventsTable = convertToTable(baseEvents);
    }

    return [
        {
            data: testEventsTable,
            outputFile: config.name + '_实验组.csv'
        },
        {
            data: baseEventsTable,
            outputFile: config.name + '_对照组.csv'
        }];
};



function isRenderSummaryEvent(event) {
    return event['name'] === 'render_fsp';
}

function extractEvents(group, perfData) {

    let load_data = [];

    perfData = perfData.filter(x => x.group === group);

    perfData.forEach((trace) => {
        if (!trace.data) return;
        trace.data.forEach(event => {
            // 检测到结束事件
            if (isRenderSummaryEvent(event)) {
                if (!event.args && event.extra) {
                    event.args = event.extra;
                }
                load_data.push({ group: trace.group, round: trace.round, data: event, FP: trace.FP, FSP: trace.FSP });
                console.debug("====load end====");
            }
        });
    });
    return load_data;
}




function convertToTable(eventsGroup) {
    let report = [];
    let headerRow = ['name',  'value'];
    let valueCol = [];
    let groupData = {}

    const calAvg = (array)=>{
        const filtered =  array.filter(x=>x!=='');
        return filtered.length>0? filtered.reduce((acc,x)=>acc+x,0)/filtered.length:0
    }

    FIX_ORDERD_KEYS.forEach(key => {
        groupData.key = {value:[],avg:[],totalTime:[],max:[], min:[], count:[]};
        eventsGroup.forEach(events=>{
            const v = events.data.args[key];
            groupData.key.value.push(v);
        })
        valueCol.push(calAvg( groupData.key.value));

    });

    report.push(FIX_ORDERD_KEYS);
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