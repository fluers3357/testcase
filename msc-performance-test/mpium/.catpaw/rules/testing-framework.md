---
ruleType: Manual
description: MPium测试框架核心组件和测试编写指南
globs:
---
rule编写规则: https://km.sankuai.com/collabpage/2710344014

# MPium测试框架指南

MPium提供了完整的测试框架来支持小程序和原生应用的自动化测试。

## 核心测试组件

### 1. 测试基类
- [MiniTest](md:mpium/framework/minitest.py) - 主要测试基类，继承自unittest.TestCase
- 提供setUp、tearDown等标准测试生命周期方法
- 集成了截图、日志、报告等功能

### 2. 断言系统
- [assertbase.py](md:mpium/framework/assertbase.py) - 扩展的断言方法
- 支持元素存在性、属性值、图片对比等多种断言
- 提供自动截图和错误信息记录

### 3. 测试结果和报告
- [MiniResult](md:mpium/framework/miniresult.py) - 测试结果收集和处理
- [report.py](md:mpium/framework/report.py) - HTML测试报告生成
- 支持丰富的测试数据可视化

### 4. 测试工具
- [miniddt.py](md:mpium/framework/miniddt.py) - 数据驱动测试装饰器
- [miniretry.py](md:mpium/framework/miniretry.py) - 重试机制
- [loader.py](md:mpium/framework/loader.py) - 测试用例加载器

## 驱动系统

### 小程序驱动
通过 [mpium/__init__.py](md:mpium/__init__.py) 中的 `MPium()` 函数获取驱动实例：

- **微信小程序**: [WXMinium](md:mpium/miniprogram/wx_minium.py)
- **QQ小程序**: [QQMinium](md:mpium/miniprogram/qq_minium.py)
- **美团小程序**: [mmp_minium.py](md:mpium/miniprogram/mmp_minium.py)
- **美团商家小程序**: [msc_minium.py](md:mpium/miniprogram/msc_minium.py)

### 页面和元素操作
- [Page](md:mpium/miniprogram/base_driver/page.py) - 页面操作基类
- [BaseElement](md:mpium/miniprogram/base_driver/element.py) - 元素操作基类
- [App](md:mpium/miniprogram/base_driver/app.py) - 应用级操作

### 原生应用驱动
- [native/](md:mpium/native/) 目录包含iOS和Android原生应用驱动
- 支持UI元素交互、手势操作等

## 配置和启动

### 配置文件
测试配置通过JSON文件管理，包含：
- 小程序路径和启动参数
- 设备信息和连接配置
- 测试环境设置

### 命令行工具
- [mpium.py](md:mpium.py) - 主命令行工具
- [mpiumtest.py](md:mpiumtest.py) - 测试执行入口

## 测试示例
参考 [test.py](md:test.py) 了解基本的测试用法和驱动初始化方式。
