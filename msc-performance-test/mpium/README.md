# 调试

1. 把 本目录加到 PATH 里
2. git clone ssh://git@git.sankuai.com/~jiangqifan/autotest-demo.git
3. 先手动启动 MMP IDE, 编译好, --port 58688, 目前需要通过源码启动
4. 在 autotest-demo/mmp 中执行测试用例中执行 mpiumtest.py -m test_case.index -c config.json -g

# 开发环境安装


**要求本地 python 版本是 3.9.5**

python3 setup.py develop

# 发布

配置参考 [https://km.sankuai.com/page/14708407](https://km.sankuai.com/page/14708407)

```
# 修改版本号
在 mpium/package.json 中修改版本号
```

```
# 打包
python3 mpium.py -p
```

```
# 测试
python3 mpium.py -a   # 需提前配置好 auto_config.json

auto_config.json示例：
{
    "command": "mpiumtest -m test.first_test --case test_platform -c config.mmp.json -g",   # 自动化命令
    "package": "dist/mpium-0.0.13.tar.gz"  # 安装包路径
}
```

```
# 打包并上传
python3 mpium.py -u
```

```
# 添加tag
python3 mpium.py -t
```

```
# 替换测试结果展示页面
python3 mpium.py -r   # 需提前把页面build出来
```
