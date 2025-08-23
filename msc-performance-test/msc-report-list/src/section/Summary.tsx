import { BigPanel } from '../component/Panel';
import { toPercent, toScrollHitchRatio } from '../common/format';
import './Summary.scss';
import { useEffect, useState } from 'react';
import { getJsonFileData } from '../common/api';
import { ImageGallery } from './ImageGallery';

interface MetricsData {
    avg_scrollHitchRatio: number;
    avg_fps: number;
    avg_minFPS: number;
    detailRatios: number[];
    detailFPS: number[];
    detailMinFPS: number[];
}

interface MetricsFileData {
    scrollHitchRatio: number;
    fps: number;
    minFPS: number;
    avg_scrollHitchRatio: number;
    avg_fps: number;
    avg_minFPS: number;
    [key: string]: number | string;
}

interface SummaryData {
    test?: MetricsData;
    base?: MetricsData;
}

interface MetricRow {
    name: string;
    value: number;
    details: number[];
    format: (value: number) => string;
    cv: number;
}

function formatNumber(value: number | undefined): string {
    if (value === undefined) return '-';
    return value.toFixed(2);
}

function calculateCV(values: number[], avg: number): number {
    if (values.length === 0 || avg === 0) return 0;
    
    const sumSquaredDiff = values.reduce((acc, cur) => {
        return acc + Math.pow(cur - avg, 2);
    }, 0);
    
    return Math.sqrt(sumSquaredDiff / values.length) / avg;
}

function TestResultTableRow({ group, metrics }: { 
    group: string;
    metrics: MetricRow[];
}) {
    return (
        <>
            {metrics.map((metric, index) => (
                <tr key={index}>
                    {index === 0 ? <td rowSpan={metrics.length}>{group}</td> : null}
                    <td>{metric.name}</td>
                    <td>{metric.format(metric.value)}</td>
                    <td>{toPercent(metric.cv)}</td>
                    <td>{metric.details.map(v => metric.format(v)).join(', ')}</td>
                </tr>
            ))}
        </>
    );
}

function calculateAverage(values: number[]): number {
    if (values.length === 0) return 0;
    return values.reduce((sum, val) => sum + val, 0) / values.length;
}

export function Summary() {
    const [summaryData, setSummaryData] = useState<SummaryData>({});

    useEffect(() => {
        const loadMetricsData = async () => {
            const newSummaryData: SummaryData = {};

            // 处理基准组数据
            try {
                const baseMetrics = await getJsonFileData<MetricsFileData[]>('./metrics_result_base.json');
                if (baseMetrics && baseMetrics.length > 0) {
                    const baseDetails = baseMetrics;
                    
                    // 重新计算平均值，而不是直接使用最后一个元素
                    newSummaryData.base = {
                        avg_scrollHitchRatio: calculateAverage(baseDetails.map(d => d.scrollHitchRatio || 0)),
                        avg_fps: calculateAverage(baseDetails.map(d => d.fps || 0)),
                        avg_minFPS: calculateAverage(baseDetails.map(d => d.minFPS || 0)),
                        detailRatios: baseDetails.map(d => d.scrollHitchRatio || 0),
                        detailFPS: baseDetails.map(d => d.fps || 0),
                        detailMinFPS: baseDetails.map(d => d.minFPS || 0)
                    };

                }
            } catch (error) {
                console.error('Error loading base metrics:', error);
            }

            // 处理测试组数据
            try {
                const testMetrics = await getJsonFileData<MetricsFileData[]>('./metrics_result_test.json');
                if (testMetrics) {
                    // 使用所有数据，不再排除最后一个
                    const testDetails = testMetrics;
                    
                    newSummaryData.test = {
                        // 使用所有round的数据计算平均值
                        avg_scrollHitchRatio: calculateAverage(testDetails.map(d => d.scrollHitchRatio)),
                        avg_fps: calculateAverage(testDetails.map(d => d.fps)),
                        avg_minFPS: calculateAverage(testDetails.map(d => d.minFPS)),
                        // 保存所有round的详细数据
                        detailRatios: testDetails.map(d => d.scrollHitchRatio),
                        detailFPS: testDetails.map(d => d.fps),
                        detailMinFPS: testDetails.map(d => d.minFPS)
                    };
                }
            } catch (error) {
                console.log('No test metrics data available');
            }

            setSummaryData(newSummaryData);
        };

        loadMetricsData();
    }, []);

    const getMetricRows = (data: MetricsData): MetricRow[] => [
        {
            name: '滑动掉帧率',
            value: data.avg_scrollHitchRatio,
            details: data.detailRatios,
            format: toScrollHitchRatio,
            cv: calculateCV(data.detailRatios, data.avg_scrollHitchRatio)
        },
        {
            name: 'FPS',
            value: data.avg_fps,
            details: data.detailFPS,
            format: formatNumber,
            cv: calculateCV(data.detailFPS, data.avg_fps)
        },
        {
            name: '最小FPS',
            value: data.avg_minFPS,
            details: data.detailMinFPS,
            format: formatNumber,
            cv: calculateCV(data.detailMinFPS, data.avg_minFPS)
        }
    ];

    if (!summaryData.base && !summaryData.test) {
        return (
            <BigPanel title='数据汇总'>
                <div>加载数据中...</div>
            </BigPanel>
        );
    }

    return (
        <BigPanel title='数据汇总'>
            {/* <div className="image-galleries">
                <h3>对照组截图</h3>
                <ImageGallery group="base" round={1} />
                <ImageGallery group="base" round={2} />
                
                <h3>实验组截图</h3>
                <ImageGallery group="test" round={1} />
                <ImageGallery group="test" round={2} />
            </div> */}

            <table>
                <caption>性能指标统计</caption>
                <thead>
                    <tr>
                        <th>分组</th>
                        <th>指标</th>
                        <th>平均值</th>
                        <th>变异系数</th>
                        <th>详细数据</th>
                    </tr>
                </thead>
                <tbody>
                    {summaryData.base && (
                        <TestResultTableRow 
                            group="对照组"
                            metrics={getMetricRows(summaryData.base)}
                        />
                    )}
                    {summaryData.test && (
                        <TestResultTableRow 
                            group="实验组"
                            metrics={getMetricRows(summaryData.test)}
                        />
                    )}
                </tbody>
            </table>
        </BigPanel>
    );
}
