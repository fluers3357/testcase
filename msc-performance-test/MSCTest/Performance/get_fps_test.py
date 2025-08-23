import pandas as pd
import requests
import json


def get_fps(ids):
    # 这是您提供的网站的基础URL
    base_url = "http://172.18.69.134:8080/job/msc_performance_test/job/nano任务测试/"
    # 对于每个name，我们都会发送一个GET请求来获取result_avg.json的内容
    data_extracted = []
    for id in ids:
        # 构造完整的URL
        url = base_url + id + "/artifact/result"

        params_url = url + "/params.json"
        device_info = None
        params_response = requests.get(params_url)
        if params_response.status_code == 200:
            data = json.loads(params_response.text)
            # 提取"type"和"all"中的"FPS_count"
            device_info = data["device_info"]
        else:
            print("Failed to get data from", params_url)

        # 发送GET请求
        fps_url = url + "/result_avg.json"
        response = requests.get(fps_url)

        # 如果请求成功，我们将解析并打印JSON数据
        if response.status_code == 200:
            data = json.loads(response.text)
            # 提取"type"和"all"中的"FPS_count"
            data_extracted += [{"device_info": device_info, "type": d["type"], "FPS_avg": d["all"]["FPS_avg"]} for d in
                               data]
        else:
            print("Failed to get data from", fps_url, "device_info:", device_info)
    # 将数据转换为DataFrame
    df = pd.DataFrame(data_extracted)
    # 打印表格
    print(df)


if __name__ == '__main__':
    # 这里输入nano的id
    get_fps(["15515", "15518", "15517"])
