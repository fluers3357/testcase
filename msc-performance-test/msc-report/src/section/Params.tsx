import { BigPanel } from '../component/Panel';
import './Params.scss';
import { ParamsContext, ParamsData } from '../context/ParamsContext';
import { useEffect, useState } from 'react';
import { Collapse } from "@ss/mtd-react";

export function Params() {
    const { paramsData } = ParamsContext.useContainer();
    const [getParamsdata, setParamsData] = useState<ParamsData>();
    
    useEffect(() => {
        setParamsData(paramsData);
    }, [paramsData])

    if (!getParamsdata) {
        return null;
    }
    
    return (
        <BigPanel title='测试参数' >
            {/* @ts-ignore */}
            <Collapse className="detail-collapse">
                <Collapse.Item title={'测试参数'} code='params' >
                    <table className='round-data-panel'>
                        <tbody>
                            <tr className="params-data-container">
                                <td>设备型号</td>
                                <td>{getParamsdata.device_info}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>执行次数</td>
                                <td>{getParamsdata.count}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>测试用例</td>
                                <td>{getParamsdata.case_desc}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>任务描述</td>
                                <td>{getParamsdata.description}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>对照链接</td>
                                <td className="params-data-column">{getParamsdata.base_msc_bundle_url}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>实验链接</td>
                                <td className="params-data-column">{getParamsdata.test_msc_bundle_url}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>对照应用包</td>
                                <td className="params-data-column">{getParamsdata.base_package_url}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>实验应用包</td>
                                <td className="params-data-column">{getParamsdata.test_package_url}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>性能测试仓库分支</td>
                                <td className="params-data-column">{getParamsdata.branch}</td>
                            </tr>
                            <tr className="params-data-container">
                                <td>链接</td>
                                <td className="params-data-column"><a href={getParamsdata.upload_url}>归档链接</a>   |  <a href={getParamsdata.report_url}>报告链接</a></td>
                            </tr>
                        </tbody>
                    </table>
                </Collapse.Item>
            </Collapse>
        </BigPanel>
    )
}
