# 本地开发

readme 中的打包方式有点落伍了，这里先暂时记录下新的本地构建和发布方式。

## 安装

```shell
pip3 install --use-pep517 .
```

## 构建

```shell
# 修改版本号
在 mpium/package.json 中修改版本号

python3 mpium.py -p
```

会在 `dist` 生成构建产物，e.g. `mpium-0.2.85rc14.tar.gz`。

## 发布

使用`twine`发布，环境配置参见[使用指南](https://km.sankuai.com/collabpage/14708407)

```shell
`twine upload -r prod dist/xxx.tar.gz --verbose`

# e.g. twine upload -r prod dist/mpium-0.2.85rc14.tar.gz --verbose
```

## 本地启动

本地用于启动调试的命令，拉起相关测试用例。

```shell
# MSC DEMO
python3 mpiumtest.py -p /Users/zuosh/code/meituan/msc-auto-test/mpium -c /Users/zuosh/code/meituan/msc-auto-test/mpium/configs/msc.android.local.json -m tests.get_app.get_app_test -g


# QA demo 安卓
python3 mpiumtest.py -p /Users/zuosh/code/meituan/minium_for_mmp -c /Users/zuosh/code/meituan/minium_for_mmp/configs_msc_mp/config_msc_mp_Android.json -m MSCTest.framework.subpackage.subpackage_start_predownload -g

# QA harmony
python3 mpiumtest.py -p /Users/zuosh/code/meituan/minium_for_mmp -c /Users/zuosh/code/meituan/minium_for_mmp/configs_msc_mp/config_msc_mp_harmony_msc.json -m MSCTest.framework.subpackage.subpackage_start_predownload -g

# QA harmony 一个能跑通的简单case
python3 mpiumtest.py -p /Users/zuosh/code/meituan/minium_for_mmp -c /Users/zuosh/code/meituan/minium_for_mmp/configs_msc_mp/config_msc_mp_harmony_msc.json -m MSCTest.API.MsiApi.getHostAppVersion -g
```
