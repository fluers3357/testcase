import { showErrorDialog } from "../component/modal";


export async function fetchAndOpenTracePage(traceUrl: string) {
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


export async function openFile(fileUrl: string) {
    // 在新标签页中打开该URL
    // window.open(fileUrl, '_blank');
    const response = await fetch(fileUrl);
    const text = await response.text();
    const newTab = window.open();
    if (newTab == null) {
        alert('打开失败');
    } else {
        // 创建一个pre元素用于显示文本内容
        const preElement = newTab.document.createElement('pre');
        preElement.textContent = text;
        
        // 将元素添加到新窗口的文档主体中
        newTab.document.body.appendChild(preElement);
        newTab.document.title = fileUrl
    }
}

export function openTrace(arrayBuffer: ArrayBuffer, traceUrl: string) {
    const ORIGIN = 'https://ui.perfetto.dev';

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