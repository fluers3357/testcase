import { message } from "@ss/mtd-react";
import { useState } from "react"
import { createContainer } from "unstated-next"
import { useDidUpdate } from "../common/hooks";
import { TestDataContext, TestRoundData } from "./TestDataContext";

/**
 * 测试用例的勾选状态
 */
export const SelectedRoundContext = createContainer(() => {
    const { testData } = TestDataContext.useContainer();
    const [selectedRoundMap, setSelectedRoundMap] = useState<Map<TestRoundData, boolean>>(new Map());

    useDidUpdate(() => {
        console.log('SelectedRoundContext: 测试数据更新了, testData: ', testData)
        selectedRoundMap.clear();
        // 设置选中的TestData为成功的，且删掉第一条数据
        testData?.test?.filter(e => e.success && e.canUseToAnalyze)?.forEach(e => {
            selectedRoundMap.set(e, true);
        })
        testData?.base?.filter(e => e.success && e.canUseToAnalyze)?.forEach(e => {
            selectedRoundMap.set(e, true);
        })
        updateSelectedTestData()
    }, [testData])

    function setTestRoundSelected(roundData: TestRoundData, selected: boolean) {
        selectedRoundMap.set(roundData, selected)
        message.info({ message: '汇总数据更新了！' });
        updateSelectedTestData()
    }

    function setTestRoundSelectedBatch(roundDataArray: TestRoundData[], selected: boolean, clear=false) {
        if (clear) {
            selectedRoundMap.clear()
        }
        roundDataArray.forEach(roundData => selectedRoundMap.set(roundData, selected))
        message.info({ message: '汇总数据更新了！' });
        updateSelectedTestData()
    }

    function updateSelectedTestData() {
        const newMap = new Map<TestRoundData, boolean>()
        for (const [key, value] of selectedRoundMap) {
            newMap.set(key, value);
        }
        setSelectedRoundMap(newMap)
    }

    function isTestRoundSelected(roundData: TestRoundData) {
        return selectedRoundMap.get(roundData)
    }

    return { selectedRoundMap, setTestRoundSelected, isTestRoundSelected, setTestRoundSelectedBatch }
})
