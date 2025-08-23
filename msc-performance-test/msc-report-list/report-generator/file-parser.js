import path from 'path';
import fs from 'fs';
import readline from 'readline';

const fileParser = {
    parsePerfData: async (rootPath, resultSet) => {
        for (let i = 0; i < resultSet.length; i++) {

            // TODO 判断是否丢弃数据
            if (resultSet[i].trace_path) {
                const current_path = path.resolve(rootPath, resultSet[i].trace_path);
                if (fs.existsSync(current_path)) {
                    const res = await extractPerfLog(current_path);
                    resultSet[i].data = res;
                } else {
                    console.error('file not found: ' + current_path);
                }
            }
        }
        return resultSet;
    },

    parseResultFile: (rootPath) => {
        let test = extractResultFileContent(rootPath, "test");
        let base = extractResultFileContent(rootPath, "base");
        return test.concat(base).filter(item=>item.canUseToAnalyze);
    },
}




function extractResultFileContent(rootPath, group) {
    const file_path = path.resolve(rootPath, "result_" + group + ".json");
    let data = [];
    if (fs.existsSync(file_path)) {
        data = JSON.parse(fs.readFileSync(file_path, 'utf8'));
    }
    data.forEach((item => {
        item.group = group;
    }))
    return data;
}




// 从文件中提取性能日志
async function extractPerfLog(file_path) {
    return new Promise((resolve, reject) => {
        let result = [];
        try {
            const data = fs.readFileSync(file_path, 'UTF-8').toString()
            let eventList = JSON.parse(data)["traceEvents"]
            eventList.forEach(event => {
                if (event["ts"] > 0) {
                    if (event["eventId"]) {
                        event["name"] = event["name"].replace("_" + event["eventId"], "")
                    }
                    result.push(event);
                }
            })
            result = result.sort((a, b) => a.ts - b.ts);
            resolve(result);
        } catch (e) {
            reject(e);
        }
    });
}


export default fileParser;