
import unittest
import email
from app.data_integration.email_parser import EmailParser

class TestEmailParser(unittest.TestCase):

    def setUp(self):
        self.parser = EmailParser()

    def test_extract_email_body_with_html_and_images(self):
        # Sample raw email with multipart content (HTML and an embedded image)
        raw_email = """
From: sender@example.com
To: receiver@example.com
Subject: Test email with image
MIME-Version: 1.0
Content-Type: multipart/related; boundary="boundary42"

--boundary42
Content-Type: text/html; charset="us-ascii"

<html><body><h1>Hello</h1><p>This is an email with an embedded image.</p><img src="cid:image1"></body></html>

--boundary42
Content-Type: image/jpeg
Content-ID: <image1>
Content-Disposition: inline
Content-Transfer-Encoding: base64

/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAIBAQIBAQICAgICAgICAwUDAwMDAwYEBAMFBwYHBwcG
BwcICQsJCAgKCAcHCg0KCgsMDAwMBwkODw0MDgsMDAz/2wBDAQICAgMDAwYDAwYMCAcIDAwMDAwM
DAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwz/wAARCAABAAEDASIA
AhotiteUA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQA
AAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3
ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWm
p6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEA
AwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSEx
BhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElK
U1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3
uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD9/KKKK
AP/Z
--boundary42--
"""
        msg = email.message_from_string(raw_email)
        body = self.parser._extract_email_body(msg)

        self.assertIn("<html><body><h1>Hello</h1>", body["html"])
        self.assertEqual(len(body["images"]), 1)
        self.assertEqual(body["images"][0]["content_id"], "image1")
        self.assertTrue(body["images"][0]["data"])

if __name__ == '__main__':
    unittest.main()
