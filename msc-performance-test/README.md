
## 使用

### 获取device id

* Android
  `adb devices`
* iOS
  `xcrun xctrace list devices`

### 将日志文件转换为Trace文件

```sh
python3 MSCTest/Performance/generate_trace_file.py -f 日志文件 -o Trace文件名.json
```

### 执行测试

`python3 main.py <count> <notifiers> <callback_id> <device_id> <device_count> <build_url> <build_number> <enable_perfetto> <base_package_url> <test_package_url> <description>`

* count: 启动次数
* device_id: 设备ID
* notifiers: 接受通知的mis列表，多人时需用【英文逗号】分隔
* 举例：   
  `python3 main.py 10 huohekai 0 005e0f760804 2 http://172.18.73.157:8080/job/performance-test/job/Android_Startup_Test/device_id=005e0f760804/531/ 531 false https://apptest.sankuai.com/download/aimeituan-startup_11.12.200-137818.apk https://apptest.sankuai.com/download/aimeituan-startup_11.12.400-139598.apk`  

### 执行MSC Demo App 的测试


```sh
testApk=~/ChDC/MT/msc/msc-android/sample/build/outputs/apk/meituan/debug/sample-meituan-debug.apk
tartPageUrl="imeituan://www.meituan.com/msc?checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2F44c5df07bf726640f82355b1bd41d6b9.json&mscVersion=0.1.12.20220707192150&appId=7122f6e193de47c1&targetPath=%2Fpages%2Fdetail%2Findex%3Fbuztype%3D0%26spuid%3D3856146193%26wmpoiid%3D1108948923259999%26sputag%3D%26activitytag%3Ddiscount%26sku_id%3D0%26sale_type%3D0%26wm_actual_latitude%3D40069667%26wm_actual_longitude%3D116331707%26wm_latitude%3D40069667%26wm_longitude%3D116331707%26region_id%3D3000110050%26region_version%3D1653362827040"

python3 main.py --test-demo-app --count 1 --message-receivers chendacai --device-id fe469148 --build-url QAQ --sleep-time 15 --test-package-url $testApk --test-msc-bundle-url "$tartPageUrl" --case-name test_pre_hot_start --build-url QAQ --build-number 233 --description 开发调试
```

## 开发与维护

### mpium 更新

mpium 已经使用 git submodule 的方式依赖进该项目中。

如果项目下的 mpium 目录是空的，需要先执行 `git submodule init`，再执行 `git submodule update` 以此更新代码。

1. cd 到 mpium/ 目录下，切换到 `feature/msc` 分支，然后在此分支上创建自己的feature分支；

2. 然后修改 mpium/ 目录下面的代码，本地调试功能；

3. 调试完毕后，准备将代码push到jenkins的测试job中去测试；

4. 在 mpium/ 目录下操作git提交修改（commit）之后，git push 到远端，此时会生成一条commit id；

5. 上一步操作之后，`.gitmodules`文件中中会更新该commit id，然后在主仓库的目录中操作git提交修改，push到远端；

6. 此时，在Jenkins的测试job中选择自己的开发分支进行测试；

7. 测试通过后，准备将修改合入主分支；

8. 先将 mpium 仓库中的开发分支合并到 `feature/msc` 分支，提交一个PR，PR合入后，会有一个merge的commit id；

9. 主仓库切换到 `feature/msc` 分支，然后`.gitmodules`文件会修改，然后提交主仓库的这个修改，提交PR合入主分支即可。

注意：

- 两个仓库都要提交PR合入到远程仓库，否则会出现拉取不到commit的问题；

- 一定要先将 mpium 仓库的开发分支合入主分支之后，再再主仓库中切换分支进行提交，否则可能会因为多人开发，都使用自己的开发分支，导致丢功能。

# 安装

由于 mpium 限制，appium 只能使用 Appium 1.0，不能使用2.0。安装 appium/1.22.3 版本：

```
npm install -g appium@1.22.3
```

## 安装依赖

下载 ssh://git@git.sankuai.com/ptqa/msc-performance-test.git 仓库，并执行 setup.sh 脚本安装环境和依赖；

下载 https://developer.android.com/studio 或者 Android SDK，配置 ANDROID_HOME 环境变量到 sdk 目录。

将 python 链接到 python3

对于iOS>=17的设备，需要安装 go-ios
```
npm install -g go-ios
```
单开一个终端启动 tunnel（需要 root 权限）
```
sudo ios tunnel start
```
## 配置

### 配置 Jenkins

1. jenkins配置外部访问

    打开 /usr/local/opt/jenkins-lts/homebrew.mxcl.jenkins-lts.plist文件，将其中的httpListenAddress参数改为0.0.0.0即可。

2. 让Jenkins能渲染产物中的HTML文件并执行其中的JS

    打开 /usr/local/opt/jenkins-lts/homebrew.mxcl.jenkins-lts.plist文件，在其中增加一行配置：

    ```xml
    <string>-Dhudson.model.DirectoryBrowserSupport.CSP="default-src 'self'; img-src 'self'; style-src 'self';"</string>
    ```

3. 如果有老数据，将老数据从 ~/.jenkins 目录拷贝到新机器的 ~/.jenkins 目录下；

4. 启动jenkins：

    ```sh
    brew services start jenkins-lts
    ```

5. 浏览器打开 http://localhost:8080 访问Jenkins

6. 通过 API 向 jenkins 发起请求遇到 401 问题时

尝试加 crumb 解决问题

### 配置指标上报

python cat 安装文档 https://km.sankuai.com/page/236093478
appenv 配置文档 https://km.sankuai.com/page/738845406


### 设备配置

#### Android设备配置

1. 设备启用开发者模式，确保执行`adb devices -l`能看到设备id
  一般是在“系统设置>关于手机”页面连续点击“版本号”几次开启。
2. 授权：执行`adb shell`，然后在弹出的授权弹窗中点“确定”即可，然后确保能在终端中进入shell
3. 在“开发者选项”中开启“不锁定屏幕”、“USB调试”、“USB安装”等选项。
4. 设置设备的安装apk不弹窗确认。
   小米设备需要在“开发者选项”中关闭“MIUI优化”选项。


#### iOS设备配置

1. 使用xcode给设备安装wda，信任证书；
2. 连接电脑，信任设备。

