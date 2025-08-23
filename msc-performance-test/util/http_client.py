#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""

import json
import os
import random
import time

import requests

from util.test_logger import logger
import gl


class HttpClient:

    @classmethod
    def _post(cls, url, headers, data):
        resp = requests.post(url=url, headers=headers, data=json.dumps(data))
        if resp.status_code != 200:
            # DxMessager.send_message(["huohekai", "xuliya02"], f'post data failed!\nurl:{url}\n ')
            logger.error(f'POST {url} return {resp.status_code}')
        respContext = ""
        try:
            respContext = resp.json()
        except Exception as e:
            respContext = resp.text
            logger.info(f"非标准 json 数据，返回 {respContext}")
        return respContext

    @classmethod
    def _get(cls, url, headers, params):
        resp = requests.get(url=url, headers=headers, params=params)
        logger.info(json.dumps(params))
        if resp.status_code != 200:
            logger.error(f'GET {url} return {resp.status_code}, response:{resp.text}')
            raise SystemError
        return resp.json()

    @classmethod
    def post(cls, url, headers, data):
        tries = 0
        while tries < 2:
            try:
                return cls._post(url, headers, data)
            except Exception as e:
                logger.error(f"url: {url} 异常：{e}", exc_info=True)
                time.sleep(random.randint(1, 5))
                logger.error(f'retry: {tries+1}')
            tries += 1
        # raise SystemError('HTTP POST failed.')

    @classmethod
    def get(cls, url, headers, params):
        tries = 0
        while tries < 3:
            try:
                return cls._get(url, headers, params)
            except Exception as e:
                logger.error(e, exc_info=True)
                time.sleep(random.randint(1, 5))
                logger.info(f'retry: {tries + 1}')
            tries += 1
        raise SystemError('HTTP GET failed.')

    @classmethod
    def download(cls, url, local_path):
        file_name = url.split('/')[-1]
        local_file = os.path.join(local_path, file_name)
        tries = 0
        while tries < 10:
            try:
                with requests.get(url, stream=True) as resp:
                    if resp.status_code != 200:
                        logger.error(f'DOWNLOAD {url} return {resp.status_code}, response:{resp.text}')
                        time.sleep(random.randint(1, 5))
                        continue
                    logger.info(f'Downloading {url}')
                    with open(local_file, 'wb') as f:
                        for chunk in resp.iter_content(chunk_size=8192):
                            f.write(chunk)
                logger.info(f'DOWNLOAD {url} successfully.')
                return os.path.abspath(local_file)
            except Exception as e:
                time.sleep(random.randint(1, 5))
                logger.error(f'DOWNLOAD retry: {tries+1} {e}')
            tries += 1
        raise gl.add_exception('parameter_error', '安装包下载链接不正确')
