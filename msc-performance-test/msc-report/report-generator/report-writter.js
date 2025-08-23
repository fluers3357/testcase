import fs from 'fs';
import path from 'path';

const output = (ROOTPATH, reports, config)=>{

    if (!fs.existsSync(path.join(ROOTPATH, 'report'))) {
        fs.mkdirSync(path.join(ROOTPATH, 'report'), () => { });
    }

    reports.forEach(report=>{
        writeCSVFile(report, ROOTPATH, config);
    })
}

function writeCSVFile(report, ROOTPATH,  config){
    const outputDir = path.join(ROOTPATH, 'report',config.outdir)
    if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, () => { });
    }
    const outputFile = path.join(outputDir, report.outputFile);
    fs.openSync(outputFile,  'w+' );
    // fs.writeFileSync(outputFile, report.outputFile + '\n', { flag: 'w+' }, (err) => { console.error(err) });
    report.data.forEach(item => {
        fs.writeFileSync(outputFile, item.join() + '\n', { flag: 'a' }, (err) => { console.error(err) });
    });


}


export default output;