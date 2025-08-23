import subprocess

def test_android_msc():
    command = """
    python3 main.py \
    --task-type "normal" \
    --branch "feature/xxx" \
    --platform "android" \
    --env "test" \
    --extra-info "" \
    --container-url "" \
    --count "10" \
    --message-receivers "xxx@meituan.com" \
    --device-id "47cc8050" \
    --build-url "http://172.18.69.134:8080/job/msc_performance_test/job/test_123/3/" \
    --sleep-time "10" \
    --base-package-url "" \
    --test-package-url "https://hyperloop-s3.sankuai.com/hpx-artifacts/3623133-1559-1753006400909284/aimeituan-release_12.40.200-407990-aarch64.apk" \
    --base-msc-bundle-url "" \
    --test-msc-bundle-url "imeituan://www.meituan.com/msc?checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2Fc97d72e227fd318fbdbd044e550750fd.json&targetPath=%2Fpackages%2Fexplosive-product%2Findex&reload=true&appId=74ae616c2723460b" \
    --case-name "test_cold_start" \
    --build-number "2" \
    --description "启动测试" \
    --nanoJobId "1"
    """
    subprocess.run(command, shell=True)


def test_ios_msc():
    command = """
    python3 main.py \
      --task-type "normal" \
      --branch "test/xxxx" \
      --platform "ios" \
      --env "test" \
      --extra-info "" \
      --container-url "" \
      --count "1" \
      --message-receivers "it_nano@meituan.com" \
      --device-id "00008110-001969463C33801E" \
      --build-url "http://172.18.69.134:8080/job/msc_performance_test/job/test_123/3/" \
      --sleep-time "10" \
      --base-package-url "" \
      --test-package-url "https://hyperloop-s3.sankuai.com/hyperloop-ipa/resign-imeituan-12.37.203-268610.20250620142555.ipa" \
      --base-msc-bundle-url "" \
      --test-msc-bundle-url "imeituan://www.meituan.com/msc?checkUpdateUrl=https%3A%2F%2Fs3plus.sankuai.com%2Fv1%2Fmss_2044229a1b824dbe990c4a549a07bfec%2Fmsc-fe-internal%2FcheckUpdate%2Fc97d72e227fd318fbdbd044e550750fd.json&targetPath=%2Fpackages%2Fexplosive-product%2Findex&reload=true&appId=74ae616c2723460b" \
      --case-name "test_hot_start" \
      --build-number "2" \
      --description "mrn ios调试" \
      --nanoJobId "1"
    """
    # 运行命令
    subprocess.run(command, shell=True)

if __name__ == "__main__":
    test_android_msc()
    # test_ios_msc()