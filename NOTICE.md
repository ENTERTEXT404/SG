# REJECT 规则来源与维护说明

## 秋风广告规则

[REJECT.list](RULE-SET/REJECT.list) 基于 TG-Twilight 及项目贡献者维护的 [AWAvenue 秋风广告规则](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)。[上游订阅原文](https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list) 随 main 分支更新。

本仓库自 2026-12-12 起（北京时间）对上游规则进行修改。处理包括去除注释、应用手动名单、检查拦截范围、去重、精简已被覆盖的域名和 IP 网段、分类排序。各次修改日期和内容见[文件提交记录](https://github.com/ENTERTEXT404/SG/commits/MASTER/RULE-SET/REJECT.list)。规则文件保留纯文本格式。

上游规则及本仓库分发的修改版 REJECT.list 按 [GNU GPL 第 3 版](LICENSES/AWAvenue-GPL-3.0.txt) 提供，不附带担保。随修改版再分发时请一并保留来源、修改说明及许可证。上游[许可证原文](https://github.com/TG-Twilight/AWAvenue-Ads-Rule/blob/b70d71b65b83e0c152641bb6bb4dcf5375e286b7/LICENSE)随仓库提供。根目录 [Unlicense](LICENSE) 适用于本仓库自有的同步和整理脚本，不替代第三方授权。

## 公共后缀表

[本地快照](.github/data/public_suffix_list.dat) 取自 [Public Suffix List 官方下载](https://publicsuffix.org/list/public_suffix_list.dat)，保留原文和声明，按 [MPL 2.0](LICENSES/MPL-2.0.txt) 提供。当前版本和提交号见快照头部。每月北京时间 2 日 03:17 由[独立工作流](.github/workflows/update-psl.yml)检查官网。校验分区、条目、版本及现有规则，变更条目超过 10% 或测试失败不发布。[关键后缀清单](.github/scripts/update_psl.py)中的任一条目缺失都会阻止更新，需人工核对。其他删除项在运行摘要逐条列出并发出警告，通过其余检查后允许更新。版本更新时同步提交 SHA-256 摘要。日常同步不下载后缀表。

## 自动同步

每天北京时间 08:00 调度。也可编辑[手动名单](RULE-SET/手动规则)或[手动运行](https://github.com/ENTERTEXT404/SG/actions/workflows/update-reject.yml)。

- CUSTOM 永久添加。EXCLUDE 精确排除上游原规则或修正结果。REPLACE 按整行匹配一次，左侧可照抄拼写错误的原文，右侧必须通过校验。格式错误且未修复的生效规则会阻止更新。
- 上游原始数量与上次成功同步的原始数量比较。最终数量与仓库中上一版 REJECT.list 的行数比较。任一增减超过 30% 就暂停。核实后只填写超限项的本次实际条数，两个都超限时分别填写。确认只针对本次运行，不能放行空文件、格式错误或危险规则。
- 阻止 DOMAIN-SUFFIX 匹配单标签、公共后缀及通配后缀的根域，按公共后缀表处理例外。单个或多个网段覆盖全部 IPv4 或全部 IPv6 地址时阻止发布。检测跨 no-resolve 参数进行，不合并输出网段。单字符、纯标点及带点且整体对应公共后缀的关键词禁止发布（如 `.com`、`co.uk`、`.github.io`，不区分大小写）。不对普通关键词做子串精简。其余长度为 2～3 的关键词、IPv4 前缀长度不超过 8 或 IPv6 不超过 32 的网段仅提醒。
- 校验上游标题、项目主页、版本及更新时间。标识或格式异常则暂停，版本号或时间回退只提醒。运行摘要列出最终规则增删和净变化，每类最多列出 500 条。
- DOMAIN-WILDCARD 支持星号和问号，例如 `DOMAIN-WILDCARD,ads*.example.com`。最后一个通配符所在标签之后必须保留完整的非公共域名。通配规则独立排序，只对相同模式去重，不推断覆盖关系。
- 手动排除和修正仍按上游原文精确匹配。随后将 DOMAIN、DOMAIN-SUFFIX 和 DOMAIN-WILDCARD 的域名统一转小写再去重。关键词原样保留。
- 保留相邻网段，不做关键词覆盖精简。输出顺序为 DOMAIN、DOMAIN-SUFFIX、DOMAIN-KEYWORD、DOMAIN-WILDCARD、IP-CIDR、IP-CIDR6。

本地测试命令

```sh
python3 -B -m unittest discover -s .github/scripts -p 'test_reject*.py'
```
