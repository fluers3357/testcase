---
ruleType: Manual
description: MPium小程序自动化测试框架项目概览和核心架构说明
globs:
---
rule编写规则: https://km.sankuai.com/collabpage/2710344014

# MPium项目概览

MPium是一个专为小程序开发的自动化测试框架，支持微信小程序、QQ小程序、美团小程序(MMP)和美团小程序商家版(MSC)的自动化测试。

## 项目结构

### 核心目录结构
- [mpium.py](md:mpium.py) - 主入口脚本，提供打包、上传、测试等功能
- [mpium/](md:mpium/) - 核心包目录
  - [framework/](md:mpium/framework/) - 测试框架核心模块
  - [miniprogram/](md:mpium/miniprogram/) - 小程序驱动模块
  - [native/](md:mpium/native/) - 原生应用驱动模块
  - [lib/](md:mpium/lib/) - 工具库模块
  - [utils/](md:mpium/utils/) - 实用工具模块

### 主要功能模块
1. **测试框架** ([framework/](md:mpium/framework/))
   - [minitest.py](md:mpium/framework/minitest.py) - 核心测试类
   - [assertbase.py](md:mpium/framework/assertbase.py) - 断言基础类
   - [miniresult.py](md:mpium/framework/miniresult.py) - 测试结果处理
   - [report.py](md:mpium/framework/report.py) - 测试报告生成

2. **小程序驱动** ([miniprogram/](md:mpium/miniprogram/))
   - [wx_minium.py](md:mpium/miniprogram/wx_minium.py) - 微信小程序驱动
   - [qq_minium.py](md:mpium/miniprogram/qq_minium.py) - QQ小程序驱动
   - [mmp_minium.py](md:mpium/miniprogram/mmp_minium.py) - 美团小程序驱动
   - [msc_minium.py](md:mpium/miniprogram/msc_minium.py) - 美团小程序商家版驱动

3. **原生应用驱动** ([native/](md:mpium/native/))
   - 支持iOS和Android原生应用的自动化测试

## 主要配置文件
- [package.json](md:mpium/package.json) - 包版本信息
- [setup.py](md:setup.py) - Python包配置和依赖
- [pyproject.toml](md:pyproject.toml) - 项目配置
- [README.md](md:README.md) - 项目文档和使用说明

## 核心使用方式
通过 [mpium.py](md:mpium.py) 脚本进行各种操作：
- `-p` 打包
- `-u` 上传
- `-t` 添加tag
- `-a` 自动测试
- `-r` 替换测试结果展示页面
