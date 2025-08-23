---
ruleType: Manual
description: MPium项目开发工作流程和构建发布指南
globs:
---
rule编写规则: https://km.sankuai.com/collabpage/2710344014

# MPium开发工作流

## 开发环境设置

### 环境要求
- Python 3.9.5+（参考 [setup.py](md:setup.py) 中的版本要求）
- Node.js（用于安装MMP Studio CLI等工具）

### 安装步骤
1. 本地开发安装：
   ```bash
   python3 setup.py develop
   ```

2. 配置PATH，将项目目录添加到环境变量

3. 启动MMP IDE（源码启动，端口58688）

## 主要脚本功能

### 核心命令 ([mpium.py](md:mpium.py))
- `-p, --pack` - 打包项目
- `-u, --upload` - 上传到仓库
- `-v, --version` - 指定版本号
- `-t, --tag` - 添加Git标签
- `-a, --autoTest` - 启动自动化测试
- `-c, --config` - 指定配置文件路径
- `-r, --replace` - 替换测试结果展示页面

### 版本管理
版本号配置在 [mpium/package.json](md:mpium/package.json) 中，通过 [base_util.py](md:mpium/lib/base_util.py) 读取。

## 构建和发布流程

### 1. 修改版本
在 [mpium/package.json](md:mpium/package.json) 中更新版本号

### 2. 打包
```bash
python3 mpium.py -p
```
生成的包保存在 [dist/](md:dist/) 目录

### 3. 自动化测试
```bash
python3 mpium.py -a
```
需要配置 `auto_config.json` 文件，包含：
- `command` - 测试命令
- `package` - 安装包路径

### 4. 上传发布
```bash
python3 mpium.py -u
```

### 5. 添加Git标签
```bash
python3 mpium.py -t
```

### 6. 更新测试结果页面
```bash
python3 mpium.py -r
```
将 [html/dist](md:html/dist) 复制到 [mpium/framework/dist](md:mpium/framework/dist)

## 依赖管理

### Python依赖
通过 [setup.py](md:setup.py) 管理，包含：
- 自动安装MMP Studio CLI工具
- 版本检查和兼容性处理

### 外部工具
- `@mtfe/mmp-studio-cli` - 美团小程序开发工具
- `@mtfe/msc-studio-cli` - 美团商家小程序开发工具

## 测试和调试

### 本地测试
参考 [test.py](md:test.py) 进行本地驱动测试

### 集成测试
使用 autotest-demo 项目进行完整的集成测试：
```bash
git clone ssh://git@git.sankuai.com/~jiangqifan/autotest-demo.git
cd autotest-demo/mmp
mpiumtest.py -m test_case.index -c config.json -g
```

## 文档和资源
- 主要配置参考：https://km.sankuai.com/page/14708407
- [README.md](md:README.md) 包含详细的使用说明
