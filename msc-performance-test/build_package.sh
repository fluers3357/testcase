cd build_package
pwd

# 处理 json
base_package_config=`echo $base_package_config | sed -e 's/ //g'`
test_package_config=`echo $test_package_config | sed -e 's/ //g'`
base_msc_bundle_config=`echo $base_msc_bundle_config | sed -e 's/ //g'`
test_msc_bundle_config=`echo $test_msc_bundle_config | sed -e 's/ //g'`

mscprod="0"
if [ "$branch" = "master" ]; then
    mscprod="1"
fi

echo "MSCProd=$mscprod operation_type=$operation_type pageType=$pageType container_url=$container_url branch=$branch nanoJobId=$nanoJobId --appPlatform $platform --caseName $case_name --description $description --messageReceiver $message_receivers --executeCount $count --deviceType $device_type"

# 选择要执行的Python脚本
build_script="build_meituan_and_test_mrn.py"

# 如果是iOS平台，根据分支版本选择脚本
if [ "$platform" = "ios" ]; then
    # 从base_package_config或test_package_config中提取分支信息
    branch_version=""
    
    # 先尝试从base_package_config提取分支
    if [ -n "$base_package_config" ] && [ "$base_package_config" != "null" ] && [ "$base_package_config" != "" ]; then
        branch_version=$(echo "$base_package_config" | python3 -c "
import sys, json, re
try:
    config = json.loads(sys.stdin.read())
    branch = config.get('branch', '')
    if '/' in branch:
        version = branch.split('/')[-1]
        print(version)
    else:
        print('')
except:
    print('')
")
    fi
    
    # 如果base_package_config中没有，尝试从test_package_config提取
    if [ -z "$branch_version" ] && [ -n "$test_package_config" ] && [ "$test_package_config" != "null" ] && [ "$test_package_config" != "" ]; then
        branch_version=$(echo "$test_package_config" | python3 -c "
import sys, json, re
try:
    config = json.loads(sys.stdin.read())
    branch = config.get('branch', '')
    if '/' in branch:
        version = branch.split('/')[-1]
        print(version)
    else:
        print('')
except:
    print('')
")
    fi
    
    # 版本比较：如果版本 <= 12.37.400，使用简化脚本
    if [ -n "$branch_version" ]; then
        echo "检测到iOS分支版本: $branch_version"
        version_compare=$(python3 -c "
from distutils.version import LooseVersion
try:
    if LooseVersion('$branch_version') <= LooseVersion('12.37.400'):
        print('use_simple')
    else:
        print('use_full')
except:
    print('use_full')
")
        
        if [ "$version_compare" = "use_simple" ]; then
            build_script="build_meituan_and_test.py"
            echo "iOS版本 $branch_version <= 12.37.400，使用简化脚本：$build_script"
        else
            echo "iOS版本 $branch_version > 12.37.400，使用完整脚本：$build_script"
        fi
    else
        echo "未检测到分支版本信息，使用默认完整脚本：$build_script"
    fi
fi

echo "最终选择执行脚本：$build_script"

MSCProd=$mscprod python3 $build_script \
--operationType "$operation_type" \
--appPlatform "$platform" \
--basePackage "$base_package_url" \
--testPackage "$test_package_url" \
--basePackageConfig "$base_package_config" \
--testPackageConfig "$test_package_config" \
--baseMSCURLConfig "$base_msc_bundle_config" \
--testMSCURLConfig "$test_msc_bundle_config" \
--baseMSCURL "$base_msc_bundle_url" \
--testMSCURL "$test_msc_bundle_url" \
--caseName "$case_name" \
--description "$description" \
--messageReceiver "$message_receivers" \
--executeCount "$count" \
--deviceType "$device_type" \
--branch "$branch" \
--containerUrl "$container_url" \
--nanoJobId "$nanoJobId" \
--pageType "$pageType" \
--build-number "$BUILD_NUMBER" \
--build-url "$BUILD_URL" \
--env "$env" \
--extra-info "$extra_info" \
${job_type:+--job-type "$job_type"} \
${scheduler_job_id:+--scheduler-job-id "$scheduler_job_id"}




