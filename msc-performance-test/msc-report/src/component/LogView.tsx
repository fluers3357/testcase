import { Checkbox, Input } from '@ss/mtd-react';
import { ReactNode, useEffect, useState } from 'react';
import { getFileData } from '../common/api';
import { useDidUpdate } from '../common/hooks';
import './LogView.scss';
import { showInfoDialog } from './modal';

export enum LogLevel {
    DEBUG = 'debug',
    INFO = 'info',
    WARN = 'warn',
    ERROR = 'error',
}

export const LOG_LEVEL_VALUES = [LogLevel.ERROR, LogLevel.WARN, LogLevel.INFO, LogLevel.DEBUG];

export interface DetailLog {
    log: string;
    level: LogLevel;
}

export interface TextSpan {
    start: number;
    end: number;
}

export interface DisplayDetailLog extends DetailLog {
    highlights: TextSpan[];
}

function getLogClass(log: DetailLog) {
    return 'log-' + log.level;
}

export interface LogLevelPattern {
    debug: RegExp;
    info: RegExp;
    warn: RegExp;
    error: RegExp;
}

export interface LogViewProps {
    logText: string | undefined | string[];
    logLevelPattern?: {
        debug?: RegExp;
        info?: RegExp;
        warn?: RegExp;
        error?: RegExp;
    };
}

const DEFAULT_LOG_LEVEL_PATTERN: LogLevelPattern = {
    debug: /\b(debug)\b| D |MSC-D-/i,
    info: /\b(info|log)\b| I |MSC-I-/i,
    warn: /\b(warn|warni|warning)\b| W |MSC-W-/i,
    error: /\b(FATAL|error)\b| E |MSC-E-/i,
}

function classifyLog(logText: string | undefined | string[], logLevelPattern: LogLevelPattern): DetailLog[] {
    let logs: string[];
    if (!logText) {
        logs = [];
    } else if (logText instanceof Array) {
        logs = logText;
    } else {
        logs = logText.split('\n')
    }
    const detailLogs: DetailLog[] = [];
    let lastLevel = undefined;
    for (const log of logs) {
        if (!log) {
            continue;
        }
        let logLevel;
        for (const level of LOG_LEVEL_VALUES) {
            if (log.match(logLevelPattern[level])) {
                lastLevel = logLevel = level;
            }
        }
        // 没有任何匹配
        if (!logLevel) {
            logLevel = lastLevel ?? LogLevel.INFO
        }
        detailLogs.push({ log: log, level: logLevel });
    }
    return detailLogs;
}

function filterLogs(detailLogs: DetailLog[], levelFilterGroup: string[], logLevelPattern: LogLevelPattern, keywordFilter: string | undefined, usePatternKeywordFilter: boolean) {
    let displayLogs: DisplayDetailLog[] = detailLogs.map(log => ({ ...log, highlights: [] }));
    if (levelFilterGroup.length < 4) {
        // 不全在
        displayLogs = displayLogs.filter(displayLog => {
            if (levelFilterGroup.includes(displayLog.level)) {
                return true;
            }
            return false;
        })
    }
    if (keywordFilter) {
        const keywordFilterPattern = usePatternKeywordFilter ? new RegExp(keywordFilter, 'ig') : undefined;
        displayLogs.forEach(displayLog => {
            if (keywordFilterPattern != null) {
                let matcher;
                while ((matcher = keywordFilterPattern.exec(displayLog.log))) {
                    displayLog.highlights.push({ start: matcher.index, end: matcher.index + matcher[0].length })
                }
            } else {
                const lowerLog = displayLog.log.toLowerCase();
                const lowerKeyWord = keywordFilter.toLowerCase();

                let start = lowerLog.indexOf(lowerKeyWord)
                while (start >= 0) {
                    let end = start + lowerKeyWord.length
                    displayLog.highlights.push({ start: start, end: end })
                    start = lowerLog.indexOf(lowerKeyWord, end)
                }
            }
        });
        displayLogs = displayLogs.filter(log => log.highlights.length > 0)
    }
    return displayLogs;
}

export function LogView({ logText, logLevelPattern }: LogViewProps) {
    const mergedLogLevelPattern = {
        ...DEFAULT_LOG_LEVEL_PATTERN,
        ...logLevelPattern,
    }

    const [levelFilterGroup, setLevelFilterGroup] = useState<string[]>(LOG_LEVEL_VALUES);
    const [keywordFilter, setKeywordFilter] = useState<string | undefined>();
    const [usePatternKeywordFilter, setUsePatternKeywordFilter] = useState(false);
    const [detailLogs, setDetailLogs] = useState<DetailLog[]>(() => {
        return classifyLog(logText, mergedLogLevelPattern)
    })
    useDidUpdate(() => {
        setDetailLogs(classifyLog(logText, mergedLogLevelPattern))
    }, [logText])

    const [displayLogs, setDisplayLogs] = useState<DisplayDetailLog[]>(() => {
        return filterLogs(detailLogs, levelFilterGroup, mergedLogLevelPattern, keywordFilter, usePatternKeywordFilter)
    })
    useDidUpdate(() => {
        setDisplayLogs(filterLogs(detailLogs, levelFilterGroup, mergedLogLevelPattern, keywordFilter, usePatternKeywordFilter));
    }, [detailLogs, levelFilterGroup, logLevelPattern, keywordFilter, usePatternKeywordFilter])

    return (
        <div className='log-panel'>
            <div className='tool-bar'>
                {/* @ts-ignore */}
                <Checkbox.Group value={levelFilterGroup} onChange={value => setLevelFilterGroup(value)}>
                    {LOG_LEVEL_VALUES.map(e => (
                        <Checkbox value={e} key={e}>{e}</Checkbox>
                    ))}
                </Checkbox.Group>
                <Checkbox className='only-error-check-box' checked={levelFilterGroup.length === 1 && levelFilterGroup.includes(LogLevel.ERROR)} onChange={e => { setLevelFilterGroup(e.target.checked ? [LogLevel.ERROR] : LOG_LEVEL_VALUES) }}>只看Error</Checkbox>
                <Input
                    className='keyword-filter'
                    dispatchChange={['onPressEnter', 'onBlur']}
                    onChange={e => setKeywordFilter(e.target.value)}
                    placeholder="筛选日志"
                    style={{ width: 300 }}
                    clearable={true}
                />
                <Checkbox checked={usePatternKeywordFilter} onChange={e => setUsePatternKeywordFilter(e.target.checked)}>正则</Checkbox>
            </div>
            <div className="log-box">
                {displayLogs.map((displayLog, i) => (
                    <HighlightDetailLog key={i} displayLog={displayLog} />
                ))}
            </div>
        </div>
    )
}

function HighlightDetailLog({ displayLog }: { displayLog: DisplayDetailLog }) {
    if (displayLog.highlights.length > 0) {
        const children: ReactNode[] = []
        function pushChild(start: number, end: number, highlight: boolean) {
            let child;
            if (end > start) {
                if (highlight) {
                    child = <span className="log-highlight-keyword">{displayLog.log.substring(start, end)}</span>
                } else {
                    child = displayLog.log.substring(start, end)
                }
                children.push(child)
            }
        }
        pushChild(0, displayLog.highlights[0].start, false)
        for (let i = 0; i < displayLog.highlights.length; i++) {
            const highlight = displayLog.highlights[i]
            pushChild(highlight.start, highlight.end, true)
            if (i + 1 < displayLog.highlights.length) {
                pushChild(highlight.end, displayLog.highlights[i + 1].start, false)
            } else {
                pushChild(highlight.end, displayLog.log.length, false)
            }
        }
        return (<pre className={getLogClass(displayLog)}>{children}</pre>)
    }
    return (
        <pre className={getLogClass(displayLog)}>{displayLog.log}</pre>
    )
}


function LogViewDialog({ logFilePath }: { logFilePath: string }) {
    const [logText, setLogText] = useState<string | undefined>(undefined)

    useEffect(() => {
        getFileData(logFilePath)
            .then(text => setLogText(text));
    }, [logFilePath])

    if (!logText) {
        return (<div>
            加载中...
        </div>)
    }
    return (
        <LogView logText={logText} />
    )
}

export function showLogDialog(logFilePath: string, title: string = '日志') {
    showInfoDialog({
        className: "log-dialog",
        title: title,
        message: <LogViewDialog logFilePath={logFilePath} />,
    })
}
