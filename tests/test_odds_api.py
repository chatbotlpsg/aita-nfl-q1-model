import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from nfl_q1.odds_api import (CreditGuardError, OddsApiClient, OddsApiError, estimate_cost,
                             load_api_key, parse_dotenv, save_snapshot)

KEY = "k" * 28 + "ABCD"


class FakeTransport:
    def __init__(self, status=200, body=b"[]", headers=None):
        self.status, self.body = status, body
        self.headers = headers if headers is not None else {
            "x-requests-remaining": "490", "x-requests-used": "10", "x-requests-last": "0"}
        self.urls = []

    def __call__(self, url, timeout):
        self.urls.append(url)
        return self.status, self.headers, self.body


class DotenvTests(unittest.TestCase):
    def test_parse(self):
        vals = parse_dotenv('#comment\n\nodds_api=abc123\nexport B="q #x"\nC=v # note\nbad line\n')
        self.assertEqual(vals, {"odds_api": "abc123", "B": "q #x", "C": "v"})

    def test_key_names_and_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("#notevenllc\nodds_api=FILEKEY\n")
            self.assertEqual(load_api_key(env, {})[0], "FILEKEY")
            self.assertEqual(load_api_key(env, {"ODDS_API_KEY": "ENVKEY"})[0], "ENVKEY")
            env.write_text("ODDS_API_KEY=\n")
            with self.assertRaises(OddsApiError):
                load_api_key(env, {})

    def test_missing_file(self):
        with self.assertRaises(OddsApiError):
            load_api_key(Path("does-not-exist.env"), {})


class CostTests(unittest.TestCase):
    def test_costs(self):
        self.assertEqual(estimate_cost("sports"), 0)
        self.assertEqual(estimate_cost("events"), 0)
        self.assertEqual(estimate_cost("event_odds", "spreads_q1", "us"), 1)
        self.assertEqual(estimate_cost("event_odds", "spreads_q1,totals_q1", "us,us2"), 4)
        self.assertEqual(estimate_cost("historical_events"), 1)
        self.assertEqual(estimate_cost("historical_event_odds", "spreads_q1", "us"), 10)
        with self.assertRaises(ValueError):
            estimate_cost("event_odds", "spreads_q1,spreads_q1", "us")


class ClientTests(unittest.TestCase):
    def test_free_call_sends_key_in_query_only(self):
        t = FakeTransport(body=json.dumps([{"key": "americanfootball_nfl", "active": True}]).encode())
        r = OddsApiClient(KEY, transport=t).sports()
        self.assertEqual(parse_qs(urlparse(t.urls[0]).query)["apiKey"], [KEY])
        self.assertNotIn("apiKey", r.params)
        self.assertEqual(r.quota.remaining, 490)
        self.assertEqual(r.estimated_cost, 0)

    def test_paid_call_refused_without_execute_or_budget(self):
        t = FakeTransport()
        c = OddsApiClient(KEY, transport=t)
        with self.assertRaises(CreditGuardError):
            c.historical_event_odds("e1", "2025-09-07T16:00:00Z", "spreads_q1", "us",
                                    max_credits=100, allow_paid=False)
        with self.assertRaises(CreditGuardError):
            c.historical_event_odds("e1", "2025-09-07T16:00:00Z", "spreads_q1", "us",
                                    max_credits=9, allow_paid=True)
        self.assertEqual(t.urls, [], "guard must refuse before any request is sent")

    def test_paid_call_refused_when_quota_too_low(self):
        t = FakeTransport(headers={"x-requests-remaining": "5"})
        c = OddsApiClient(KEY, transport=t)
        c.sports()
        with self.assertRaises(CreditGuardError):
            c.historical_event_odds("e1", "2025-09-07T16:00:00Z", "spreads_q1", "us",
                                    max_credits=10, allow_paid=True)
        self.assertEqual(len(t.urls), 1)

    def test_errors_never_contain_key(self):
        t = FakeTransport(status=401, body=f'{{"message":"bad key {KEY}"}}'.encode())
        with self.assertRaises(OddsApiError) as cm:
            OddsApiClient(KEY, transport=t).sports()
        self.assertNotIn(KEY, str(cm.exception))
        self.assertIn("401", str(cm.exception))

    def test_snapshot_provenance_without_key(self):
        body = json.dumps({"id": "e1", "bookmakers": []}).encode()
        t = FakeTransport(body=body, headers={"x-requests-remaining": "480", "x-requests-last": "10"})
        r = OddsApiClient(KEY, transport=t).historical_event_odds(
            "e1", "2025-09-07T16:00:00Z", "spreads_q1", "us", max_credits=10, allow_paid=True)
        with tempfile.TemporaryDirectory() as tmp:
            meta_path = save_snapshot(r, Path(tmp))
            meta = json.loads(meta_path.read_text())
            raw = (meta_path.parent / meta["raw_file"]).read_bytes()
            self.assertEqual(raw, body)
            self.assertEqual(meta["raw_sha256"], r.sha256)
            self.assertEqual(meta["capture_type"], "historical_snapshot")
            self.assertEqual(meta["quota"]["last"], 10)
            for p in Path(tmp).rglob("*"):
                if p.is_file():
                    self.assertNotIn(KEY, p.read_text())
            with self.assertRaises(FileExistsError):
                save_snapshot(r, Path(tmp))


class SlateTests(unittest.TestCase):
    def test_chicago_dst_and_sunday_night_boundary(self):
        from nfl_q1.odds_api import events_on_chicago_date, parse_utc, to_chicago
        self.assertEqual(to_chicago(parse_utc("2026-12-07T01:20:00Z"))[1], "CST")
        self.assertEqual(to_chicago(parse_utc("2026-09-13T17:00:00Z"))[0].hour, 12)  # CDT
        evs = [{"commence_time": t} for t in (
            "2026-12-06T18:00:00Z",  # Sun noon CT
            "2026-12-07T01:20:00Z",  # Sun 7:20 pm CT (SNF), Monday in UTC
            "2026-12-08T01:15:00Z",  # Mon night
            "2026-12-04T01:15:00Z")]  # Thu night
        self.assertEqual(len(events_on_chicago_date(evs, "2026-12-06")), 2)

    def test_flatten_keeps_quotes_exact(self):
        from nfl_q1.odds_api import flatten_event_odds
        data = {"id": "e1", "commence_time": "2026-12-06T18:00:00Z", "home_team": "H", "away_team": "A",
                "bookmakers": [{"key": "bk", "last_update": "2026-12-03T00:00:00Z", "markets": [
                    {"key": "spreads_q1", "outcomes": [{"name": "H", "price": -115, "point": -0.5},
                                                       {"name": "A", "price": -105, "point": 0.5}]},
                    {"key": "h2h_q1", "outcomes": [{"name": "H", "price": 120}]}]}]}
        rows = flatten_event_odds(data, "2026-12-03T00:00:01Z", "abc")
        self.assertEqual(len(rows), 3)
        self.assertEqual((rows[0]["point"], rows[0]["american_odds"]), (-0.5, -115))
        self.assertEqual(rows[2]["point"], "")
        self.assertTrue(all(r["capture_type"] == "pregame_snapshot" and r["period"] == "Q1" for r in rows))
        late = flatten_event_odds(data, "2026-12-06T18:05:00Z", "abc")
        self.assertTrue(all(r["capture_type"] == "POST_KICK" for r in late))


if __name__ == "__main__":
    unittest.main()
