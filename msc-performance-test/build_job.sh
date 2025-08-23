
mscprod=1
if [ $1 ];
then
  mscprod=$1
fi

MSCProd=$mscprod python3 build_job.py \
--messageReceivers "$message_receivers" \
--description "$description" \
--androidBaseBundle "$android_base_bundle" \
--androidTestBundle "$android_test_bundle" \
--iosBaseBundle "$ios_base_bundle" \
--iosTestBundle "$ios_test_bundle" \
--baseMSCURL "$base_msc_url" \
--testMSCURL "$test_msc_url" \
--iosTestMSCURL "$ios_test_msc_url" \
--androidTestMSCURL "$android_test_msc_url" \
--caseName "$case_name" \
--count "$count" \
--deviceType "$device_type" \
--branch "$branch"

