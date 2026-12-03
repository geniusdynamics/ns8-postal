#
# Copyright (C) 2026 Genius Dynamics
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Unit tests of imageroot/pypkg/maildns.py (no NS8 needed)"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "imageroot", "pypkg"))

import maildns  # noqa: E402


class FakeRedis:
    def __init__(self, values=None):
        self.values = values or {}
        self.published = []

    def get(self, key):
        return self.values.get(key)

    def publish(self, channel, message):
        self.published.append((channel, json.loads(message)))


class FakeDnsHelper:
    """has-zone / get-records / apply-changes of one zone"""

    def __init__(self, zone="example.org", records=None, allowed=True, access="write"):
        self.zone = zone
        self.records = records or []
        self.allowed = allowed
        self.access = access
        self.calls = []

    def __call__(self, agent_id, action, data, extra=None):
        self.calls.append((action, data))
        if action == "has-zone":
            name = data["name"]
            managed = name == self.zone or name.endswith("." + self.zone)
            return {"exit_code": 0, "output": {"managed": managed, "zone": self.zone if managed else "",
                                               "allowed": self.allowed, "access": self.access}}
        if action == "get-records":
            return {"exit_code": 0, "output": {"records": list(self.records)}}
        if action == "apply-changes":
            if not data.get("dry_run"):
                for r in data.get("remove", []):
                    self.records.remove(r)
                self.records.extend(data.get("add", []))
            return {"exit_code": 0, "output": {"dry_run": data.get("dry_run", False)}}
        return {"exit_code": 1, "output": [{"error": "invalid_request"}]}


def domain(name="example.org", tenant=""):
    return {"domain": name, "tenant": tenant, "records": maildns.mail_records(
        name, "mail.example.org", spf="v=spf1 mx -all", dkim=[("dkim", "v=DKIM1; k=rsa; p=AAAA")],
        dmarc=maildns.dmarc_value("none", maildns.mailto("dmarc@reports.example.net")), autoconfig=True)}


class TestRecords(unittest.TestCase):
    def test_mail_records(self):
        recs = {(r["check"], r["type"], r["name"]): r for r in domain()["records"]}
        self.assertEqual(recs[("mx", "MX", "example.org")]["value"], "10 mail.example.org")
        self.assertEqual(recs[("dkim", "TXT", "dkim._domainkey.example.org")]["policy"], "replace")
        self.assertEqual(recs[("dmarc", "TXT", "_dmarc.example.org")]["value"],
                         "v=DMARC1; p=none; rua=mailto:dmarc@reports.example.net")
        self.assertIn(("autoconfig", "SRV", "_autodiscover._tcp.example.org"), recs)

    def test_mailto(self):
        self.assertEqual(maildns.mailto("a@x.org, b@y.org"), "mailto:a@x.org,mailto:b@y.org")
        self.assertEqual(maildns.mailto(""), "")

    def test_dnshelper_form(self):
        self.assertEqual(maildns.to_dnshelper("MX", "10 mail.example.org"), "10 mail.example.org.")
        self.assertEqual(maildns.to_dnshelper("SRV", "0 1 443 h.example.org"), "0 1 443 h.example.org.")
        self.assertEqual(maildns.to_dnshelper("CNAME", "h.example.org"), "h.example.org.")
        self.assertEqual(maildns.relative("example.org", "example.org"), "@")
        self.assertEqual(maildns.relative("_dmarc.sub.example.org", "example.org"), "_dmarc.sub")
        self.assertIsNone(maildns.relative("example.net", "example.org"))


class TestSettings(unittest.TestCase):
    def test_env_round_trip(self):
        env = {}
        settings = maildns.merge_settings(maildns.settings_from_env({}),
                                          {"dns_publish": True, "parsedmarc_module": "parsedmarc1"})
        maildns.store_settings(lambda k, v: env.__setitem__(k, str(v)), settings)
        self.assertEqual(env["MAILDNS_DNS_PUBLISH"], "True")
        again = maildns.settings_from_env(env)
        self.assertTrue(again["dns_publish"])
        self.assertEqual(again["parsedmarc_module"], "parsedmarc1")
        self.assertEqual(again["dmarc_policy"], "none")
        # Left out: kept
        self.assertTrue(maildns.merge_settings(again, {"dmarc_tenant": "Acme"})["dns_publish"])

    def test_validation(self):
        errors = maildns.validation_errors({"parsedmarc_module": "parsedmarc", "dmarc_policy": "strict",
                                            "dmarc_rua": "dmarc@reports.example.net, not-an-address",
                                            "dmarc_tenant": "Acme Corp"})
        self.assertEqual([e[1] for e in errors],
                         ["invalid_module_id", "invalid_dmarc_policy", "invalid_report_address"])
        self.assertEqual(maildns.validation_errors({"tls_rpt_rua": "https://tls.example.net/v1"}), [])

    def test_report_addresses(self):
        def runner(agent_id, action, data, extra=None):
            self.assertEqual((agent_id, action), ("module/parsedmarc1", "get-configuration"))
            return {"exit_code": 0, "output": {"report_addresses": {"dmarc": "dmarc@r.example.net",
                                                                    "tls": "tls@r.example.net"}}}
        settings = dict(maildns.SETTINGS, parsedmarc_module="parsedmarc1", dmarc_rua="own@example.org")
        self.assertEqual(maildns.report_addresses(settings, runner),
                         ("mailto:own@example.org", "mailto:tls@r.example.net"))
        self.assertEqual(maildns.report_addresses(dict(maildns.SETTINGS), runner), ("", ""))
        settings["tls_rpt_rua"] = "none"
        self.assertEqual(maildns.report_addresses(settings, runner), ("mailto:own@example.org", ""))
        self.assertEqual(maildns.validation_errors({"tls_rpt_rua": "none"}), [])


class TestPlan(unittest.TestCase):
    def test_empty_zone_adds_everything(self):
        remove, add, results = maildns.plan_zone("example.org", domain()["records"], [])
        self.assertEqual(remove, [])
        self.assertEqual(len(add), len(domain()["records"]))
        self.assertTrue(all(r["status"] == "added" for r in results))
        mx = [a for a in add if a["type"] == "MX"][0]
        self.assertEqual(mx, {"name": "@", "type": "MX", "data": "10 mail.example.org."})

    def test_hand_written_spf_and_dmarc_are_kept(self):
        existing = [
            {"name": "@", "type": "TXT", "data": "v=spf1 include:other.example -all"},
            {"name": "@", "type": "TXT", "data": "google-site-verification=abc"},
            {"name": "_dmarc", "type": "TXT", "data": "v=DMARC1; p=reject"},
            {"name": "@", "type": "MX", "data": "10 mail.example.org."},
        ]
        remove, add, results = maildns.plan_zone("example.org", domain()["records"], existing)
        status = {r["check"]: r["status"] for r in results}
        self.assertEqual(status["spf"], "differs")
        self.assertEqual(status["dmarc"], "differs")
        self.assertEqual(status["mx"], "in_sync")
        self.assertEqual(remove, [])
        self.assertNotIn("TXT@", {a["type"] + a["name"] for a in add})

    def test_dkim_is_replaced(self):
        existing = [{"name": "dkim._domainkey", "type": "TXT", "data": "v=DKIM1; k=rsa; p=OLD"}]
        recs = [r for r in domain()["records"] if r["check"] == "dkim"]
        remove, add, results = maildns.plan_zone("example.org", recs, existing)
        self.assertEqual(remove, existing)
        self.assertEqual(add, [{"name": "dkim._domainkey", "type": "TXT", "data": "v=DKIM1; k=rsa; p=AAAA"}])
        self.assertEqual(results[0]["status"], "replaced")

    def test_dkim_in_sync_with_quotes(self):
        existing = [{"name": "dkim._domainkey", "type": "TXT", "data": '"v=DKIM1; k=rsa; " "p=AAAA"'}]
        recs = [r for r in domain()["records"] if r["check"] == "dkim"]
        remove, add, results = maildns.plan_zone("example.org", recs, existing)
        self.assertEqual((remove, add, results[0]["status"]), ([], [], "in_sync"))

    def test_manual_records_are_not_written(self):
        recs = [maildns.record("mx", "MX", "example.org", "10 postal.example.org", "incoming", policy="manual")]
        self.assertEqual(maildns.plan_zone("example.org", recs, []), ([], [], []))

    def test_cname_conflict(self):
        existing = [{"name": "autoconfig", "type": "A", "data": "192.0.2.1"}]
        recs = [r for r in domain()["records"] if r["type"] == "CNAME"]
        _, add, results = maildns.plan_zone("example.org", recs, existing)
        self.assertEqual(results[0]["status"], "conflict")
        self.assertEqual([a["name"] for a in add], ["autodiscover"])


class TestPublishAndSync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "mail-domains.json")

    def test_publish_unmanaged_and_not_permitted(self):
        helper = maildns.DnsHelper("module/dnshelper1", FakeDnsHelper(zone="example.com"))
        report = maildns.publish(helper, [domain()])
        self.assertEqual(report["example.org"]["status"], "unmanaged")
        helper = maildns.DnsHelper("module/dnshelper1", FakeDnsHelper(allowed=False, access="none"))
        report = maildns.publish(helper, [domain()])
        self.assertEqual(report["example.org"]["status"], "not_permitted")

    def test_publish_dry_run_writes_nothing(self):
        fake = FakeDnsHelper()
        report = maildns.publish(maildns.DnsHelper("module/dnshelper1", fake), [domain()], dry_run=True)
        self.assertEqual(report["example.org"]["status"], "dry_run")
        self.assertEqual(fake.records, [])

    def test_sync_event_and_publish(self):
        rdb = FakeRedis({"cluster/default_instance/dnshelper": "dnshelper1"})
        fake = FakeDnsHelper()
        settings = {"parsedmarc_module": "parsedmarc1", "dns_publish": True}
        state = maildns.sync([domain(tenant="Acme")], settings, rdb, "module/mailcow1", "mailcow1", fake,
                             now=1000, path=self.path)
        self.assertEqual(rdb.published[0][0], "module/mailcow1/event/dmarc-domains-changed")
        self.assertEqual(rdb.published[0][1], {"module_id": "mailcow1", "parsedmarc_module": "parsedmarc1",
                                               "domains": [{"domain": "example.org", "tenant": "Acme"}]})
        self.assertEqual(state["dns"]["domains"]["example.org"]["status"], "published")
        self.assertTrue(fake.records)
        # Nothing changed: no event, no dnshelper call
        calls = len(fake.calls)
        maildns.sync([domain(tenant="Acme")], settings, rdb, "module/mailcow1", "mailcow1", fake,
                     now=2000, path=self.path)
        self.assertEqual(len(rdb.published), 1)
        self.assertEqual(len(fake.calls), calls)
        # A day later: published again, and in sync
        state = maildns.sync([domain(tenant="Acme")], settings, rdb, "module/mailcow1", "mailcow1", fake,
                             now=1000 + 86400, path=self.path)
        self.assertEqual(state["dns"]["domains"]["example.org"]["status"], "in_sync")
        # Another tenant: a new event
        maildns.sync([domain(tenant="Other")], settings, rdb, "module/mailcow1", "mailcow1", fake,
                     now=1000 + 86400, path=self.path)
        self.assertEqual(len(rdb.published), 2)

    def test_sync_without_dnshelper(self):
        rdb = FakeRedis()
        state = maildns.sync([domain()], {"dns_publish": True}, rdb, "module/m1", "m1", FakeDnsHelper(),
                             now=1, path=self.path)
        self.assertEqual(state["dns"]["domains"]["example.org"]["detail"], "dnshelper_missing")

    def test_list_domains_output(self):
        rdb = FakeRedis()
        state = maildns.sync([domain()], {}, rdb, "module/m1", "m1", FakeDnsHelper(), now=1, path=self.path)
        out = maildns.list_domains_output(state, {})
        self.assertEqual(out["domains"][0]["domain"], "example.org")
        self.assertFalse(out["dns_publish"])
        self.assertNotIn("dns", out["domains"][0])
        self.assertEqual(out["settings"]["dmarc_policy"], "none")


if __name__ == "__main__":
    unittest.main()
