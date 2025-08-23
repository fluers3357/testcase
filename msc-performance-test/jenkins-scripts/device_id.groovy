import jenkins.model.Jenkins

// 获取通过USB连接的Android设备
def getAndroidDevices() {
  def deviceString = '/usr/local/bin/adb devices'.execute().text
  def devices = deviceString.split('\n').toList()
  if (devices.size() > 1) {
    devices = devices.subList(1, devices.size()).collect { it ->
        (it.contains('\t') && it.contains('device')) ? it.split('\t')[0] : ''
    }.findAll { it -> !it.isEmpty() }
  } else {
    devices = []
  }
  return devices
}

// 获取通过USB连接的iOS设备
def getiOSDevices() {
  def deviceString = '/usr/local/bin/idevice_id -l'.execute().text
  return deviceString.split('\n').toList()
}


def devices = []
devices.addAll(getAndroidDevices())
devices.addAll(getiOSDevices())


// 获取当前配置的所有设备列表
def resources = Jenkins.instance.pluginManager.getPlugin('lockable-resources').plugin.resources.collect {it -> 
  def matcher = (it.description =~ /ID:([^,]*)/)
  def deviceId = matcher ? matcher[0][1] : null
  def status = "未知"
  
  if (it.isReserved()) {
    status = "可能被拿去调试了"
  } else if (!devices.contains(deviceId)) {
    status = "不在线"
  } else if (it.isLocked()) {
    status = "正在使用中"
  } else if (it.isQueued()) {
    status = "正在排队等待执行任务"
  } else if (it.isStolen()) {
    status = "可能被偷走了"
  } else {
    status = "空闲"
  }
  return "[${status}] ${it.description}"
}
return resources
