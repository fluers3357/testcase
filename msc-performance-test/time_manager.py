import time
import monitor
from util.singleton import *
    
@singleton
class TimeManager():
    def __init__(self):
        pass

    def init_time(self):
        self.start_time = int(round(time.time() * 1000))
        self.execute_time = 0

    def add_execute_time(self, duration):
        self.execute_time = self.execute_time + duration
    
    def report_time(self):
        end_time = int(round(time.time() * 1000))
        all_time = end_time - self.start_time
        prepare_time = all_time - self.execute_time
        monitor.report_duration("execute_all_time", duration=all_time)
        monitor.report_duration("execute_prepare_time", duration=prepare_time)
    