import { useState } from "react";
import { createContainer } from "unstated-next";

export const UseSecondUnitContext = createContainer(() => {
    const [useSecondUnit, setUseSecondUnit] = useState<boolean>(true);
    return { useSecondUnit, setUseSecondUnit }
})

export function UnitView({ valueInMs, showUnit = true }: { valueInMs: number | null, showUnit?: boolean }) {
    const { useSecondUnit, setUseSecondUnit } = UseSecondUnitContext.useContainer();
    if (valueInMs == null) {
        return null;
    }
    let valueString;
    if (useSecondUnit) {
        valueString = (valueInMs / 1000).toFixed(2)
    } else {
        valueString = valueInMs.toFixed(0)
    }
    return <div onDoubleClick={() => setUseSecondUnit(!useSecondUnit)}>{valueString + (showUnit ? (useSecondUnit ? 's' : 'ms') : '')}</div>
}

export function UnitText({ valueInMs, showUnit = true }: { valueInMs: number | null, showUnit?: boolean }) {
    const { useSecondUnit } = UseSecondUnitContext.useContainer();
    if (valueInMs == null) {
        return null;
    }
    let valueString;
    if (useSecondUnit) {
        valueString = (valueInMs / 1000).toFixed(2)
    } else {
        valueString = valueInMs.toString()
    }
    return valueString + (showUnit ? (useSecondUnit ? 's' : 'ms') : '')
}
