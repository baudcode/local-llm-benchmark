import unittest

from llm_bench.privacy import findings


class PrivacyTests(unittest.TestCase):
    def test_sensitive_data(self):
        for value in ("/mnt/disk/models", "/home/example", "192.168.1.1", "10.0.0.1",
                      "172.16.0.2", "https://user:pass@example.org", "https://example.org/?token=value",
                      'base_url = "http://machine:8080"', "user@example.org", "API_KEY=example"):
            with self.subTest(value=value):
                issues = list(findings(value))
                self.assertTrue(issues)
                self.assertNotIn(value, str(issues))

    def test_public_examples(self):
        for value in ('base_url = "http://127.0.0.1:8080/v1"', "123+user@users.noreply.github.com",
                      "https://example.org/file?download=1", 'version = "10.3.7.77"'):
            self.assertFalse(list(findings(value)))
