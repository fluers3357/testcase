

echo "merge data "$responseData

python3 pr_test.py \
--responseData "$responseData" \
--taskType "$taskType" \
--prTestConfig "$pr_test_config"