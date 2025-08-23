// 用于从插桩的log文件生成trace的脚本

import path from 'path';
import fs from 'fs';
import readline from 'readline';
const args = process.argv.splice(2);
const FILE_PATH = args[0];

const UTC_TIME_STAMP = 1657090876366
main();




async function main() {
    const perfData = await extractPerfLog(FILE_PATH);
    console.log(perfData);
    let eventCounts = {};
    let eventStartThread = {};

    perfData.forEach(x=>{
        const key = x.name + x.ph;
        if (!eventCounts[key]) eventCounts[key] = 0;
        eventCounts[key]++;
        if (eventCounts[key] > 1) x.name += '_' + (eventCounts[key] - 1);
        if (x.ts>UTC_TIME_STAMP) {
            x.ts = x.ts - UTC_TIME_STAMP;
        }

        const index = x.name+'_' + (eventCounts[key] - 1);
        if (!eventStartThread[index]) eventStartThread[index] = 0;
        if (x.ph === 'B'){
            eventStartThread[index] = x.tid;
        } else if (x.ph === 'E' && x.cat!=="hook") {
            x.tid = eventStartThread[index];
        }
        x.ts*=1000;
    });

    const data = {"traceEvents": [perfData]}

    const outputFile = path.join('.', 'outputTrace.json');
    fs.openSync(outputFile,  'w+' );
   
    fs.writeFileSync(outputFile, JSON.stringify(data), { flag: 'a' }, (err) => { console.error(err) });
    
}

// 从文件中提取性能日志
async function extractPerfLog(file_path) {
    return new Promise((resolve, reject) => {
        let result = [];
        try {
            let inputstream = fs.createReadStream(file_path);
            let linestream = readline.createInterface({
                input: inputstream
            });

            linestream.on('line', function (line) {
                // let subStrings = line.split(/\MSC-I.*?\-perf[\:\]]/ig);
                let subStrings = line.split('MSC-I-perf:');
                if (subStrings.length == 2) {
                    let contentStr = subStrings[1];
                    // ios的tag带有中括号，需要去掉
                    // if (contentStr.startsWith(']{') || contentStr.startsWith(':')) {
                    // contentStr = contentStr.slice(1);
                    try {
                        let contentJson = JSON.parse(contentStr);
                        result.push(contentJson);
                    } catch (e) {
                        //console.log(e);
                    }
                    // }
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
    });
}

