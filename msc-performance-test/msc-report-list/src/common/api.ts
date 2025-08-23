import { getResourceUrl } from "./resource";

export async function getFileData(relativePath: string): Promise<string | undefined> {
    if (!relativePath) {
        return undefined;
    }
    const url = getResourceUrl(relativePath);
    if (!url) {
        return undefined;
    }
    return (await fetch(url)).text();
}

export async function getJsonFileData<Data>(relativePath: string): Promise<Data | undefined> {
    const text = await getFileData(relativePath);
    if (!text) {
        return undefined;
    }
    return JSON.parse(text);
}
