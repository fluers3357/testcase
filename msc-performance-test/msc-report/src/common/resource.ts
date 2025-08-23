import { IS_DEV } from "./env";

export function getResourceUrl(relativePath: string | undefined | null) {
    if (!relativePath) {
        return undefined;
    }
    if (relativePath.startsWith('./')) {
        relativePath = relativePath.substring(2)
    }
    let url;
    if (IS_DEV) {
        url = `/mockResult/${relativePath}`
    } else {
        url = relativePath
    }
    return url;
}
