import { getResourceUrl } from "../common/resource";
import { BigPanel } from "../component/Panel";
import './Detail.scss';
import { ErrorDetail, TestDataContext, TestGroupData, TestRoundData } from '../context/TestDataContext';
import { SelectedRoundContext } from "../context/SelectedRoundContext";
import { UnitView } from "../context/UnitContext";
import { Button, Collapse, Dropdown, Menu, message } from "@ss/mtd-react";
import { showErrorDialog, showInfoDialog } from "../component/modal";
import { showLogDialog } from "../component/LogView";
import { fetchAndOpenTracePage, openFile } from "../common/openfile";


function ErrorDetailView({ errorDetail }: { errorDetail: ErrorDetail | undefined }) {
    if (!errorDetail) {
        return null;
    }
    return (
        <table>
            <tbody>
                <tr>
                    <td>错误类型</td>
                    <td>{errorDetail.type}</td>
                </tr>
                <tr>
                    <td>错误信息</td>
                    <td>{errorDetail.message}</td>
                </tr>
                <tr>
                    <td>错误堆栈</td>
                    <td><pre>{errorDetail?.stack?.join('\n')}</pre></td>
                </tr>
            </tbody>
        </table>
    )
}


function SingleTestRound({ data, round, shouldShowSceneText = false }: { data: TestRoundData, round: number, shouldShowSceneText?: boolean }) {
    const { isTestRoundSelected, setTestRoundSelected } = SelectedRoundContext.useContainer();
    const moreMenu = (
        /* @ts-ignore */
        <Menu inlineIndent={16}>
            <Menu.Item onClick={() => showLogDialog(data.log_path)}>查看运行日志</Menu.Item>
            <Menu.Item onClick={() => fetchAndOpenTracePage(data.trace_path)}>查看Trace</Menu.Item>
            <Menu.Item onClick={() => fetchAndOpenTracePage(data.perfettoTraceFile)}>查看Perfetto Trace</Menu.Item>
            {data.androidTraceFile && <Menu.Item onClick={() => data.androidTraceFile && fetchAndOpenTracePage(data.androidTraceFile)}>查看Android Trace</Menu.Item>}
            {data.viewInfoFile && <Menu.Item onClick={() => data.viewInfoFile && openFile(data.viewInfoFile)}>查看View分析报告</Menu.Item>}
            <Menu.Item>
                <a style={{textDecoration: 'none', color: 'inherit'}} href={data.perfettoTraceFile} download={data.perfettoTraceFile}>下载Perfetto Trace</a>
            </Menu.Item>
            {data.performanceDataZip && (
                <Menu.Item>
                    <a style={{textDecoration: 'none', color: 'inherit'}} href={data.performanceDataZip} download={data.performanceDataZip}>下载性能数据（仅Android）</a>
                </Menu.Item>
            )}
        </Menu>
    );
    return (
        <div className="round-container">
            <div className='round-number'>{round}</div>
            <div className="round-check">
                <input type="checkbox" checked={isTestRoundSelected(data)} onChange={(e) => {
                    setTestRoundSelected(data, e.target.checked)
                }}></input>
            </div>
            <img className="round-screen-shot" src={getResourceUrl(data.screen_shot_path)} alt="截图" />
            <table className='round-data-panel'>
                <tbody>
                    <tr className={`round-data-container success-status ${data.success ? '' : 'error'}`}>
                        <td>状态</td>
                        <td>{data.success ? '成功' : '失败'}</td>
                    </tr>
                    {shouldShowSceneText && <tr className="round-data-container">
                        <td>测试场景</td>
                        <td>{data.scene}</td>
                    </tr>}
                    <tr className="round-data-container">
                        <td>FP</td>
                        <td><UnitView valueInMs={data.FP} /></td>
                    </tr>
                    <tr className="round-data-container">
                        <td>FFP</td>
                        <td><UnitView valueInMs={data.FFP} /></td>
                    </tr>
                    {
                        data.phaseList && Object.keys(data.phaseList).map((key) => {
                            return <tr className="round-data-container">
                                <td>{key}</td>
                                <td>{data.phaseList[key]}</td>
                            </tr>
                        })
                    }
                    <tr className="round-data-container">
                        <td>LogCat日志</td>
                        <td>
                            <div className="link" onClick={() => showLogDialog(data.logcat_path)}>查看</div>
                        </td>
                    </tr>
                    {
                        !data.success &&
                        <tr className="round-data-container">
                            <td colSpan={2}>
                                <Button onClick={() => showInfoDialog({
                                    title: '错误信息',
                                    message: <ErrorDetailView errorDetail={data.error_detail} />,
                                    style: {width: '100%'}
                                })}>查看异常</Button>
                            </td>
                        </tr>
                    }
                    <tr className="round-data-container">
                        <td colSpan={2}>
                            <Dropdown content={moreMenu}>
                                <Button>更多操作</Button>
                            </Dropdown>
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
    )
}

function SingleTestRoundList({ data }: { data: TestGroupData }) {
    return (
        <div className="test-round-list">
            {data?.map((e, i) => <SingleTestRound key={i} data={e} round={i} shouldShowSceneText={false} />)}
        </div>
    )
}

export function DetailPanel() {
    const { testData } = TestDataContext.useContainer();
    return (
        <BigPanel title="详细数据">
            {/* @ts-ignore */}
            <Collapse className="detail-collapse" defaultValue={['test', 'base']}>
                <Collapse.Item title={'实验组数据'} code='test' >
                    <SingleTestRoundList data={testData?.test} />
                </Collapse.Item>
                <Collapse.Item title={'对照组数据'} code='base' >
                    <SingleTestRoundList data={testData?.base} />
                </Collapse.Item>
            </Collapse>
        </BigPanel>
    )
}