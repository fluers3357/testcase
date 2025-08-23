import { useEffect, useState } from "react"
import { createContainer } from "unstated-next"
import { getJsonFileData } from "../common/api";

/**
 * 错误详情
 */
export interface ErrorDetail {
    type: string;
    message: string;
    stack: string[];
}

/**
 * 每一次测试的数据
 */
export interface TestRoundData {
    FP: number | null;
    FFP: number | null;
    phaseList: { [key: string]: string };
    logcat_path: string;
    screen_shot_path: string;
    trace_path: string;
    perfettoTraceFile: string;
    viewInfoFile?: string;
    androidTraceFile?: string;
    log_path: string;
    success: boolean;
    error_detail?: ErrorDetail;
    scene?: string;
    canUseToAnalyze: boolean;
    performanceDataZip?: string;
}

/**
 * 每一组的数据，现在有实现组和对照组
 */
export type TestGroupData = TestRoundData[] | undefined;

/**
 * 所有测试数据的集合
 */
export interface TestData {
    test?: TestGroupData;
    base?: TestGroupData;
}


async function getTestDetailData(): Promise<TestRoundData[] | undefined> {
    return getJsonFileData('./result_test.json');
}

async function getBaseDetailData(): Promise<TestRoundData[] | undefined> {
    return getJsonFileData('./result_base.json');
}

/**
 * 所有的测试数据
 */
export const TestDataContext = createContainer(() => {
    const [testData, setTestData] = useState<TestData>({});

    // 从文件中获取测试数据
    useEffect(() => {
        getTestDetailData().then(data => setTestData(preTestData => ({
            ...preTestData,
            test: data
        })));
        getBaseDetailData().then(data => setTestData(preTestData => ({
            ...preTestData,
            base: data
        })));
        console.log('拉取数据完成')
    }, [])

    return { testData }
})
