from mssapi.s3.connection import S3Connection
import os
import zipfile
import ssl
from util.test_logger import logger

ACCESS_KEY = 'SRV_oP9lmu4RHmsZQX2OtRTJ5GsV3q4c3WFO'
SECRET_KEY = 'EiCExfFehAStUIY6pKu266YnBprniFTw'
END_POINT = 's3plus-bj02.vip.sankuai.com'

from enum import Enum

class FileType(Enum):
    Directory = 1
    File = 2

def zipDir(dirpath, outFullName):
    """
    压缩指定文件夹
    :param dirpath: 目标文件夹路径
    :param outFullName: 压缩文件保存路径+xxxx.zip
    :return: 无
    """
    zip = zipfile.ZipFile(outFullName, "w", zipfile.ZIP_DEFLATED)
    for path, dirnames, filenames in os.walk(dirpath):
        # 去掉目标跟路径，只对目标文件夹下边的文件及文件夹进行压缩
        fpath = path.replace(dirpath, '')

        for filename in filenames:
            logger.info(f"zip write from={os.path.join(path, filename)}, to={os.path.join(fpath, filename)}")
            if os.path.join(fpath, filename) == ".zip":
                continue
            zip.write(os.path.join(path, filename), os.path.join(fpath, filename))

def upload_file(path, name, fileType):
    if len(name) <= 0:
        logger.warning(f"{path} 上传文件名为空")
        return ""

    if os.path.exists(path) is False:
        logger.warning(f"{path} 文件不存在")
        return ""

    # 先尝试使用SSL连接
    conn = None
    bucket = None
    
    try:
        conn = S3Connection(
            aws_access_key_id=ACCESS_KEY,
            aws_secret_access_key=SECRET_KEY,
            is_secure=True,
            host=END_POINT)
        bucket = conn.get_bucket('msc-perf-test')
        logger.info("成功使用SSL连接到S3")
    except (ssl.SSLError, ssl.SSLCertVerificationError) as e:
        logger.warning(f"SSL连接失败: {e}, 尝试非安全连接")
        try:
            conn = S3Connection(
                aws_access_key_id=ACCESS_KEY,
                aws_secret_access_key=SECRET_KEY,
                is_secure=False,
                host=END_POINT)
            bucket = conn.get_bucket('msc-perf-test')
            logger.info("成功使用非安全连接到S3")
        except Exception as e2:
            logger.error(f"非安全连接也失败: {e2}")
            return ""
    except Exception as e:
        logger.warning(f"其他连接错误: {e}, 尝试非安全连接")
        try:
            conn = S3Connection(
                aws_access_key_id=ACCESS_KEY,
                aws_secret_access_key=SECRET_KEY,
                is_secure=False,
                host=END_POINT)
            bucket = conn.get_bucket('msc-perf-test')
            logger.info("成功使用非安全连接到S3")
        except Exception as e2:
            logger.error(f"非安全连接也失败: {e2}")
            return ""

    zipFile = ""
    if os.path.isdir(path) and ".zip" not in path and fileType == FileType.Directory:
        zipFile = path + ".zip"
        if zipFile == ".zip":
            logger.info(f"upload file exception path={path}")
            return ""
        logger.info(f"zip file path={zipFile}")
        zipDir(path, zipFile)
        logger.info(f"zipDir 完成，生成文件: {zipFile}, 文件大小: {os.path.getsize(zipFile)}字节")
        path = zipFile

    file_key = bucket.new_key(name)

    total_size = os.path.getsize(path) # 字节单位
    if total_size < 5 * 1024 * 1024 * 1024:
        logger.info(f"开始上传文件 {path} 到 S3, 大小: {total_size}字节")
        size = file_key.set_contents_from_filename(path)
        logger.info(f"文件 {path} 上传完成")
    else:
        logger.info("文件大于 5GB")
        part_size = 100 * 1024 * 1024

        with open(path, 'rb') as fp:
            mp = bucket.initiate_multipart_upload(path)
            part_num = 1
            part_offset = 0
            while part_offset < total_size:
                saved_part_num = part_num
                try:
                    upload_size = min(total_size - part_offset, part_size)
                    part_key = mp.upload_part_from_file(fp, part_num, size=upload_size)
                    part_offset += upload_size
                    part_num += 1
                finally:
                    if saved_part_num == part_num:
                        mp.cancel_upload()
            mp.complete_upload()
        logger.info("文件分片上传完成")
    if len(zipFile) > 0:
        os.remove(zipFile)
    url = file_key.generate_url(expires_in=60 * 24 * 60 * 365 * 10, force_http=False)
    return url