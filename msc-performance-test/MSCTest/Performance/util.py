import re
import os
from urllib import parse
from urllib.parse import urlparse, parse_qs, urlencode

def get_target_query(url, query_param, default_value=None): 
    urlObj = parse.urlparse(url)
    query = urlObj.query
    query_pair = parse.parse_qs(query)
    return query_pair[query_param][0] if query_param in query_pair else default_value

def remove_target_query(url, param_to_remove):
    parsed_url = urlparse(url)
    query_params = parse_qs(parsed_url.query)
    query_params.pop(param_to_remove, None)
    new_query_string = urlencode(query_params, doseq=True)
    new_url = parsed_url._replace(query=new_query_string).geturl()
    return new_url

def is_new_android_package(package_path):
    """
    判断Android包是否是新版本 (>= 12.39.200)
    
    Args:
        package_path: 包文件路径
        
    Returns:
        bool: True 如果是新版本，False 如果是旧版本或解析失败
    """
    if not package_path:
        return False
    
    try:
        filename = os.path.basename(package_path)
        # 简单正则匹配版本号 x.y.z 格式
        match = re.search(r'(\d+)\.(\d+)\.(\d+)', filename)
        if match:
            major = int(match.group(1))
            minor = int(match.group(2))  
            patch = int(match.group(3))
            
            # 版本 >= 12.39.200 则为新版
            if (major, minor, patch) >= (12, 39, 200):
                return True
    except:
        pass
    
    return False