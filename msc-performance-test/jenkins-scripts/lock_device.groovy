// 用于 job 配置中的 "This build requires lockable resources" 配置中
def matcher = (device_id =~ /ID:([^,]*)/)
def deviceId = matcher ? matcher[0][1] : device_id
deviceId = deviceId.trim()
resourceDescription.contains(deviceId)