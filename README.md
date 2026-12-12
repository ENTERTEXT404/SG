# SG · Surge 规则集

## 规则订阅

复制「订阅地址」列的链接，填入 Surge 的 `RULE-SET`。四个文件均保留原路径。

| 用途 | 订阅地址 | 查看内容 |
| --- | --- | --- |
| 直连 | [DIRECT.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/DIRECT.list) | [查看直连规则](RULE-SET/DIRECT.list) |
| 局域网 | [LAN.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/LAN.list) | [查看局域网规则](RULE-SET/LAN.list) |
| 广告拦截 | [REJECT.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/REJECT.list) | [查看拦截规则](RULE-SET/REJECT.list) |
| 代理 | [GLOBAI.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/GLOBAI.list) | [查看代理规则](RULE-SET/GLOBAI.list) |

## 手动管理拦截规则

点击名单名称直接编辑。每行一条，提交到 `MASTER` 后自动重新生成 `REJECT.list`。直接修改生成文件的内容会在下一次同步时被覆盖。

| 编辑名单 | 什么时候用 | 示例 |
| --- | --- | --- |
| [手动添加](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动添加.list) | 上游没有，自己长期拦截 | `DOMAIN,ads.example.com` |
| [手动排除](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动排除.list) | 从上游移除一条规则 | `DOMAIN-SUFFIX,example.com` |
| [手动修正](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动修正.list) | 仅在原规则存在时替换 | `IP-CIDR,192.0.2.1/32 => IP-CIDR,192.0.2.1/32,no-resolve` |

**优先级**　手动添加 ＞ 手动排除 ＞ 手动修正 ＞ 上游。

排除和修正要从[上游原文](https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list)复制整行，区分大小写。修正左侧可保留上游错误，右侧须通过校验。替换前后都会检查排除名单。排除一条规则后，其他后缀或关键词规则仍可能拦截同一域名。

## 自动维护

| 任务与运行记录 | 北京时间 | 作用 |
| --- | --- | --- |
| [同步拦截规则](https://github.com/ENTERTEXT404/SG/actions/workflows/同步拦截规则.yml) | 每天 08:00 | 拉取秋风广告规则，应用手动名单并发布有变化的结果 |
| [维护公共后缀表](https://github.com/ENTERTEXT404/SG/actions/workflows/维护公共后缀表.yml) | 每月 2 日 03:17 | 校验并更新本地快照，供每日规则检查使用 |

两项任务均可在对应页面手动运行。通常无需填写确认条数。日常同步只更新拦截规则及[上游信息](.github/运行记录/上游信息.json)。

<details>
<summary>查看规则整理顺序与发布保护</summary>

- 上游原始数量与上次成功同步的原始数量比较。最终数量与仓库中上一版 REJECT.list 的行数比较。任一增减超过 30% 就暂停。核实后只填写超限项的本次实际条数，两个都超限时分别填写。确认只针对本次运行，不能放行空文件、格式错误或危险规则。
- 阻止 DOMAIN-SUFFIX 匹配单标签、公共后缀及通配后缀的根域，按公共后缀表处理例外。单个或多个网段覆盖全部 IPv4 或全部 IPv6 地址时阻止发布。检测跨 no-resolve 参数进行，不合并输出网段。单字符、纯标点及带点且整体对应公共后缀的关键词禁止发布（如 `.com`、`co.uk`、`.github.io`，不区分大小写）。不对普通关键词做子串精简。其余长度为 2～3 的关键词、IPv4 前缀长度不超过 8 或 IPv6 不超过 32 的网段仅提醒。
- 校验上游标题、项目主页、版本及更新时间。标识或格式异常则暂停，版本号或时间回退只提醒。运行摘要列出最终规则增删和净变化，每类最多列出 500 条。
- DOMAIN-WILDCARD 支持星号和问号，例如 `DOMAIN-WILDCARD,ads*.example.com`。最后一个通配符所在标签之后必须保留完整的非公共域名。通配规则独立排序，只对相同模式去重，不推断覆盖关系。
- 手动排除和修正仍按上游原文精确匹配。随后将 DOMAIN、DOMAIN-SUFFIX 和 DOMAIN-WILDCARD 的域名统一转小写再去重。关键词原样保留。
- 保留相邻网段，不做关键词覆盖精简。输出顺序为 DOMAIN、DOMAIN-SUFFIX、DOMAIN-KEYWORD、DOMAIN-WILDCARD、IP-CIDR、IP-CIDR6。

- 后缀表缺少[关键条目](.github/脚本/更新公共后缀表.py)、变更超过 10% 或未通过测试时保留旧版。其他删除项会在运行摘要中列出。

</details>

## 维护入口

[工作流](.github/workflows) · [脚本](.github/脚本) · [测试](.github/测试) · [数据库](.github/数据库) · [运行记录](.github/运行记录) · [来源与许可](NOTICE.md)

在仓库根目录运行测试。

```sh
PYTHONPATH=.github/脚本 python3 -B -m unittest discover -s .github/测试 -p 'test_*.py'
```
