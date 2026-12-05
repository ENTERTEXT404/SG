import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sync_globai as sync
from globai_rules import APPLICATIONS, parse_rules, render, validate


class GlobaiTests(unittest.TestCase):
    def test_voice_merge_has_no_extra_addresses(self):
        payload = {"prefixes": [{"ipv4Prefix": f"8.8.8.{host}/32"} for host in (0, 1, 3)]}
        self.assertEqual(sync.voice_rules(json.dumps(payload)), {
            ("IP-CIDR", "8.8.8.0/31", "no-resolve"),
            ("IP-CIDR", "8.8.8.3/32", "no-resolve"),
        })

    def test_voice_rejects_invalid_or_oversized_networks(self):
        for prefixes in ([], [{"ipv4Prefix": "8.0.0.0/8"}],
                         [{"ipv4Prefix": "8.8.8.1/24"}], [{"ipv4Prefix": "::/64"}]):
            with self.subTest(prefixes=prefixes), self.assertRaises(ValueError):
                sync.voice_rules(json.dumps({"prefixes": prefixes}))

    def test_anthropic_uses_only_inbound(self):
        source = """## Inbound IP addresses

### IPv4

`160.79.104.0/23`

### IPv6

`2607:6bc0::/48`

## Outbound IP addresses

`160.79.104.0/21`
"""
        self.assertEqual(sync.anthropic_rules(source), {
            ("IP-CIDR", "160.79.104.0/23", "no-resolve"),
            ("IP-CIDR6", "2607:6bc0::/48", "no-resolve"),
        })
        with self.assertRaises(ValueError):
            sync.anthropic_rules(source.replace("`2607:6bc0::/48`", "missing"))

    def test_address_growth_is_checked_even_when_rule_count_stays_flat(self):
        old = {("IP-CIDR", "8.8.8.0/32", "no-resolve")}
        fresh = {("IP-CIDR", "8.8.8.0/24", "no-resolve")}
        with self.assertRaisesRegex(ValueError, "address coverage"):
            sync.check_change(old, fresh)

    def test_disallowed_invalid_and_redundant_rules(self):
        for line in ("IP-ASN,123,no-resolve", "DOMAIN-KEYWORD,ai",
                     "DOMAIN,-foo.net", "IP-CIDR,8.8.8.3/24,no-resolve",
                     "IP-CIDR6,8.8.8.0/24,no-resolve"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                parse_rules(line, "test")
        for lines in (
            ["DOMAIN,foo.net"] * 2,
            ["DOMAIN,foo.example.net", "DOMAIN-SUFFIX,example.net"],
            ["IP-CIDR,8.8.8.0/24,no-resolve", "IP-CIDR,8.8.8.1/32,no-resolve"],
        ):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                validate(list(APPLICATIONS) + parse_rules("\n".join(lines), "test"))

    def test_sync_keeps_failed_sources_and_manual_rules(self):
        manual = APPLICATIONS | {("DOMAIN", "manual.example.org")}
        old_aws = ("DOMAIN", "bedrock.us-east-1.amazonaws.com")
        new_aws = ("DOMAIN", "bedrock.us-east-2.amazonaws.com")
        anthropic = {("IP-CIDR", "160.79.104.0/23", "no-resolve")}
        voice = {("IP-CIDR", "8.8.8.8/32", "no-resolve")}
        owned = {"openai_voice": voice, "anthropic_ingress": anthropic, "aws_bedrock": {old_aws}}
        before = render(manual | anthropic | voice | {old_aws})

        def unavailable():
            raise OSError("upstream offline")

        sources = {
            "openai_voice": (sync.VOICE, unavailable),
            "anthropic_ingress": (sync.CLAUDE, lambda: set()),
            "aws_bedrock": (sync.AWS_GENERAL, lambda: {new_aws, ("DOMAIN", "manual.example.org")}),
        }
        with TemporaryDirectory() as directory:
            target = Path(directory) / "GLOBAI.list"
            manifest = Path(directory) / "manifest.json"
            target.write_text(before)
            manifest.write_text(sync.manifest_text(owned))
            with patch.multiple(sync, TARGET=target, MANIFEST=manifest, SOURCES=sources), patch.object(sync, "report"):
                self.assertTrue(sync.sync(manual, owned.copy(), False))
                self.assertEqual(target.read_text(), before)
                self.assertTrue(sync.sync(manual, owned.copy(), True))
                self.assertEqual(target.read_text(), render(manual | anthropic | voice | {new_aws}))
                self.assertEqual(sync.load(), (manual, {**owned, "aws_bedrock": {new_aws}}))
                self.assertTrue(sync.sync(*sync.load(), publish=True))
                self.assertEqual(sync.load(), (manual, {**owned, "aws_bedrock": {new_aws}}))

    def test_upstream_report_preserves_snapshot_on_bad_response(self):
        with TemporaryDirectory() as directory, patch.object(sync, "report") as report:
            snapshot = Path(directory)
            with patch.object(sync, "fetch", return_value="DOMAIN,before.example\n"):
                self.assertFalse(sync.upstream_report(snapshot))
            with patch.object(sync, "fetch", return_value="<html>Bad gateway</html>"):
                self.assertTrue(sync.upstream_report(snapshot))
            self.assertEqual((snapshot / "OverseasAI.list").read_text(), "DOMAIN,before.example\n")
            with patch.object(sync, "fetch", return_value="DOMAIN,after.example\n"):
                self.assertFalse(sync.upstream_report(snapshot))
            self.assertIn("+ DOMAIN,after.example\n- DOMAIN,before.example", report.call_args.args[1])

    def test_dns_temporary_nxdomain_followed_by_success(self):
        result = lambda status: sync.subprocess.CompletedProcess([], 0, stdout=f"status: {status},")
        with patch.object(sync.subprocess, "run", side_effect=[result("NXDOMAIN"), result("NOERROR")]):
            self.assertEqual(sync.dns_status("example.org"), ("example.org", "NOERROR"))
        with patch.object(sync.subprocess, "run", return_value=result("NXDOMAIN")):
            self.assertEqual(sync.dns_status("example.org"), ("example.org", "NXDOMAIN/NXDOMAIN"))
