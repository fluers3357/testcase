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
        console.debug(trace.data);
        console.debug("startIndex=", startIndex, ",data=", trace.data[startIndex]);
        console.debug("endIndex=", endIndex, ",data=", trace.data[endIndex]);
        let start = false
        let end = false
        let events = []
        let eventCounts = {};
        if (startIndex < 0 || endIndex < 0) {
            return;
        }

        let startTimeStamp = trace.data[startIndex].ts;
        let endTimeStamp = trace.data[endIndex].ts;
        if ((trace.data[endIndex].name === 'FFP' || trace.data[endIndex].name === 'FFPEnd') && trace.data[endIndex].ph === 'X') {
            endTimeStamp = trace.data[endIndex].ts + trace.data[endIndex].dur;
        }

        trace.data.forEach((event, index) => {
            if (event['ph'] === 'X') {
                if (event.ts >= startTimeStamp && event.ts + event.dur <= endTimeStamp) {
                    addEvent(events, eventCounts, event, startTimeStamp);
                }
            }
            // !(event.name === 'launch' && event.extra) &&
            else if (event.ts >= startTimeStamp && event.ts <= endTimeStamp) {
                addEvent(events, eventCounts, event, startTimeStamp);
            }
        });

        events = events.reduce((res,item)=>{
            let i = res.find(x=>x.name==item.name);
            if (i) {i.dur += item.dur;}
            else {
                res.push(item)
            }
            return res;
        },[]);

        load_data.push({ group: trace.group, round: trace.round, data: events, FP: trace.FP, FSP: trace.FSP });
    });
    return load_data;
}

function addEvent(events, eventCounts, event, startTime) {
    const key = event.name + event.ph;
    if (!eventCounts[key]) {
        eventCounts[key] = 1;
        event.seq = 1;
    } else {
        event.seq = eventCounts[key]
    }
    eventCounts[key]++;
    if (event.ph ==='E'){
        const beginEvent = events.find(x=> {return (x.name == event.name && event.seq == x.seq && x.ph =='B')});
        if (beginEvent) {
            beginEvent.dur = Math.round((event.ts - beginEvent.ts) / 1000.0);
        }
    } else if (event.ph ==='B') {
        events.push(event);
    } else if (event.ph === 'X') {
        event.dur = Math.round(event.dur / 1000.0)
        events.push(event);
    }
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
            dataRow.push(e ? e.dur : '');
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

    report.unshift(['任务名', '标准差', '变异系数', '耗时均值'].concat(dataColunms));
    return report;
}



export default getReportData;


