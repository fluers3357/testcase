import { BigPanel } from '../component/Panel';
import { toPercent } from '../common/format';
import './Summary.scss';
import { TestData, TestDataContext, TestGroupData, TestRoundData } from '../context/TestDataContext';
import { useEffect, useState } from 'react';
import { SelectedRoundContext } from '../context/SelectedRoundContext';
import { Button, Checkbox, message } from '@ss/mtd-react'
import { max, min } from '../common/math';

export interface MetricsStatData {
    avg: number;
    cv: number;
    count: number;
    data: number[];
}

export interface MetricsStatDataToShow extends MetricsStatData {
    abnormalData: number[];
}

export interface SummaryGroupPhaseData {
    name: string;
    value: MetricsStatDataToShow;
}

export interface SummaryGroupData {
    fp: MetricsStatDataToShow;
    ffp: MetricsStatDataToShow;
    phaseList: SummaryGroupPhaseData[];
}

export interface SummaryData {
    test?: SummaryGroupData;
    base?: SummaryGroupData;
}

function calculateTestGroupData(data: TestGroupData, originData: TestGroupData): SummaryGroupData | undefined {
    if (!data) {
        return undefined;
    }

    if (!originData) {
        originData = [];
    }

    let phaseListValue: SummaryGroupPhaseData[] = [];
    if (data.length > 0) {
        let result = Object.keys(data[0].phaseList).map(key => {
            const values = data.map(item => item.phaseList[key]);
            return { [key]: values };
        });
        
        phaseListValue = result.map((item) => {
            return {
                name: Object.keys(item)[0],
                value: {
                    ...calculateMetricsStatData(Object.values(item)[0].map(Number)),
                    abnormalData: []
                }
            }
        });
    }
    
    return {
        fp: {
            ...calculateMetricsStatData(data.map(e => e.FP)),
            abnormalData: originData.filter(e => {
                return !e.canUseToAnalyze;
            }).map(e => e.FP).filter((x): x is number => x !== null)
        },
        ffp: {
            ...calculateMetricsStatData(data.map(e => e.FFP)),
            abnormalData: originData.filter(e => {
                return !e.canUseToAnalyze;
            }).map(e => e.FFP).filter((x): x is number => x !== null)
        },
        phaseList: phaseListValue
    }
}

function calculateMetricsStatData(data: Array<number | null>): MetricsStatData {
    const newData = data.filter((x): x is number => x !== null);
    const count = newData.length;
    const avg = newData.reduce((acc, cur) => acc + cur, 0) / count;
    const cv = Math.sqrt(newData.reduce((acc, cur) => acc + Math.pow(cur - avg, 2), 0) / count) / avg;

    return {
        avg: avg,
        cv: cv,
        count: count,
        data: newData
    }
}

function calculateSummaryDataInner(data: TestData, selectedMap: Map<TestRoundData, boolean>): SummaryData {
    return {
        test: calculateTestGroupData(data?.test?.filter(e => selectedMap.get(e)), data?.test),
        base: calculateTestGroupData(data?.base?.filter(e => selectedMap.get(e)), data?.base),
    }
}

/********************** UI 展示 *****************************/

interface TestResultTableRowData {
    data: SummaryGroupData;
    fpCompareData?: number;
    ffpCompareData?: number;
    existCompareColumn: boolean;
    group: string;
    existAbnormalColumn: boolean;
    compareData?: number;
}

interface ResultTableData extends MetricsStatDataToShow {
    group: string;
    name: string;
    existCompareColumn: boolean;
    compareData?: number;
    existAbnormalColumn: boolean;
}

function formatNumberWithTwoDecimalPlaces(number: Number) {
    const formattedNumber = Number(number).toFixed(2);
    // 去掉末尾可能出现的".00"或".0"
    return parseFloat(formattedNumber);
}

function TestResultTableData({ data }: { data: ResultTableData }) {
    console.log('data =', data, data.avg);
    return (
        <>
            <tr>
                <td>{data.group}</td>
                <td>{data.name}</td>
                <td>{data.count}</td>
                <td>{toPercent(data.cv)}</td>
                <td>{formatNumberWithTwoDecimalPlaces(data.avg)}</td>
                {data.existCompareColumn ? <td>{data.compareData !== undefined ? toPercent(data.compareData) : '-'}</td> : null}
                <td>{data.data?.map(e => formatNumberWithTwoDecimalPlaces(e))?.join(',')}</td>
                {data.existAbnormalColumn && <td>{data.abnormalData?.map(e => formatNumberWithTwoDecimalPlaces(e))?.join(',')}</td>}
            </tr>
        </>
    )
}

function TestResultTableRow({ data, group, existCompareColumn, existAbnormalColumn, fpCompareData, ffpCompareData }: TestResultTableRowData) {
    return (
        <>
            <TestResultTableData data={{
                ...data.fp,
                group,
                name: 'FP',
                existCompareColumn,
                existAbnormalColumn,
                compareData: fpCompareData
            }} />
            <TestResultTableData data={{
                ...data.ffp,
                group,
                name: 'FFP',
                existCompareColumn,
                existAbnormalColumn,
                compareData: ffpCompareData
            }} />
            {data.phaseList.map((phase) => {
                return <TestResultTableData data={{
                    ...phase.value,
                    group,
                    name: phase.name,
                    existCompareColumn,
                    existAbnormalColumn,
                    compareData: ffpCompareData
                }} />
            })}
            
        </>
    )
}

function removeFFP(testData: TestData, cv_threshold: number, setTestRoundSelectedBatch: (roundDataArray: TestRoundData[], selected: boolean, clear?: boolean) => void) {
    const selectDataList: TestRoundData[] = []
    for (let groupData of [testData.base, testData.test]) {
        if (!groupData) {
            continue
        }
        let isAllFailed = groupData.every(data => !data.success)
        let data = groupData.slice(1).filter(data => (isAllFailed || data.success) && data.FFP).map(e => e.FFP).filter((e): e is number => e != null)
        if (data.length === 0) {
            continue
        }
        // 剔除变异系数过大的数据
        const metricsStatData = calculateMetricsStatData(data)
        let currentCV = metricsStatData.cv
        while (currentCV > cv_threshold) {
            // 剔除一个最大值和一个最小值求看看哪个影响的值低
            const maxValue = max(data)
            const minValue = min(data)
            if (!maxValue || !minValue) {
                break
            }
            const cvRemovedMaxValue = calculateMetricsStatData(data.filter(e => e !== maxValue)).cv
            const cvRemovedMinValue = calculateMetricsStatData(data.filter(e => e !== minValue)).cv
            let toRemoveValue: number | undefined;
            if (cvRemovedMaxValue < cvRemovedMinValue) {
                toRemoveValue = maxValue
                currentCV = cvRemovedMaxValue
            } else {
                toRemoveValue = minValue
                currentCV = cvRemovedMinValue
            }
            data = data.filter(e => e !== toRemoveValue)
        }
        selectDataList.push(...groupData.filter(e => e.FFP && data.includes(e.FFP)))
    }
    setTestRoundSelectedBatch(selectDataList, true, true)
}

function SelectorPanel({ testData }: { testData: TestData }) {
    const { setTestRoundSelectedBatch } = SelectedRoundContext.useContainer();
    return (
        <div className='SelectorPanel'>
            <Button onClick={() => removeFFP(testData, 0.05, setTestRoundSelectedBatch)}>将FFP变异系数剔除到5%以下</Button>
            <Button onClick={() => setTestRoundSelectedBatch([...(testData.base ? testData.base.slice(1): []), ...(testData.test ? testData.test.slice(1) : [])], true)}>全选</Button>
        </div>
    )
}

export function Summary() {
    const { testData } = TestDataContext.useContainer();
    const { selectedRoundMap } = SelectedRoundContext.useContainer();
    const [summaryData, setSummaryData] = useState<SummaryData>({});

    useEffect(() => {
        setSummaryData(calculateSummaryDataInner(testData, selectedRoundMap));
    }, [testData, selectedRoundMap])

    if (!summaryData) {
        return null;
    }

    const data = summaryData;
    let baseGroupData = data.base;
    let testGroupData = data.test;
    let rows;
    let existAbnormalColumn = false
    let existAbnormalBaseFP = baseGroupData && baseGroupData.fp.abnormalData.length > 0;

    let existAbnormalTestFP = testGroupData && testGroupData.fp.abnormalData.length > 0;

    if (existAbnormalBaseFP || existAbnormalTestFP) {
        existAbnormalColumn = true;
    }
    let existCompareColumn = false;
    if (baseGroupData && testGroupData) {
        existCompareColumn = true;
        let fpCompareData = testGroupData.fp.avg && baseGroupData.fp.avg ? (testGroupData.fp.avg - baseGroupData.fp.avg) / baseGroupData.fp.avg : NaN;
        let ffpCompareData = testGroupData.ffp.avg && baseGroupData.ffp.avg ? (testGroupData.ffp.avg - baseGroupData.ffp.avg) / baseGroupData.ffp.avg : NaN;
        rows = (<>
            <TestResultTableRow group='对照组' data={baseGroupData} existCompareColumn={existCompareColumn} existAbnormalColumn={existAbnormalColumn} />
            <TestResultTableRow group='实验组' data={testGroupData} existCompareColumn={existCompareColumn} existAbnormalColumn={existAbnormalColumn} fpCompareData={fpCompareData} ffpCompareData={ffpCompareData} />
        </>
        )
    } else if (testGroupData) {
        rows = (
            <TestResultTableRow group='实验组' data={testGroupData} existCompareColumn={false} existAbnormalColumn={existAbnormalColumn} />
        )
    } else {
        // TODO 展示错误信息
        rows = null
    }
    return (
        <BigPanel title='数据汇总'>
            <table>
                <caption>
                    实验数据汇总
                    <SelectorPanel testData={testData} />
                </caption>
                <thead>
                    <tr>
                        <th>分组</th>
                        <th>指标</th>
                        <th>样本数</th>
                        <th>变异系数</th>
                        <th>平均值</th>
                        {existCompareColumn && <th>实验组数据对比</th>}
                        <th>详细数据</th>
                        {existAbnormalColumn && <th>异常数据</th>}
                    </tr>
                </thead>
                <tbody>
                    {rows}
                </tbody>
            </table>
        </BigPanel>
    )
}
