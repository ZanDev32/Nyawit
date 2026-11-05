import base64
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_module():
    spec = importlib.util.spec_from_file_location(
        "exit_bench", ROOT / "tools" / "exit_bench.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exit_bench = load_module()


class ParseSSUriTests(unittest.TestCase):
    def test_sip002_base64_userinfo(self):
        creds = base64.b64encode(b"aes-128-gcm:secret").decode()
        parsed = exit_bench.parse_ss_uri(
            f"ss://{creds}@198.51.100.7:8388#Tokyo"
        )
        self.assertEqual(parsed, ("aes-128-gcm", "secret", "198.51.100.7", 8388))

    def test_legacy_whole_body_base64(self):
        body = base64.b64encode(
            b"chacha20-ietf-poly1305:pw@203.0.113.9:443"
        ).decode()
        parsed = exit_bench.parse_ss_uri(f"ss://{body}#Legacy")
        self.assertEqual(
            parsed, ("chacha20-ietf-poly1305", "pw", "203.0.113.9", 443)
        )

    def test_plain_userinfo(self):
        parsed = exit_bench.parse_ss_uri(
            "ss://aes-256-gcm:pw@192.0.2.1:4444#Plain"
        )
        self.assertEqual(parsed, ("aes-256-gcm", "pw", "192.0.2.1", 4444))

    def test_plugin_uris_are_skipped(self):
        creds = base64.b64encode(b"aes-128-gcm:secret").decode()
        uri = (
            f"ss://{creds}@198.51.100.7:8388"
            "?plugin=obfs-local%3Bobfs%3Dhttp#Name"
        )
        self.assertIsNone(exit_bench.parse_ss_uri(uri))

    def test_invalid_port_is_rejected(self):
        creds = base64.b64encode(b"aes-128-gcm:secret").decode()
        self.assertIsNone(
            exit_bench.parse_ss_uri(f"ss://{creds}@198.51.100.7:0")
        )


class MergeTests(unittest.TestCase):
    def test_duplicate_servers_are_collapsed_in_order(self):
        first = {
            "label": "current",
            "outbound": exit_bench.outbound_for(
                "aes-128-gcm", "one", "198.51.100.7", 8388
            ),
        }
        duplicate = {
            "label": "saved-0",
            "outbound": exit_bench.outbound_for(
                "aes-128-gcm", "two", "198.51.100.7", 8388
            ),
        }
        other = {
            "label": "saved-1",
            "outbound": exit_bench.outbound_for(
                "aes-128-gcm", "three", "198.51.100.8", 443
            ),
        }
        merged = exit_bench.merge_candidates([first], [duplicate, other])
        self.assertEqual([item["label"] for item in merged], ["current", "saved-1"])

    def test_same_host_different_port_is_distinct(self):
        one = {
            "label": "a",
            "outbound": exit_bench.outbound_for("m", "p", "198.51.100.7", 8388),
        }
        two = {
            "label": "b",
            "outbound": exit_bench.outbound_for("m", "p", "198.51.100.7", 443),
        }
        self.assertEqual(len(exit_bench.merge_candidates([one, two])), 2)


if __name__ == "__main__":
    unittest.main()
