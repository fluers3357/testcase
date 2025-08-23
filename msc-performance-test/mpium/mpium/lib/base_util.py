from json import loads
from os import path


def get_package_version():
    lib_path = path.dirname(path.abspath(__file__))
    package_json_path = path.join(lib_path, "..", "package.json")
    with open(package_json_path) as f:
        read_data = f.read()
        return loads(read_data).get("version")
