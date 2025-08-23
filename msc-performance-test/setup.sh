#!/bin/bash
# Python > 3.9

if [ "$ANDROID_HOME" = '' ]; then
    echo “ANDROID_HOME 环境变量没有配置，请安装 Android SDK并配置 ANDROID_HOME 之后再执行”
    exit
fi

brew install appium jenkins-lts ideviceinstaller android-platform-tools

pip3 install -r requirements.txt -i http://pypi.sankuai.com/simple --trusted-host pypi.sankuai.com

npm install @mtfe/msc-cli@0.0.1-latest -g --registry=http://r.npm.sankuai.com --force

## 配置Android环境
## brew install --cask android-sdk
## sdkmanager "platform-tools" "platforms;android-28"
## ANDROID_HOME=$(ls -l `which sdkmanager` | grep -Eo "\->(.*)" | cut -d' ' -f2 | sed 's/\(.*\)\/tools\/bin\/sdkmanager/\1/g')
## echo 请手动一下环境变量：
## echo "export ANDROID_HOME=$ANDROID_HOME"
