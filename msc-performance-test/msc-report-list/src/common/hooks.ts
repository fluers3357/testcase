import { useRef, useEffect, DependencyList } from "react";

/********************************************
 * 
 * 使用 React Hooks 模拟Component的周期
 * 参考：https://zhuanlan.zhihu.com/p/368107574
 * 
 ********************************************/

/**
 * componentDidUpdate
 * #1 组件render之后 渲染到真实dom之前执行。
 * #2 组件初初始化时不执行
 */
export function useDidUpdate(fn: Function, deps: DependencyList = []) {
    const ref = useRef(true);
    useEffect(() => {
        if (ref.current) {
            ref.current = false;
        } else {
            fn();
        }
    }, deps);
}

/**
 * componentDidMount
 * @param fn 
 */
export function useDidMount(fn: Function) {
    useEffect(() => {
        fn();
    }, [])
}

/**
 * componentWillUnMount
 * @param fn 
 */
export function useWillUnMount(fn: Function) {
    useEffect(() => {
        return () => {
            fn();
        };
    });
}