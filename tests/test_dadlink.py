"""Tests unitaires et API pour DadLink-Downloader."""

import json
import threading
import unittest
from urllib.request import Request, urlopen

from dadlink.engine import BatchDownloadManager, sanitize_filename
from dadlink.parser import extract_links, detect_platform
from dadlink.server import create_server


class TestParser(unittest.TestCase):
    def test_whatsapp_chat_extraction(self):
        sample = """
        [12/09 18:40] Papa : Regarde ça https://vm.tiktok.com/ZN8d87oT8/,
        [12/09 18:41] Papa : https://www.facebook.com/share/v/1GRdVTCEPJ/
        [12/09 18:42] Papa : doublon https://vm.tiktok.com/ZN8d87oT8/
        [12/09 18:43] Papa : formulaire https://docs.google.com/forms/d/e/1FAIpQL/viewform
        [12/09 18:44] Papa : https://www.instagram.com/reel/Dbvxjm0q9Uk/)
        [12/09 18:45] Papa : https://youtu.be/dQw4w9WgXcQ.
        """
        result = extract_links(sample)
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual(result["ignored"], 1)
        self.assertEqual(result["counts"]["tiktok"], 1)
        self.assertEqual(result["counts"]["facebook"], 1)
        self.assertEqual(result["counts"]["instagram"], 1)
        self.assertEqual(result["counts"]["youtube"], 1)
        urls = [item["url"] for item in result["links"]]
        self.assertIn("https://vm.tiktok.com/ZN8d87oT8/", urls)
        self.assertIn("https://www.instagram.com/reel/Dbvxjm0q9Uk/", urls)
        self.assertIn("https://youtu.be/dQw4w9WgXcQ", urls)

    def test_detect_platform(self):
        self.assertEqual(detect_platform("https://fb.watch/abc123/"), "facebook")
        self.assertEqual(detect_platform("https://vt.tiktok.com/xyz/"), "tiktok")
        self.assertEqual(detect_platform("https://example.com/page"), "other")

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename('test:video*?"<>|'), "test_video______")


class TestLocalServer(unittest.TestCase):
    def setUp(self):
        self.manager = BatchDownloadManager(default_output_dir="Videos_Telechargees_Test")
        self.server = create_server(self.manager, port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_get_index_and_state(self):
        with urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("DadLink-Downloader", html)

        with urlopen(f"http://127.0.0.1:{self.port}/api/state") as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertFalse(data["running"])
            self.assertIn("ffmpeg_available", data)

    def test_parse_endpoint(self):
        payload = json.dumps({"text": "Video https://vm.tiktok.com/ZN8d87oT8/"}).encode("utf-8")
        req = Request(
            f"http://127.0.0.1:{self.port}/api/parse",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["total"], 1)
            self.assertEqual(data["links"][0]["platform"], "tiktok")


if __name__ == "__main__":
    unittest.main()
