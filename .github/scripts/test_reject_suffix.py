"""公共后缀关键词和数据库删除保护回归测试。"""
import io
from contextlib import redirect_stderr
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import guard_reject as g
import update_psl as psl


class KeywordTests(TestCase):
    def test_suffix_keywords(self):
        for word in ('.com', '.NET', '.org', '.cn', '.Co.UK', 'com.au', '.github.io', '.中国', '.a.ck'):
            with self.subTest(word=word), self.assertRaisesRegex(ValueError, '公共后缀作为关键词'):
                g.guard(['DOMAIN-KEYWORD,' + word])

    def test_not_suffix(self):
        for word in ('-ad.sm.cn', 'ads.example.com', 'adserver', '.www.ck'):
            self.assertFalse(g.guard(['DOMAIN-KEYWORD,' + word]))
        self.assertEqual(len(g.guard(['DOMAIN-KEYWORD,ad', 'DOMAIN-KEYWORD,ads'])), 2)


class SnapshotTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / 'snapshot'
        self.digest = Path(temp.name) / 'digest'
        self.old = g.PSL.read_bytes().replace(b'// ===END PRIVATE DOMAINS===',
                b'old.snapshot-test\n// ===END PRIVATE DOMAINS===')
        stamp, _ = psl.inspect(self.old)
        fmt = '%Y-%m-%d_%H-%M-%S_UTC'
        self.new = self.old.replace(stamp.strftime(fmt).encode(),
                                    (stamp + timedelta(days=1)).strftime(fmt).encode())
        self.file.write_bytes(self.old)
        self.digest.write_text(sha256(self.old).hexdigest()+'\n')
        g.suffixes.cache_clear()
        self.addCleanup(g.suffixes.cache_clear)
        for mod in (g, psl):
            mock = patch.multiple(mod, PSL=self.file, DIGEST=self.digest)
            mock.start()
            self.addCleanup(mock.stop)

    def unchanged(self):
        self.assertEqual(self.file.read_bytes(), self.old)
        self.assertEqual(self.digest.read_text().strip(), sha256(self.old).hexdigest())

    def test_protected_deletions(self):
        for name in ('com.au', 'co.jp', 'com.hk', 'com.tw', 'com.sg', 'com.cn', 'github.io', 'com'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, '缺少关键公共后缀：'+name):
                psl.update(self.new.replace(b'\n'+name.encode()+b'\n', b'\n'))
            self.unchanged()

    def test_ordinary_deletion(self):
        data = self.new.replace(b'old.snapshot-test\n', b'')
        log = io.StringIO()
        with redirect_stderr(log):
            summary = psl.update(data)
        self.assertIn('::warning::', log.getvalue())
        self.assertIn('`old.snapshot-test`', summary)
        self.assertEqual(self.file.read_bytes(), data)
        self.assertEqual(self.digest.read_text().strip(), sha256(data).hexdigest())

    def test_candidate_conflict(self):
        with patch.object(psl, 'Path') as rules:
            rules.return_value.read_text.return_value = 'DOMAIN-KEYWORD,.new.snapshot-test'
            data = self.new.replace(b'old.snapshot-test\n', b'new.snapshot-test\n')
            with self.assertRaisesRegex(ValueError, '公共后缀作为关键词'):
                psl.update(data)
        self.unchanged()

    def test_excessive_deletions(self):
        entries = sorted(psl.inspect(self.new)[1] - psl.PROTECTED)[:1200]
        deleted = set(entries)
        data = ''.join(line for line in self.new.decode().splitlines(True)
                       if line.strip() not in deleted).encode()
        with self.assertRaisesRegex(ValueError, '10%|数量'):
            psl.update(data)
        self.unchanged()
