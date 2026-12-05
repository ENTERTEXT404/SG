from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from report_rule_conflicts import (
    category, domain_matches, ip_matches, load_rules, process_matches, report,
)


class RuleConflictsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.index = defaultdict(lambda: defaultdict(list))
        self.errors = []

    def load(self, source, rules):
        path = self.root / f"{source}.list"
        path.write_text("\n".join(rules), encoding="utf-8")
        load_rules(path, source, self.index, self.errors, Counter())

    def check_matches(self, matcher, expected):
        self.assertEqual(self.errors, [], "样本应能顺利解析")
        actual = [(kind, first.raw, second.raw) for kind, first, second in matcher(self.index)]
        self.assertCountEqual(actual, expected, "跨文件重叠及覆盖方向与预期不同")

    def test_domain_match_in_both_directions(self):
        self.load("GLOBAI", [
            "DOMAIN-SUFFIX,qoder.com", "DOMAIN,app.example.org",
            "DOMAIN-SUFFIX,inner.example.org", "DOMAIN,SAME.EXAMPLE",
        ])
        self.load("DIRECT", [
            "DOMAIN-SUFFIX,qoder.com", "DOMAIN,api.qoder.com", "DOMAIN-SUFFIX,example.org",
            "DOMAIN,same.example", "DOMAIN-SUFFIX,notqoder.com",
        ])
        self.check_matches(domain_matches, [
            ("相同域名后缀", "DOMAIN-SUFFIX,qoder.com", "DOMAIN-SUFFIX,qoder.com"),
            ("相同精确域名", "DOMAIN,SAME.EXAMPLE", "DOMAIN,same.example"),
            ("域名后缀覆盖", "DOMAIN-SUFFIX,qoder.com", "DOMAIN,api.qoder.com"),
            ("域名后缀覆盖", "DOMAIN-SUFFIX,example.org", "DOMAIN,app.example.org"),
            ("域名后缀覆盖", "DOMAIN-SUFFIX,example.org", "DOMAIN-SUFFIX,inner.example.org"),
        ])

    def test_same_host_and_overlapping_keywords(self):
        self.load("REJECT", ["DOMAIN-SUFFIX,ababa.example", "DOMAIN-KEYWORD,ABA", "DOMAIN-KEYWORD,ba"])
        self.load("DIRECT", ["DOMAIN,ababa.example", "DOMAIN-SUFFIX,unrelated.example"])
        self.check_matches(domain_matches, [
            ("域名后缀覆盖", "DOMAIN-SUFFIX,ababa.example", "DOMAIN,ababa.example"),
            ("关键词命中已知样本 ababa.example", "DOMAIN-KEYWORD,ABA", "DOMAIN,ababa.example"),
            ("关键词命中已知样本 ababa.example", "DOMAIN-KEYWORD,ba", "DOMAIN,ababa.example"),
        ])

    def test_ip_containment_equality_and_disjoint_networks(self):
        self.load("DIRECT", ["IP-CIDR,10.0.0.0/8", "IP-CIDR,10.1.0.0/16", "IP-CIDR6,2001:db8:1::/48"])
        self.load("GLOBAI", ["IP-CIDR,10.2.0.0/16", "IP-CIDR,11.0.0.0/8", "IP-CIDR6,2001:db8::/32"])
        self.load("ChatGPT-Voice", ["IP-CIDR,10.2.0.0/16,no-resolve"])
        self.check_matches(ip_matches, [
            ("IPv4 网段包含", "IP-CIDR,10.0.0.0/8", "IP-CIDR,10.2.0.0/16"),
            ("IPv4 网段包含", "IP-CIDR,10.0.0.0/8", "IP-CIDR,10.2.0.0/16,no-resolve"),
            ("IPv4 相同网段", "IP-CIDR,10.2.0.0/16", "IP-CIDR,10.2.0.0/16,no-resolve"),
            ("IPv6 网段包含", "IP-CIDR6,2001:db8::/32", "IP-CIDR6,2001:db8:1::/48"),
        ])
        classes = {category(first, second) for _, first, second in ip_matches(self.index)}
        self.assertEqual(classes, {
            "可选语音重叠（预期同策略）", "可选语音重叠（预期不同策略）", "预期不同策略的潜在冲突",
        })

    def test_process_matching_is_case_sensitive_and_path_aware(self):
        self.load("GLOBAI", ["PROCESS-NAME,/Apps/AI.app/", "PROCESS-NAME,agent"])
        self.load("DIRECT", [
            "PROCESS-NAME,agent", "PROCESS-NAME,/Apps/AI.app/Contents/agent",
            "PROCESS-NAME,/Apps/AI.app/Contents/", "PROCESS-NAME,/Apps/AI.app2/bin",
            "PROCESS-NAME,/Apps/ai.app/bin", "PROCESS-NAME,/Apps/AI.app/Contents/*",
        ])
        self.check_matches(process_matches, [
            ("相同进程表达式", "PROCESS-NAME,agent", "PROCESS-NAME,agent"),
            ("进程路径前缀覆盖", "PROCESS-NAME,/Apps/AI.app/", "PROCESS-NAME,/Apps/AI.app/Contents/agent"),
            ("进程路径前缀覆盖", "PROCESS-NAME,/Apps/AI.app/", "PROCESS-NAME,/Apps/AI.app/Contents/"),
            ("进程文件名匹配完整路径", "PROCESS-NAME,agent", "PROCESS-NAME,/Apps/AI.app/Contents/agent"),
        ])

    def test_report_marks_bad_input_separately_and_caps_summary(self):
        self.load("DIRECT", ["DOMAIN-SUFFIX,example.com", "BAD-RULE,x"])
        self.load("REJECT", ["DOMAIN-SUFFIX,example.com"])
        self.load("GLOBAI", [f"DOMAIN,test{i}.example.com" for i in range(30)])
        output, summary = self.root / "report.md", self.root / "summary.md"
        with patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": str(summary)}):
            self.assertEqual(report(self.root, output, "test"), 1)
            self.assertIn("读取失败", output.read_text(encoding="utf-8"))
            self.assertIn("完整明细", summary.read_text(encoding="utf-8"))
            self.assertEqual(summary.read_text(encoding="utf-8").count("→"), 20)
        self.load("DIRECT", ["DOMAIN-SUFFIX,example.com"])
        self.load("ChatGPT-Voice", ["IP-CIDR,10.0.0.0/8"])
        self.assertEqual(report(self.root, output, "test"), 0, "发现重叠时报告应成功")


if __name__ == "__main__":
    unittest.main()
