import fileParser from './file-parser.js';
import reportConfig from './reports/config.js';
import outputReports from './report-writter.js';
import {deepClone} from './utils.js';

const args = process.argv.splice(2);
const ROOTPATH = (args && args[0]) ? args[0] : './';

main();




async function main() {


    const results = fileParser.parseResultFile(ROOTPATH);
//    console.log("读取自动测试结果集完成", results);

    const perfData = await fileParser.parsePerfData(ROOTPATH, results);
//    console.log("提取性能日志完成", perfData);

    for (let i = 0; i < reportConfig.length; i++) {
        console.log("======报表生成开始", reportConfig[i].name);
        const processor = await import(reportConfig[i].script);
        
        const data = [];
        deepClone(perfData, data);
        const reportData = processor.default(data, reportConfig[i]);
        console.log("======报表数据准备完成");

        outputReports(ROOTPATH, reportData, reportConfig[i])
        console.log("======报表输出到文件完毕");
    }
}
