---
ruleType: Manual
description: MPium框架核心API参考和使用示例
globs:
---
rule编写规则: https://km.sankuai.com/collabpage/2710344014

# MPium API参考

## 主要导入和入口

### 核心导入 ([mpium/__init__.py](md:mpium/__init__.py))
```python
from mpium import MPium, MiniTest
from mpium import WXMinium, QQMinium  # 驱动类
from mpium import Page, App, BaseElement  # 页面和元素类
from mpium import retry  # 重试装饰器
from mpium import MiniResult  # 结果处理
```

### 驱动初始化
```python
# 通过配置获取驱动
driver = MPium(conf=config_dict)

# 或直接实例化特定驱动
wx_driver = WXMinium(config)
```

## 测试框架API

### MiniTest基类 ([framework/minitest.py](md:mpium/framework/minitest.py))
- 继承自unittest.TestCase
- 提供setUp、tearDown生命周期方法
- 集成截图、日志记录功能

### 断言方法 ([framework/assertbase.py](md:mpium/framework/assertbase.py))
扩展的断言方法，支持：
- 元素存在性断言
- 属性值比较
- 图片相似度对比
- 自动错误截图

### 装饰器和工具
- `@retry` ([framework/miniretry.py](md:mpium/framework/miniretry.py)) - 重试机制
- `@data` ([framework/miniddt.py](md:mpium/framework/miniddt.py)) - 数据驱动测试

## 小程序驱动API

### 通用小程序操作
每个驱动类（WX/QQ/MMP/MSC）都提供：
- 页面导航和路由
- 元素查找和交互
- 截图和日志记录
- 生命周期管理

### 微信小程序 ([miniprogram/wx_minium.py](md:mpium/miniprogram/wx_minium.py))
- 支持微信开发者工具集成
- 微信特有的API调用
- 授权和登录流程

### QQ小程序 ([miniprogram/qq_minium.py](md:mpium/miniprogram/qq_minium.py))
- QQ小程序特定功能
- QQ平台API集成

### 美团小程序 ([miniprogram/mmp_minium.py](md:mpium/miniprogram/mmp_minium.py))
- 美团平台特有功能
- 商家相关API

## 页面和元素API

### Page类 ([miniprogram/base_driver/page.py](md:mpium/miniprogram/base_driver/page.py))
- 页面元素查找
- 页面操作（滚动、截图等）
- 页面状态检查

### BaseElement类 ([miniprogram/base_driver/element.py](md:mpium/miniprogram/base_driver/element.py))
- 元素点击、输入操作
- 属性获取和检查
- 元素状态判断

### App类 ([miniprogram/base_driver/app.py](md:mpium/miniprogram/base_driver/app.py))
- 应用级操作
- 全局状态管理
- 应用生命周期控制

## 原生应用API

### 原生驱动 ([native/](md:mpium/native/))
- iOS和Android原生应用驱动
- 设备连接和管理
- 原生UI元素操作
- 手势和输入模拟

## 工具库API

### 基础工具 ([lib/base_util.py](md:mpium/lib/base_util.py))
- 版本信息获取
- 通用工具函数

### 图片处理 ([lib/image.py](md:mpium/lib/image.py))
- 截图处理
- 图片比较和分析
- 图片格式转换

### URL工具 ([lib/url_util.py](md:mpium/lib/url_util.py))
- URL处理和验证
- 网络请求工具

## 配置和结果处理

### 配置管理 ([framework/miniconfig.py](md:mpium/framework/miniconfig.py))
- 测试配置加载和解析
- 环境配置管理

### 结果处理 ([framework/miniresult.py](md:mpium/framework/miniresult.py))
- 测试结果收集
- 结果格式化和存储

### 报告生成 ([framework/report.py](md:mpium/framework/report.py))
- HTML测试报告生成
- 结果可视化展示

## 使用示例

参考 [test.py](md:test.py) 了解基本的API使用方法和驱动初始化流程。
