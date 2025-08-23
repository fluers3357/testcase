export const IS_DEV = process.env.NODE_ENV === 'development';


export function getTaskId() {
    return window.location.pathname?.match(/(\d+)\/artifact/)?.at(1)
}
