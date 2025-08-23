import { Modal } from "@ss/mtd-react";
import { Config, Confirm } from "@ss/mtd-react/types/Modal";


export function showInfoDialog(config?: Config): Confirm {
    return Modal.info({
        okText: '关闭',
        okBtnProps: { type: 'primary' },
        ...config,
        style:{
            ...config?.style,
        },
    });
}


export function showErrorDialog(config?: Config): Confirm {
    return Modal.error({
        okText: '关闭',
        okBtnProps: { type: 'primary' },
        ...config,
        style:{
            ...config?.style,
        },
    });
}
