import unittest

from app.services import exit_routing, google_geo


class GoogleGeoParseTests(unittest.TestCase):
    def test_lang_region_and_play_region(self):
        self.assertEqual(
            google_geo.parse_lang('<html lang="en-IR">'), "en-IR"
        )
        self.assertEqual(google_geo.country_from_lang("en-IR"), "IR")
        self.assertEqual(
            google_geo.parse_play_region(
                '<div class="yVZQTb">Iran (English (United States))</div>'
            ),
            "Iran",
        )

    def test_build_geo_prefers_play_region_then_lang(self):
        self.assertEqual(
            google_geo.build_geo("en", "Singapore")["country"], "SG"
        )
        self.assertEqual(
            google_geo.build_geo("en-IR", "")["country"], "IR"
        )
        self.assertEqual(
            google_geo.build_geo("en-ZA", "South Africa")["country"], "ZA"
        )


class PlayInvariantTests(unittest.TestCase):
    def _node(self, label, google_country):
        return {
            "label": label,
            "outbound": {
                "protocol": "shadowsocks",
                "settings": {
                    "servers": [{"address": "1.2.3.4", "port": 1}]
                },
            },
            "google_geo": {"country": google_country},
            "checks": {"play": 302},
            "coverage": 1,
        }

    def _config(self):
        return {
            "outbounds": [{"tag": "direct", "protocol": "freedom"}],
            "inbounds": [],
        }

    def test_mismatched_play_exit_is_refused(self):
        routing = {
            "services": {
                "play": {"active": "sg", "backups": [], "mode": "oversee"}
            }
        }
        with self.assertRaises(ValueError):
            exit_routing.build_config(
                self._config(), [self._node("sg", "IR")], routing
            )

    def test_unsatisfiable_play_stays_direct(self):
        routing = {
            "services": {
                "play": {
                    "active": None,
                    "backups": [],
                    "mode": "oversee",
                    "unsatisfiable": True,
                }
            }
        }
        cfg = exit_routing.build_config(
            self._config(), [self._node("sg", "IR")], routing
        )
        self.assertFalse(
            any(
                "domain:play.googleapis.com" in (rule.get("domain") or [])
                for rule in cfg["routing"]["rules"]
            )
        )

    def test_matching_play_exit_is_used(self):
        routing = {
            "services": {
                "play": {"active": "sg", "backups": [], "mode": "oversee"}
            }
        }
        cfg = exit_routing.build_config(
            self._config(), [self._node("sg", "SG")], routing
        )
        self.assertTrue(
            any(
                "domain:play.googleapis.com" in (rule.get("domain") or [])
                for rule in cfg["routing"]["rules"]
            )
        )
