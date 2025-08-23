import { getResourceUrl } from "../common/resource";
import { BigPanel } from "../component/Panel";
import './Detail.scss';
import { ErrorDetail, TestDataContext, TestGroupData, TestRoundData } from '../context/TestDataContext';
import { SelectedRoundContext } from "../context/SelectedRoundContext";
import { UnitView } from "../context/UnitContext";
import { Button, Collapse, Dropdown, Menu, message } from "@ss/mtd-react";
import { showErrorDialog, showInfoDialog } from "../component/modal";
import { showLogDialog } from "../component/LogView";
import { getJsonFileData } from '../common/api';
import React, { useState, useEffect } from 'react';


// 添加必要的类型定义
interface MetricsFileData {
    scrollHitchRatio: number;
    fps: number;
    minFPS: number;
    avg_scrollHitchRatio: number;
    avg_fps: number;
    avg_minFPS: number;
    [key: string]: number | string;
}

interface ImageInfo {
    path: string;
    name: string;
}

function RoundImage({ group, round }: { group: 'test' | 'base', round: number }) {
    const [images, setImages] = useState<ImageInfo[]>([]);
    const [loadedImages, setLoadedImages] = useState<Set<string>>(new Set());

    useEffect(() => {
        const adjustedRound = round + 1;
        const allImages: ImageInfo[] = [];
        
        const checkImageExists = async (path: string): Promise<boolean> => {
            try {
                const response = await fetch(path);
                return response.status === 200;
            } catch {
                return false;
            }
        };

        const loadImages = async () => {
            // 添加 setup.png
            const setupPath = getResourceUrl(`images/${group}_${adjustedRound}/setup.png`);
            if (setupPath && await checkImageExists(setupPath)) {
                allImages.push({
                    path: setupPath,
                    name: 'setup'
                });
            }

            // 添加 round-x-y.png 图片
            for (let i = 0; i < 10; i++) {
                let shouldBreakInnerLoop = false;
                for (let j = 0; j < 10 && !shouldBreakInnerLoop; j++) {
                    const roundPath = getResourceUrl(`images/${group}_${adjustedRound}/round-${i}-${j}.png`);
                    if (roundPath && await checkImageExists(roundPath)) {
                        allImages.push({
                            path: roundPath,
                            name: `使用第${i+1}种配置进行第${j+1}次滑动`
                        });
                    } else {
                        // 如果某个序号的图片不存在，就不再继续检查更大序号
                        shouldBreakInnerLoop = true;
                    }
                }
            }

            setImages(allImages);
        };

        loadImages();
    }, [group, round]);

    const handleImageError = (e: React.SyntheticEvent<HTMLImageElement>) => {
        // console.warn(`Failed to load image: ${e.currentTarget.src}`);
        const imgElement = e.currentTarget;
        imgElement.parentElement?.style.setProperty('display', 'none');
    };

    return (
        <div className="round-images-container">
            <div className="round-images-scroll" style={{ 
                display: 'flex', 
                overflowX: 'auto', 
                gap: '10px', 
                padding: '10px' 
            }}>
                {images.map((image, index) => (
                    <div key={index} className="image-item" style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center'
                    }}>
                        <img 
                            src={image.path}
                            alt={`Screenshot ${image.name}`}
                            className="round-image"
                            onError={handleImageError}
                            style={{ width: '200px' }}
                        />
                        <div style={{
                            marginTop: '5px',
                            fontSize: '12px',
                            color: '#666'
                        }}>
                            {image.name}.png
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}

async function fetchAndOpenTracePage(traceUrl: string) {
    try {
        const resp = await fetch(traceUrl);
        if (resp.status === 404) {
            showErrorDialog({
                title: "出错了",
                message: "没有找到Trace数据",
            })
            return;
        }
        // Error checcking is left as an exercise to the reader.
        const blob = await resp.blob();
        const arrayBuffer = await blob.arrayBuffer();
        openTrace(arrayBuffer, traceUrl);
    } catch (e: any) {
        showErrorDialog({
            title: "出错了",
            message: e.toString(),
        })
    }
}

function openTrace(arrayBuffer: ArrayBuffer, traceUrl: string) {
    const ORIGIN = 'https://ui.perfetto.dev';
    console.log('Received trace headers:', 
        'Size:', arrayBuffer.byteLength,
        'Magic:', new Uint8Array(arrayBuffer.slice(0, 4)));
    
    const win = window.open(ORIGIN);
    if (!win) {
        showErrorDialog({
            title: "弹窗被禁用了，加个白呗~"
        })
        return;
    }

    const timer = setInterval(() => win.postMessage('PING', ORIGIN), 50);

    const onMessageHandler = (evt: MessageEvent) => {
        if (evt.data !== 'PONG') {
            return;
        }

        // We got a PONG, the UI is ready.
        clearInterval(timer);
        window.removeEventListener('message', onMessageHandler);

        win.postMessage({
            perfetto: {
                buffer: arrayBuffer,
                title: traceUrl
            }
        }, ORIGIN);
    };
    window.addEventListener('message', onMessageHandler);
}

function SingleTestRound({ data, round, group, metrics, shouldShowSceneText = false }: { 
    data: TestRoundData, 
    round: number, 
    group: 'test' | 'base',
    metrics?: MetricsFileData,  // 添加 metrics 参数
    shouldShowSceneText?: boolean
}) {
    const { isTestRoundSelected, setTestRoundSelected } = SelectedRoundContext.useContainer();
    
    const getLogPath = () => {
        return `logs/${group}_${round}/container_time.log`;
    };

    const getNanoLogPath = () => {
        return `nanolog/${group}_${round}/run.log`;
    };

    const getTracePath = () => {
        const testPath = `trace/${group}_${round+1}/trace.json`;
        return getResourceUrl(testPath);
    };

    const getAndroidTracePath = () => {
        const testPath = `trace/${group}_${round+1}/trace.pbtrace`;
        return getResourceUrl(testPath);
    };

    const moreMenu = (
        /* @ts-ignore */
        <Menu inlineIndent={16}>
            <Menu.Item onClick={() => {
                const path = getTracePath();
                if (path) fetchAndOpenTracePage(path);
            }}>查看Trace（iOS）</Menu.Item>
            <Menu.Item onClick={() => {
                const path = getAndroidTracePath();
                if (path) fetchAndOpenTracePage(path);
            }}>查看Trace（Andorid）</Menu.Item>
            {/* {data.androidTraceFile && <Menu.Item onClick={() => data.androidTraceFile && fetchAndOpenTracePage(data.androidTraceFile!)}>查看Android Trace</Menu.Item>} */}
            <Menu.Item>
                <a style={{textDecoration: 'none', color: 'inherit'}} href={getTracePath()} download={getTracePath()}>下载Perfetto Trace</a>
            </Menu.Item>
        </Menu>
    );

    return (
        <div className="round-container">
            <div className='round-number'>{round+1}</div>
            <div className="round-check">
                {/* 暂时不支持选中计算数据 */}
                {/* <input type="checkbox" checked={isTestRoundSelected(data)} onChange={(e) => {
                    setTestRoundSelected(data, e.target.checked)
                }}></input> */}
            </div>
        
            <table className='round-data-panel'>
                <tbody>
                    {shouldShowSceneText && <tr className="round-data-container">
                        <td>测试场景</td>
                        <td>{data.scene}</td>
                    </tr>}
                    <tr className="round-data-container">
                        <td>滑动掉帧率</td>
                        <td>{metrics?.scrollHitchRatio ? metrics.scrollHitchRatio : '-'}ms/s</td>
                    </tr>
                    <tr className="round-data-container">
                        <td>FPS</td>
                        <td>{metrics?.fps || '-'}</td>
                    </tr>
                    <tr className="round-data-container">
                        <td>最小FPS</td>
                        <td>{metrics?.minFPS || '-'}</td>
                    </tr>
                    <tr className="round-data-container">
                        <td>LogCat日志</td>
                        <td>
                            <div className="link" onClick={() => showLogDialog(getLogPath())}>查看</div>
                        </td>
                    </tr>
                    <tr className="round-data-container">
                        <td>Nano日志</td>
                        <td>
                            <div className="link" onClick={() => showLogDialog(getNanoLogPath())}>查看</div>
                        </td>
                    </tr>
                    <tr className="round-data-container">
                        <td colSpan={2}>
                            <Dropdown content={moreMenu}>
                                <Button>更多操作</Button>
                            </Dropdown>
                        </td>
                    </tr>
                </tbody>
            </table>
            <RoundImage group={group} round={round} />
        </div>
    );
}

function SingleTestRoundList({ data, group, metricsData }: { 
    data: TestGroupData,
    group: 'test' | 'base',
    metricsData?: MetricsFileData[]  // 添加 metricsData 参数
}) {
    return (
        <div className="test-round-list">
            {data?.map((e, i) => (
                <SingleTestRound 
                    key={i} 
                    data={e} 
                    round={i} 
                    group={group}
                    shouldShowSceneText={false}
                    metrics={metricsData?.[i]}  // 传递对应轮次的 metrics 数据
                />
            ))}
        </div>
    )
}

export function DetailPanel() {
    const { testData } = TestDataContext.useContainer();
    const [metricsData, setMetricsData] = useState<{
        base?: MetricsFileData[],
        test?: MetricsFileData[]
    }>({});

    useEffect(() => {
        const loadMetricsData = async () => {
            try {
                // 分别加载两个文件的数据
                let baseMetrics: MetricsFileData[] | undefined;
                let testMetrics: MetricsFileData[] | undefined;

                try {
                    baseMetrics = await getJsonFileData<MetricsFileData[]>('./metrics_result_base.json');
                } catch (error) {
                    console.log('No base metrics data available');
                }

                try {
                    testMetrics = await getJsonFileData<MetricsFileData[]>('./metrics_result_test.json');
                } catch (error) {
                    console.log('No test metrics data available');
                }

                // 更新状态，即使只有一个文件存在
                setMetricsData({
                    base: baseMetrics,
                    test: testMetrics
                });
            } catch (error) {
                console.error('Failed to load metrics data:', error);
            }
        };

        loadMetricsData();
    }, []);

    return (
        <BigPanel title="详细数据">
            {/* @ts-ignore */}
            <Collapse className="detail-collapse" defaultValue={['test', 'base']}>
                <Collapse.Item title={'实验组数据'} code='test' >
                    <SingleTestRoundList 
                        data={testData?.test} 
                        group="test"
                        metricsData={metricsData.test}
                    />
                </Collapse.Item>
                <Collapse.Item title={'对照组数据'} code='base' >
                    <SingleTestRoundList 
                        data={testData?.base} 
                        group="base"
                        metricsData={metricsData.base}
                    />
                </Collapse.Item>
            </Collapse>
        </BigPanel>
    )
} 