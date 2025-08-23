#!/bin/bash
# Author: Maiqin Cui
# Date: 2022/05/16

#usage
function usage() {
    echo "options:"
    echo "    -h             : Print help"
    echo "    -m             : The message receivers"
    echo "    -n             : The number of test time"
    echo "    -d             : The device id"
    echo "    -c             : The case name"
    echo "    -t             : The sleep time"
    echo "    -de            : The description"
    echo "    -dt            : The disable transfer url"
    echo "    -bp            : The base package url"
    echo "    -tp            : The test package url"
    echo "    -bb            : The base msc bundle url"
    echo "    -tb            : The test msc bundle url"
    echo "    -cu            : The widget container url"
    echo "    -mp            : The value of MSCProd"
    echo "    -sj            : The scheduler job id"
}

function echo_info() {
    source $HOME/.bash_profile
    echo `python --version`
    echo `python3 --version`
    echo `which python`
    echo `cat ~/.bash_profile`
    
    device_id=`echo $device_id | sed 's/.*设备ID:\([0-9a-zA-Z\-]*\)\,*.*/\1/'`
    echo 使用的设备: $device_id
    
    # 环境变量都在外部 bash_profile 中定义
    # export PATH=$PATH:/Library/Frameworks/Python.framework/Versions/3.9/bin:/Users/ptqa/.rvm/gems/ruby-2.6.3/bin:/Users/ptqa/.rvm/gems/ruby-2.6.3@global/bin:/Users/ptqa/.rvm/rubies/ruby-2.6.3/bin:/Users/ptqa/.nvm/versions/node/v12.19.0/bin:/Library/apache-maven-3.6.2/bin:/Users/ptqa/Library/Android/sdk/platform-tools:/Users/ptqa/Library/Android/sdk/build-tools/23.0.1:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:/Library/Apple/usr/bin:/Library/Java/JavaVirtualMachines/jdk1.8.0_181.jdk/Contents/Home/bin:/Users/ptqa/Library/Android/sdk/tools:/Users/ptqa/Library/Android/sdk/tools/bin:/Users/ptqa/Library/Android/sdk/platform-tools:/Users/ptqa/Library/Android/sdk/emulator:/Users/ptqa/.rvm/bin
    echo "设备列表"
    hdc kill
    idevice_id -l
    adb devices
    hdc list targets
}

function phone_unlock() {
    # 手机解锁

    echo "device_id: "$device_id

    echo "platform: "$platform

    if [[ $platform = "android" ]]
    then
        POWER_STATUS=`adb -s $device_id shell dumpsys power | grep "Display Power"`
        echo $POWER_STATUS
        if [[ $POWER_STATUS == *OFF* ]]
        then
            adb -s $device_id shell input keyevent KEYCODE_POWER
            adb -s $device_id shell input swipe 532 1540 532 600
        fi
    elif [[ $platform = "ios" ]]
    then
        ideviceinfo -u $device_id -q com.apple.mobile.battery
    fi
}

function run_case() {
    # 使用正式分支才算正式环境任务
    if [ "$branch" = "master" -a "$mscProd" = "" ]; then
        mscProd="1"
    fi

    if [ "$branch" = "feature/duxiao02" -a "$mscProd" = "" ]; then
        mscProd="1"
    fi

    if [ "$case_name" = "test_msc_list" ]; then
        echo '测试长列表'
        python3 main_list.py --message-receivers $message_receivers --nanoJobId "$nanoJobId" --task-type "$task_type" --branch "$branch" --platform "$platform" --env "$env" --pageType "$pageType" --container-url "$container_url" --count $count --device-id $device_id --build-url $BUILD_URL --sleep-time $sleep_time --base-package-url "$base_package_url" --test-package-url $test_package_url --base-msc-bundle-url "$base_msc_bundle_url" --test-msc-bundle-url $test_msc_bundle_url --case-name $case_name --build-number $BUILD_NUMBER --description "$description" --scheduler-job-id "$scheduler_job_id"
    else
        echo '测试页面加载'
        disable_transfer_url_part=""
        if [ "$case_name" = 'test_cold_start' -a "$disable_transfer_url" = 'true' ]; then
            # 冷启先用原来的老中间页
            echo '禁用调试面板作为中间页'
            disable_transfer_url_part="--disable-transfer-url"
        fi

        timer_mode_part=`[ "$timer_mode" = true ] && echo "--timer-mode"`
        MSCProd=$mscProd python3 main.py $disable_transfer_url_part --task-type "$task_type" --branch "$branch" --platform "$platform" --env "$env" --extra-info "$extra_info" --container-url "$container_url" --count $count --message-receivers $message_receivers  --device-id $device_id --build-url $BUILD_URL  --sleep-time $sleep_time --base-package-url "$base_package_url" --test-package-url $test_package_url --base-msc-bundle-url "$base_msc_bundle_url" --test-msc-bundle-url $test_msc_bundle_url --case-name $case_name --build-number $BUILD_NUMBER --description "$description" --nanoJobId "$nanoJobId" $timer_mode_part --scheduler-job-id "$scheduler_job_id"
    fi

    res=$(echo $?) 

    if [[ $os = "IOS" ]]
    then
        ideviceinfo -u $device_id -q com.apple.mobile.battery
    fi

    #jenkins status
    if [[ $res != 0 ]]
    then
        exit 1
    fi
}

#Main
function main() {
    [[ $# -eq 0 ]] && usage
    while [[ $# -gt 0 ]]; do
        case "$1" in
            -m)
                message_receivers="$2"
                echo "message_receivers:"$message_receivers
                shift 2
                ;;
            -mp)
                mscProd="$2"
                echo "mscProd:"$mscProd
                shift 2
                ;;
            -n)
                count="$2"
                echo "count:"$count
                shift 2
                ;;
            -d)
                device_id="$2"
                echo "device_id:"$device_id
                shift 2
                ;;
            -c)
                case_name="$2"
                echo "case_name:"$case_name
                shift 2
                ;;
            -t)
                sleep_time="$2"
                echo "sleep_time:"$sleep_time
                shift 2
                ;;
            -de)
                description="$2"
                echo "description:"$description
                shift 2
                ;;
            -dt)
                disable_transfer_url="$2"
                echo "disable_transfer_url"$disable_transfer_url
                shift 2
                ;;
            -bp)
                base_package_url="$2"
                echo "base_package_url"$base_package_url
                shift 2
                ;;
            -tp)
                test_package_url="$2"
                echo "test_package_url"$test_package_url
                shift 2
                ;;
            -bb)
                base_msc_bundle_url="$2"
                echo "base_msc_bundle_url"$base_msc_bundle_url
                shift 2
                ;;
            -tb)
                test_msc_bundle_url="$2"
                echo "test_msc_bundle_url"$test_msc_bundle_url
                shift 2
                ;;
            -cu)
                container_url="$2"
                echo "container_url"$container_url
                shift 2
                ;;
            -sj)
                scheduler_job_id="$2"
                echo "scheduler_job_id:"$scheduler_job_id
                shift 2
                ;;
            -h)
                usage
                shift
                exit $?
                ;;
            -*)
                usage
                exit $?
                ;;
            *)
                usage
                exit $?
                ;;
        esac
    done
    echo "message_receivers:"$message_receivers
    echo "base_msc_bundle_url="$base_msc_bundle_url
    echo "base_package_url="$base_package_url
    echo_info
    phone_unlock
    run_case
}

main "$@"
