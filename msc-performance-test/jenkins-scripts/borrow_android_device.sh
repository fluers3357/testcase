#!/bin/bash


device_id=`echo $device_id | sed 's/.*设备ID:\([0-9a-zA-Z\-]*\)\,*.*/\1/'`

# 获取设备的IP地址
DEVICE_IP=`adb -s $device_id shell ip -f inet addr show wlan0 | grep -Eo '\d+\.\d+\.\d+\.\d+' | head -n1`


# PORT=15555

# 转换模式
adb -s $device_id tcpip $PORT > /dev/null


# echo 当前设备IP: $DEVICE_IP
echo
echo 借出成功
echo 请按照如下步骤进行环境配置，然后就能方便的使用该设备了：
echo 1. 请将电脑上的WLAN切换到 Meituan-Test 热点，否则内网无法联通；
echo 2. 在终端上执行下面的命令以链接该设备即可：
echo
echo "    adb connect $DEVICE_IP:$PORT"
echo
echo 3. 在电脑上安装 scrcpy 以便在电脑上操作该设备
echo
echo "    brew install scrcpy"
echo 
echo 4. 操作该设备
echo    
echo "    scrcpy -s $device_id"
echo
echo 归还设备时，只需要终止该任务即可
echo


# echo 借出用户$BUILD_USER

trap "adb -s $device_id usb && echo '归还设备'" SIGINT SIGTERM SIGQUIT SIGHUP

while :
do
   # 弹窗自动认证
   # echo 该设备借出中...
   # TODO 可能有bug，还需要调试
   adb -s $device_id shell dumpsys window | grep mCurrentFocus | grep UsbDebuggingActivity > /dev/null
   if [ $? -eq 0 ]; then
   		# 需要弹窗认证
        # 发送 tab
        adb -s $device_id shell input keyevent 61
        adb -s $device_id shell input keyevent 61
        adb -s $device_id shell input keyevent 61
        # 发送 Enter
        adb -s $device_id shell input keyevent 66
        echo 认证完毕
   fi
   sleep 3
done
