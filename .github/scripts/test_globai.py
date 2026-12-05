import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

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
        with self.assertRaisesRegex(ValueError, "覆盖的地址数量变化异常"):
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
        owned = {"anthropic_ingress": anthropic, "aws_bedrock": {old_aws}}
        before = render(manual | anthropic | {old_aws})

        def unavailable():
            raise OSError("upstream offline")

        sources = {
            "anthropic_ingress": (sync.CLAUDE, lambda: set()),
            "aws_bedrock": (sync.AWS_GENERAL, lambda: {new_aws, ("DOMAIN", "manual.example.org")}),
        }
        with TemporaryDirectory() as directory:
            target = Path(directory) / "GLOBAI.list"
            manifest = Path(directory) / "manifest.json"
            target.write_text(before)
            manifest.write_text(sync.manifest_text(owned))
            voice_target = Path(directory) / "ChatGPT-Voice.list"
            voice_target.write_text(render(voice))
            with patch.multiple(sync, TARGET=target, MANIFEST=manifest, VOICE_TARGET=voice_target,
                                SOURCES=sources), patch.object(sync, "report"):
                with patch.object(sync, "fetch", side_effect=unavailable):
                    self.assertTrue(sync.sync(manual, owned.copy(), voice, False))
                    self.assertEqual(target.read_text(), before)
                    self.assertTrue(sync.sync(manual, owned.copy(), voice, True))
                globai = manual | anthropic | {new_aws}
                self.assertEqual(target.read_text(), render(globai))
                self.assertEqual(sync.load_voice(globai), voice)
                self.assertEqual(sync.load(), (manual, {**owned, "aws_bedrock": {new_aws}}))

                payload = json.dumps({"prefixes": [{"ipv4Prefix": "8.8.8.9/32"}]})
                with patch.object(sync, "fetch", return_value=payload):
                    self.assertTrue(sync.sync(*sync.load(), voice, publish=True))
                new_voice = {("IP-CIDR", "8.8.8.9/32", "no-resolve")}
                self.assertEqual(sync.load_voice(globai), new_voice)
                self.assertEqual(target.read_text(), render(globai))

                # A no-op must not write rules or ownership even if another source fails.
                write = Mock(side_effect=AssertionError("unexpected write"))
                with patch.object(sync, "fetch", return_value=payload), patch.object(Path, "write_text", write):
                    self.assertTrue(sync.sync(*sync.load(), new_voice, publish=True))
                write.assert_not_called()

                target.write_text(render(globai | new_voice))
                with self.assertRaisesRegex(ValueError, "必须归属 Anthropic"):
                    sync.load()

    def test_voice_file_must_be_ip_only_and_have_no_overlap(self):
        with TemporaryDirectory() as directory:
            voice_target = Path(directory) / "ChatGPT-Voice.list"
            with patch.object(sync, "VOICE_TARGET", voice_target):
                for text in (
                    "DOMAIN,voice.example.org\n",
                    "IP-CIDR,8.8.8.8/32,no-resolve\n" * 2,
                    "IP-CIDR,160.79.104.1/32,no-resolve\n",
                    "IP-CIDR,8.8.8.8/32\n",
                    "",
                ):
                    with self.subTest(text=text), self.assertRaises(ValueError):
                        voice_target.write_text(text)
                        sync.load_voice(APPLICATIONS | {("IP-CIDR", "160.79.104.0/23", "no-resolve")})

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
