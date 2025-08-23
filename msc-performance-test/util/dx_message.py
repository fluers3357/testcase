#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: HuoHekai <huohekai@meituan.com>
"""
import base64
import hashlib
import hmac
import json
import time

import requests

from util.test_logger import logger

PUB_ID = 137438954364
CLIENT_ID = '604l56021A060221'
CLIENT_SECRET = '68bf849ee1efa2d297616859b588bd4c'
HOST = 'https://xmapi.vip.sankuai.com'
PATH = '/api/pub/push'


def gen_headers(client_id, client_secret, path, method):
    timestamp = time.strftime('%a, %d %b %Y %H:%M:%S GMT', time.gmtime())
    to_sign = f'{method} {path}\n{timestamp}'
    hmac_bytes = hmac.new(bytes(client_secret.encode('ascii')),
                          bytes(to_sign.encode('ascii')),
                          hashlib.sha1).digest()
    auth = base64.b64encode(hmac_bytes).decode("utf-8")
    return {
        'Date': timestamp,
        'Authorization': f'MWS {client_id}:{auth}',
        'Content-Type': 'application/json;charset=utf-8',
    }


def send_message(receivers, text):
    real_receivers = set(receivers)
    if 'ptqa_local_test' in real_receivers:
        real_receivers.remove('ptqa_local_test')
    if 'huohekai' not in real_receivers:
        real_receivers.add('huohekai')

    for i in set(real_receivers):
        headers = gen_headers(CLIENT_ID, CLIENT_SECRET, PATH, 'PUT')
        data = {
            'fromUid': PUB_ID,
            'receivers': [i.strip()],
            'body': {
                'text': text
            }
        }
        resp = requests.put(HOST + PATH, headers=headers, data=json.dumps(data))
        resp_json = json.loads(resp.content.decode('utf-8'))

if __name__ == '__main__':
    send_message(['huohekai'], 'this is a test message.')
