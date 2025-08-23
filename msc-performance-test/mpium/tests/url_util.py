import unittest
from  mmpium.lib import url_util

class UrlUtilTest(unittest.TestCase):
    def test_url(self):
        updated_url = url_util.update_query_args("http://mmpium-server.sankuai.com", ["key", "value"])
        self.assertEqual(updated_url, "http://mmpium-server.sankuai.com?key=value")