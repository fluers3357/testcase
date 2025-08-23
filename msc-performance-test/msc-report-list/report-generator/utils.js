console.debug = () => {

}

const mergeArrays = (...strArrys) =>{
    if (!strArrys) {
        return [];
    }
    // 递归出口
    if (strArrys.length < 2) {
        return strArrys[0] ? strArrys[0] : [];
    }
    // 递归调用
    return mergeArrays(mergeStrArray(strArrys.pop(), strArrys.pop()), ...strArrys);
}

const mergeStrArray = (strArry1, strArry2)=>{
    if (strArry2.length > strArry1.length) {
        // 保证strArry1比strArry2长
        let strT = strArry2;
        strArry2 = strArry1;
        strArry1 = strT;
    }
    for (let i = 0; i < strArry1.length; i++) {
        if (strArry2[i] === undefined) {
            break;
        }
        // 如果对应位置str1元素与str2元素不相同且str1数组中没有这个元素，则在该位置添加str2元素
        if (strArry1[i] !== strArry2[i]) {
            let j = 0;
            for (j; j < strArry1.length; j++) {
                if (strArry1[j] === strArry2[i]) {
                    break;
                }
            }
            if (j >= strArry1.length) {
                strArry1.splice(i, 0, strArry2[i]);
            }
        }
    }
    return strArry1;
}

const transPose = (array)=> {
    let result = []
    for (let i = 0; i < array[0].length; i++) {
        let row = []
        for (let j = 0; j < array.length; j++) {
            row.push(array[j][i])
        }
        result.push(row)
    }
    return result
}

const avg = (data)=> {
    const res = data.reduce((acc, x) => acc + x, 0) / data.length;
    return isNaN(res)?'':res;
}

const sigma = (data)=>{
    const avgValue = avg(data); 
    const res = data.reduce((acc, x) => acc + Math.abs(x - avgValue), 0) / data.length;
    return isNaN(res)?'':res.toFixed(2);
}

const variance = (data)=> {
    const avgValue = avg(data); 
    const res = Math.sqrt(data.reduce((acc, x) => acc + Math.pow(x - avgValue, 2), 0) / data.length) / avgValue;
    return isNaN(res)?'':(res * 100).toFixed(2) + "%";
}


const deepClone = (origin, target)=>{
    var target = target || {},
    toStr = Object.prototype.toString,
    arrStr = "[object Array]";
    for(var prop in origin){
        if(origin.hasOwnProperty(prop)){
            if(origin[prop] !== "null" && typeof(origin[prop]) == "object"){
                target[prop] = (toStr.call(origin[prop]) == arrStr) ? [] : {};                    
                deepClone(origin[prop],target[prop]);
        　　} else{
            　　target[prop] = origin[prop]
        　　}
        }
    }
}        

export {mergeArrays, transPose, avg, sigma, variance, deepClone};