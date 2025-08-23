from urllib import parse


def get_query_arg(url: str, name: str):
    qs = parse.parse_qs(parse.urlparse(url).query)
    values = qs.get(name, None)
    return values[-1] if values is not None else None


def update_query_args(url: str, key_values: list, appid=None):
    if len(key_values) % 2 > 0:
        raise ValueError("某些key没有value")
    if len(key_values) == 0:
        return url
    url_obj = parse.urlparse(url)
    qs = {
        "appId": appid
    } if appid is not None else parse.parse_qs(url_obj.query)
    for i in range(int(len(key_values) / 2)):
        if key_values[i * 2 + 1] is not None:
            qs[key_values[i * 2]] = key_values[i * 2 + 1]
    url_obj2 = list(url_obj)
    url_obj2[4] = parse.urlencode(qs, True)
    return parse.urlunparse(url_obj2)


def append_query(url, new_query):
    url_obj = parse.urlparse(url)
    query = url_obj.query
    query_pair = parse.parse_qs(query)
    query_pair = {**query_pair, **new_query}
    new_query = parse.urlencode(query_pair, doseq=True)
    new_parse = url_obj._replace(query=new_query)
    return parse.urlunparse(new_parse)
