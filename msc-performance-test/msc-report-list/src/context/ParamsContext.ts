import { useEffect, useState } from "react"
import { createContainer } from "unstated-next"
import { getJsonFileData } from "../common/api";

export interface ParamsData {
    device_info?: string;
    count?: number;
    base_msc_bundle_url?: string;
    test_msc_bundle_url?: string;
    base_package_url?: string;
    test_package_url?: string;
    branch?: string;
    case_desc?: string;
    description?: string;
    report_url?: string;
    upload_url?: string;
    list_action_config?: [string, string, number, number][];
    list_time_dic?: {[key: string]: number};
}

async function getParamsData(): Promise<ParamsData | undefined> {
    return getJsonFileData('./params.json');
}

export const ParamsContext = createContainer(() => {
    const [paramsData, setParamsData] = useState<ParamsData>({});

    // 从文件中获取测试数据
    useEffect(() => {
        getParamsData().then(data => setParamsData(preTestData => ({
            ...data
        })));
    }, [])
    
    return { paramsData }
})