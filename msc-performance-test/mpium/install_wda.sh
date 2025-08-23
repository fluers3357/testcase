#!/bin/bash

# 获取已连接的设备ID，如果有多个设备则使用第一个
get_connected_device_id() {
    local device_id
    device_id=$(idevice_id -l | head -n 1)
    if [ -z "$device_id" ]; then
        echo "错误：未找到已连接的iOS设备" >&2
        return 1
    fi
    echo "$device_id"
}

# 设置设备 ID 变量
DEVICE_ID=$(get_connected_device_id)
if [ $? -ne 0 ]; then
    echo "获取设备ID失败，退出脚本"
    exit 1
fi

get_ios_version() {
    local version_output

    if [ -z "$DEVICE_ID" ]; then
        version_output=$(ideviceinfo | grep -w "ProductVersion" | awk '{print $NF}' | cut -d. -f1)
    else
        version_output=$(ideviceinfo -u "$DEVICE_ID" | grep -w "ProductVersion" | awk '{print $NF}' | cut -d. -f1)
    fi

    if [ -z "$version_output" ]; then
        echo "错误：无法获取 iOS 版本" >&2
        return 1
    fi

    # 确保输出是纯数字
    if ! [[ "$version_output" =~ ^[0-9]+$ ]]; then
        echo "错误：版本号格式不正确: $version_output" >&2
        return 1
    fi

    # 检查iOS版本是否过低
    if [ "$version_output" -le 11 ]; then
        echo "错误：系统版本号过低（iOS ${version_output}），需要 iOS 12 或更高版本" >&2
        return 1
    fi

    echo "$version_output"
}

# 获取版本号并存储
VERSION=$(get_ios_version)
if [ $? -ne 0 ]; then
    echo "获取版本号失败，退出脚本"
    exit 1
fi

# WebDriverAgent 构建和安装
cd $HOME/.appium/node_modules/appium-xcuitest-driver/node_modules/appium-webdriveragent

echo "构建 WebDriverAgent ..."
#xcodebuild clean build-for-testing \
if ! xcodebuild build-for-testing \
    -project WebDriverAgent.xcodeproj \
    -derivedDataPath appium_wda_ios \
    -scheme WebDriverAgentRunner \
    -destination "id=$DEVICE_ID" \
    CODE_SIGNING_ALLOWED=YES; then
    echo "错误：WebDriverAgent 构建失败" >&2
    exit 1
fi

# iOS 17+ 特殊处理
if [ "$VERSION" -ge 17 ]; then
    echo "检测到 iOS ${VERSION}，执行 WebDriverAgent 特殊处理..."
    rm -rf "./appium_wda_ios/Build/Products/Debug-iphoneos/WebDriverAgentRunner-Runner.app/Frameworks/XC"*
else
    echo "当前 iOS 版本: ${VERSION}，无需特殊处理"
fi

# 检查目录是否存在
if [ ! -d "./appium_wda_ios/Build/Products/Debug-iphoneos/WebDriverAgentRunner-Runner.app" ]; then
    echo "错误：WDA应用目录不存在"
    exit 1
fi

# 安装到设备
if ! ideviceinstaller -u "$DEVICE_ID" -i "./appium_wda_ios/Build/Products/Debug-iphoneos/WebDriverAgentRunner-Runner.app"; then
    echo "WDA安装失败"
    exit 1
fi

echo "WDA安装成功"