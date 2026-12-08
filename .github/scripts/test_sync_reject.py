from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError


REF_URL = "https://api.github.com/repos/TG-Twilight/AWAvenue-Ads-Rule/git/ref/heads/main"
RAW_ROOT = "https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule"
SHA = "a1" * 20
RULE_URL = f"{RAW_ROOT}/{SHA}/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list"
OLD_RULES = b"DOMAIN,old.example\n"
NEW_RULES = b"DOMAIN,new.example\n"


class RejectSyncTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        workflow = Path(__file__).resolve().parents[1] / "workflows" / "AT.yml"
        heredoc = workflow.read_text(encoding="utf-8").split("<<'PYTHON'\n", 1)[1]
        script = dedent(heredoc.split("\n          PYTHON\n", 1)[0])
        temp = stack.enter_context(TemporaryDirectory())
        self.target = Path(temp) / "REJECT.list"
        self.target.write_bytes(OLD_RULES)
        self.summary = Path(temp) / "summary.md"
        # 直接运行工作流中预览和发布共用的 Python 入口。
        stack.enter_context(patch.dict(os.environ, {
            "REJECT_AWAVENUE_REF_URL": REF_URL,
            "REJECT_AWAVENUE_RAW_URL": RAW_ROOT,
            "DIRECT_LOYALSOLDIER_REF_URL": "unused",
            "DIRECT_LOYALSOLDIER_RAW_URL": "unused",
            "DIRECT_SUKKA_IPV4_URL": "unused",
            "DIRECT_OONI_URL": "unused",
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "RUNNER_TEMP": temp,
        }))
        self.sync = {"__name__": "sync_rules"}
        exec(compile(script, str(workflow), "exec"), self.sync)
        self.sync["REJECT"] = self.target
        self.stderr = stack.enter_context(redirect_stderr(StringIO()))
        stack.enter_context(redirect_stdout(StringIO()))

    def run_sync(self, mode, responses):
        download = Mock(side_effect=responses)
        with patch.object(sys, "argv", ["sync", mode, "REJECT"]), patch.dict(self.sync, urlopen=download):
            status = self.sync["main"]()
        return status, [call.args[0] for call in download.call_args_list]

    def test_sha_download_in_preview_and_publish(self):
        for mode in ("preview", "publish"):
            with self.subTest(mode=mode):
                status, requests = self.run_sync(mode, [
                    BytesIO(json.dumps({"object": {"sha": SHA}}).encode()),
                    BytesIO(b"#Total lines: 1\n" + NEW_RULES),
                ])
                self.assertEqual(status, 0)
                self.assertEqual([request.full_url for request in requests], [REF_URL, RULE_URL])
                self.assertEqual(requests[0].get_header("Cache-control"), "no-cache")
                if mode == "preview":
                    self.assertEqual(self.target.read_bytes(), OLD_RULES)
                    self.assertEqual(self.target.with_name("sg-preview-reject.list").read_bytes(), NEW_RULES)
                else:
                    self.assertEqual(self.target.read_bytes(), NEW_RULES)
        self.assertIn(RULE_URL, self.summary.read_text(encoding="utf-8"))

    def test_failures_keep_published_rules(self):
        for stage, revision, download, urls in (
            ("读取版本", HTTPError(REF_URL, 403, "Forbidden", {}, None), None, [REF_URL]),
            ("读取版本", b'{"object":{"sha":123}}', None, [REF_URL]),
            ("读取版本", b'{"object":{"sha":"main"}}', None, [REF_URL]),
            ("下载规则", None, HTTPError(RULE_URL, 404, "Not Found", {}, None), [REF_URL, RULE_URL]),
            ("校验规则", None, b"#Total lines: 2\n" + NEW_RULES, [REF_URL, RULE_URL]),
        ):
            with self.subTest(stage=stage, revision=revision, download=download):
                if revision is None:
                    revision = json.dumps({"object": {"sha": SHA}}).encode()
                responses = [BytesIO(item) if isinstance(item, bytes) else item
                             for item in (revision, download) if item is not None]
                self.stderr.seek(0)
                self.stderr.truncate()
                status, requests = self.run_sync("publish", responses)
                self.assertEqual(status, 1)
                self.assertEqual([request.full_url for request in requests], urls)
                self.assertIn(stage, self.stderr.getvalue())
                self.assertEqual(self.target.read_bytes(), OLD_RULES)


if __name__ == "__main__":
    unittest.main()
