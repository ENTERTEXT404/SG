"""验证数量保护、手动名单优先级及整理行为。"""
import unittest
from sync_reject import apply_rules, check_count, parse, optimize


class Rules(unittest.TestCase):
    def test_threshold(self):
        for n in (70, 100, 130):
            check_count(n, 100, '')
        for n in (69, 131):
            with self.assertRaises(ValueError):
                check_count(n, 100, '')
            check_count(n, 100, str(n))
            with self.assertRaises(ValueError):
                check_count(n, 100, '99')
        with self.assertRaises(ValueError):
            check_count(0, 100, '0')

    def test_validation(self):
        for rule in ('DOMIAN,a.com', 'IP-CIDR,1.2.3.4/33', 'IP-CIDR,1.2.3.4/32,no-reslove',
                     'DOMAIN,a..com', 'IP-CIDR6,1.2.3.4/32', 'DOMAIN,a.com,no-resolve'):
            with self.assertRaisesRegex(ValueError, '名单 第 2 行'):
                parse('# 注释\n' + rule, '名单')
        with self.assertRaises(ValueError):
            parse('DOMAIN,a.com => DOMAIN,b.com\nDOMAIN,a.com => DOMAIN,c.com', '名单', True)

    def test_priority(self):
        a, b, c = ('DOMAIN,' + name + '.test' for name in 'abc')
        fixes = parse(f'{a} => {b}', '名单', True)
        self.assertEqual(apply_rules([a], [a], {a}, fixes), ([a], {a}, set()))
        self.assertEqual(apply_rules([a], [], {b}, fixes), ([], {b}, {a}))
        self.assertEqual(apply_rules([a], [], {}, fixes), ([b], set(), {a}))
        for rule in (b, c):
            self.assertEqual(apply_rules([rule], [], {}, fixes), ([rule], set(), set()))

    def test_ip_containment(self):
        for parent, child, neighbor in [
            ('IP-CIDR,192.0.2.0/31', 'IP-CIDR,192.0.2.1/32', 'IP-CIDR,192.0.2.2/31'),
            ('IP-CIDR6,2001:db8::/127', 'IP-CIDR6,2001:db8::1/128', 'IP-CIDR6,2001:db8::2/127'),
        ]:
            self.assertEqual(optimize([neighbor, child, parent])[0], [parent, neighbor])

    def test_optimize(self):
        rules = ['DOMAIN,a.com', 'DOMAIN,a.com', 'DOMAIN-SUFFIX,a.com', 'DOMAIN,ba.com',
                 'IP-CIDR,192.0.2.0/32', 'IP-CIDR,192.0.2.1/32', 'IP-CIDR,192.0.2.1/32,no-resolve']
        self.assertEqual(optimize(rules)[0], ['DOMAIN,ba.com', 'DOMAIN-SUFFIX,a.com',
                                             'IP-CIDR,192.0.2.0/32', 'IP-CIDR,192.0.2.1/32',
                                             'IP-CIDR,192.0.2.1/32,no-resolve'])


if __name__ == '__main__':
    unittest.main()
