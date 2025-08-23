import './WarningBanner.scss';
import { ParamsContext } from '../context/ParamsContext';

function is32Apk(url: string | undefined): boolean {
    return !!url && url.endsWith('aarch32.apk')
}

export function WarningBanner() {
    const { paramsData } = ParamsContext.useContainer();

    let warning = undefined;
    if (is32Apk(paramsData.base_package_url) || is32Apk(paramsData.test_package_url)) {
        warning = "警告：本次测试中使用了32位Apk包，32位Apk包比64位Apk包性能慢得多！！！"
    }
    return (
        <p className='warning-banner'>{warning}</p>
    )
}
