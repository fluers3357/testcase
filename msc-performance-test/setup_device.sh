
# 配置安卓设备
function configAndroidDevice() {
    device_id=$1

    # 安装计时器
    adb -s $device_id install -t -g ./assets/simple_timer.apk
}

# configAndroidDevice device_id
