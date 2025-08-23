import uiautomator2 as u2

class ATXDriver:
    def __init__(self, serial):
        self.serial = serial
        self.device = u2.connect(serial)