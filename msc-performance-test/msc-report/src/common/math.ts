
export function max(data: number[]) {
    if (!data || data.length <= 1) {
        return undefined
    }
    return data.reduce((pv, cv, ci) => cv > pv ? cv : pv, Number.MIN_VALUE)
}

export function min(data: number[]) {
    if (!data || data.length <= 1) {
        return undefined
    }
    return data.reduce((pv, cv, ci) => cv > pv ? pv : cv, Number.MAX_VALUE)
}

