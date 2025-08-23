import json
import os

def loadJsonFromFile(filePath, defaultValue=None):
    data = defaultValue
    if not os.path.exists(filePath):
        return data
    with open(filePath) as fh:
        try:
            data = json.load(fh)
        except:
            pass
    return data


def dumpJsonToFile(data, filePath):
    with open(filePath, 'w', encoding="utf-8") as fp:
        json.dump(data, fp, indent=4, ensure_ascii=False)
