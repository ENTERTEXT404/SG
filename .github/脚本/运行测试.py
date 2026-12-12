"""逐模块核对最低测试数量，防止误删或错误改名后空跑。"""
from collections import Counter
import sys
import unittest

MINIMUM = {'test_基础功能':5, 'test_扩展功能':7, 'test_公共后缀':6,
           'test_安全保护':31, 'test_发布保护':26}


def verify(counts):
    for module, minimum in MINIMUM.items():
        if counts[module] < minimum:
            raise ValueError(f'{module} 只发现 {counts[module]} 项，至少应有 {minimum} 项')


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.discover('.github/测试', pattern='test_*.py')
    counts = Counter(t.__class__.__module__ for t in cases(suite))
    print('测试分布：',dict(counts))
    result = unittest.TextTestRunner().run(suite)
    try:
        verify(counts)
    except ValueError as error:
        sys.exit(str(error))
    if result.skipped or result.testsRun != sum(counts.values()) or not result.wasSuccessful():
        sys.exit('存在未执行或失败的测试，禁止发布。')
