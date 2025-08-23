export function toScrollHitchRatio(num: number) {
    return num + 'ms/s';
}

export function toPercent(num: number, fixCount=2) {
    return Number(num * 100).toFixed(fixCount) + '%';
}