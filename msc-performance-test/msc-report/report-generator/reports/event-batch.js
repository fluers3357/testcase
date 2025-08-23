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


function isStartEvent(event) {
    return event['name'] == 'MSC Perf Log Begin' || event['name'] == 'FFPStart'
}

function isEndEvent(event) {
    return event['name'] === 'FFP' || event['name'] == 'FFPEnd';
}


function extractEvents(group, perfData) {

    let load_data = [];

    perfData = perfData.filter(x => x.group === group);

    perfData.forEach((trace) => {
        if (!trace.data) return;
        let startIndex = [...trace.data].reverse().findIndex(isStartEvent);
        let endIndex = [...trace.data].reverse().findIndex(isEndEvent);
        if (startIndex > -1) {
            startIndex = trace.data.length - 1 - startIndex;
        }

        if (endIndex > -1) {
            endIndex = trace.data.length - 1 - endIndex;
        }
        // console.log(startIndex);
        // console.log(endIndex);
        // console.log(trace.data);
        let start = false
        let end = false
        let events = []
        let eventCounts = {};

        if (startIndex < 0 || endIndex < 0) {
            return;
        }

        let startTimeStamp = trace.data[startIndex].ts;
        let endTimeStamp = trace.data[endIndex].ts;
        if ((trace.data[endIndex].name === 'FFPEnd' || trace.data[endIndex].name === 'FFP') && trace.data[endIndex].ph === 'X') {
            endTimeStamp = trace.data[endIndex].ts + trace.data[endIndex].dur;
        }

        trace.data.forEach(event => {

            // 检测到开始事件
            if (isStartEvent(event)) {
                addEvent(events, eventCounts, event, startTimeStamp);
                start = true
                end = false
                console.debug("====load start====", event)
            }

            // 检测到结束事件
            else if (isEndEvent(event)) {
                addEvent(events, eventCounts, event, startTimeStamp);
                load_data.push({ group: trace.group, round: trace.round, data: events, FP: trace.FP, FSP: trace.FSP });
                events = []
                eventCounts = {};
                start = false;
                end = true
                console.debug("====load end====", event)
            }
            else if (start && !end) {

                if (event['ph'] === 'X') {
                    if (event.ts > startTimeStamp && event.ts + event.dur < endTimeStamp) {
                        addEvent(events, eventCounts, event, startTimeStamp);
                    }
                }
                // !(event.name === 'launch' && event.extra) &&
                else if (event.ts > startTimeStamp && event.ts < endTimeStamp) {
                    addEvent(events, eventCounts, event, startTimeStamp);
                }
            }
        });
    });
    return load_data;
}

function addEvent(events, eventCounts, event, startTime) {
    event.ts = event.ts - startTime;
    const key = event.name + event.ph;
    if (!eventCounts[key]) eventCounts[key] = 0;
    eventCounts[key]++;
    if (eventCounts[key] > 1) event.name += '_' + (eventCounts[key] - 1) + '_' + event.ph;
    else event.name += '_' + event.ph;
    events.push(event);
    console.debug("---add event---", event);
}

function convertToTable(eventsGroup) {
    let report = [];
    const names = eventsGroup.map(x => x.data.map(e => e.name));
    const nameRow = mergeArrays(...names);
    const dataColunms = [];
    eventsGroup.forEach((events, i) => {
        dataColunms.push('data' + i)
        let dataRow = [];
        nameRow.forEach(name => {
            const e = events.data.find(x => x.name === name)
            dataRow.push(e ? e.ts : '');
        })
        dataRow.unshift(events.FSP);
        dataRow.unshift(events.FP);
        report.push(dataRow);
    });

    report = transPose(report);

    const avgCol = report.map(x => avg(x.filter(i => i != '')));
    const sigmaCol = report.map(x => sigma(x.filter(i => i != '')));
    const varianceCol = report.map(x => variance(x.filter(i => i != '')));

    nameRow.unshift('FSP');
    nameRow.unshift('FP');
    report.forEach((x, i) => {
        x.unshift(avgCol[i]);
        x.unshift(varianceCol[i])
        x.unshift(sigmaCol[i])
        x.unshift(nameRow[i])
    });

    report.unshift(['事件名', '标准差', '变异系数', '均值'].concat(dataColunms));
    return report;
}



export default getReportData;


