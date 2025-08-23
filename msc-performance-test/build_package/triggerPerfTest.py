from constant import *
import jenkins
from util.test_logger import logger

class PerfTestData:
    def __init__(self, jobName, description, baseMSCURL, testMSCURL, basePackage, testPackage, messageReceiver, executeCount, caseName, deviceId, branch=None, extraInfo=None, containerUrl=None):
        self.jobName = jobName
        self.description = description
        self.baseMSCURL = baseMSCURL
        self.testMSCURL = testMSCURL
        self.basePackage = basePackage
        self.testPackage = testPackage
        self.messageReceiver = messageReceiver
        self.executeCount = executeCount
        self.caseName = caseName
        self.deviceId = deviceId
        self.branch = branch
        self.extraInfo = extraInfo
        self.containerUrl = containerUrl

def triggerPerfTest(perfTestData):
    if (perfTestData.baseMSCURL or perfTestData.testMSCURL) is False or (perfTestData.basePackage or perfTestData.testPackage) is False:
        logger.error(f"性能测试缺少参数 baseMSCURL {perfTestData.baseMSCURL} testMSCURL {perfTestData.testMSCURL} basePackage {perfTestData.basePackage} testPackage {perfTestData.testPackage}")
        raise Exception("性能测试缺少参数")
    logger.info("开始进行自动化性能测试")
    # jenkins 触发性能测试
    # 定义远程的jenkins master server 的url以及Port
    jenkins_server_url = 'http://172.18.69.134:8080/'
    user_id = 'sankuai'
    api_token = '11c793cd3105d8f7b44e983d5f4036f388'

    # 实例化jenkins对象，连接远程的jenkins master server
    server = jenkins.Jenkins(jenkins_server_url, username=user_id, password=api_token)

    perfTestData.description.replace(" ", "")  # 去掉空格
    parameters = {
        "message_receivers": perfTestData.messageReceiver,
        "description": perfTestData.description,
        "count": perfTestData.executeCount,
        "base_msc_bundle_url": perfTestData.baseMSCURL if perfTestData.baseMSCURL else "",
        "test_msc_bundle_url": perfTestData.testMSCURL,
        "case_name": perfTestData.caseName,
        "device_id": perfTestData.deviceId,
        "branch": perfTestData.branch if perfTestData.branch else "",
        "base_package_url": perfTestData.basePackage if perfTestData.basePackage else "",
        "test_package_url": perfTestData.testPackage,
        "extra_info": perfTestData.extraInfo,
        "container_url": perfTestData.containerUrl
    }
    logger.info(f"触发执行 {perfTestData.description} 携带参数 {parameters}")
    try:
        server.build_job(perfTestData.jobName, parameters)
    except Exception as e:
        logger.error(f"发起性能测试异常 {e}")

