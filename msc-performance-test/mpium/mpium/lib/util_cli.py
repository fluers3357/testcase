import argparse
import os.path
import re
from .image import cropImage, gridImage, getImageSize


def command_imagecrop(args):
    path = args.path
    if not os.path.exists(path):
        print("file %s not exists" % path)
        exit(0)

    output = args.output
    if output is None:
        output = os.path.splitext(path)[0]
    
    if not re.match(".*@\d+x\d+\.png$", output):
        (width, height) = getImageSize(path)
        (name, ext) = os.path.splitext(output)
        print(name)
        output = "%s@%sx%s%s" % (name, width, height, ".png")
    area: str = args.area
    areaList = area.split(',')
    def convert(v):
        try:
            return int(v)
        except ValueError:
            try:
                return float(v)
            except ValueError:
                return v

    areaList = list(map(lambda x: convert(x), areaList))
    areaTulple = ((areaList[0], areaList[1]),(areaList[2], areaList[3]))
    cropImage(path, output, areaTulple)

def command_imagegrid(args):
    path = args.path
    if not os.path.exists(path):
        print("file %s not exists" % path)
        exit(0)

    output = args.output
    if output is None:
        output = os.path.splitext(path)[0]

    (name, ext) = os.path.splitext(output)
    if len(ext) == 0:
        output = "%s%s" % (name, ".png")
    gridImage(path, output)

def command_imagesize(args):
    path = args.path
    if not os.path.exists(path):
        print("file %s not exists" % path)
        exit(0)
    iamge_size = getImageSize(path)
    print("width: %spx, height: %spx" % iamge_size)

def main():
    # 解析参数
    parsers = argparse.ArgumentParser()
    subparsers = parsers.add_subparsers()
    imagecrop_command_parse = subparsers.add_parser('imagecrop')
    imagecrop_command_parse.add_argument(
        "-p",
        "--path",
        dest="path",
        type=str,
        help="图片路径",
        default=True,
    )
    imagecrop_command_parse.add_argument(
        "-o",
        "--output",
        dest="output",
        type=str,
        help="输出图片路径",
        default=True,
    )
    imagecrop_command_parse.add_argument(
        "-a",
        "--area",
        dest="area",
        type=str,
        help="裁剪区域, 例如 0,0,12,50vh",
        default=None,
    )

    imagegrid_command_parse = subparsers.add_parser('imagegrid')
    imagegrid_command_parse.add_argument(
        "-p",
        "--path",
        dest="path",
        type=str,
        help="图片路径",
        default=True,
    )
    imagegrid_command_parse.add_argument(
        "-o",
        "--output",
        dest="output",
        type=str,
        help="输出图片路径",
        default=True,
    )

    imagesize_command_parse = subparsers.add_parser('imagesize')
    imagesize_command_parse.add_argument(
        "-p",
        "--path",
        dest="path",
        type=str,
        help="图片路径",
        default=True,
    )
    parsers.format_help()
    imagecrop_command_parse.set_defaults(func=command_imagecrop)
    imagegrid_command_parse.set_defaults(func=command_imagegrid)
    imagesize_command_parse.set_defaults(func=command_imagesize)
    args = parsers.parse_args()
    if hasattr(args, "func"):
        args.func(args)
    else:
        parsers.print_help()
    exit(0)