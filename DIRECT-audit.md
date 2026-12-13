# DIRECT 域名核验记录

2026-12-13，核验对象为 [调整前的 DIRECT.list](https://github.com/ENTERTEXT404/SG/blob/5ea8f76b942a083d9d009e34a0204560658605ef/RULE-SET/DIRECT.list)。本记录只描述这次快照。

## 来源

[旧同步流程](https://github.com/ENTERTEXT404/SG/blob/ec345574613b808b0da4c12041b228c8e0b484d3/.github/workflows/AT.yml) 合并 Loyalsoldier 的 direct、private、apple、icloud 四份规则，并加入 Surge 内置条目和 Jeeyio 域名。本次逐条对照 [Loyalsoldier 的固定版本](https://github.com/Loyalsoldier/surge-rules/tree/f07baa9dfb1950ab74a1254a55bdecf563da47a9/ruleset)，先查规则类型和域名完全一致的条目，再查父级后缀覆盖。上游收录不能证明网站当前归属、服务器所在地或直连质量。

| 核验结果 | 条数 |
| --- | ---: |
| 与四份上游之一完全一致 | 108,057 |
| 上游后缀覆盖 | 8 |
| 旧同步脚本明确添加的 Surge 与 Jeeyio 条目 | 10 |
| 旧版保留，当前四份上游未覆盖 | 91 |
| 合计 | 108,166 |

## 云服务调整

移除以下整域后缀，保留经厂商文档核对的 51 条中国大陆区域后缀。没有单独列出的服务仍可按国内 IPv4 匹配。香港和海外区域不再通过这些整域后缀强制直连。以后同步时应复核这些例外。

| 原后缀 | 保留区域规则数 | 依据 |
| --- | ---: | --- |
| aliyuncs.com | 12 | [阿里云 OSS](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints) |
| myqcloud.com | 10 | [腾讯云 COS](https://cloud.tencent.com/document/product/436/6224) |
| tencentcloudapi.com | 8 | [腾讯云区域接口](https://cloud.tencent.com/document/product/242/38886) |
| myhuaweicloud.com | 11 | [华为云 OBS](https://support.huaweicloud.com/intl/zh-cn/usermanual-obs/对象存储服务用户指南-pdf.pdf) |
| volces.com | 3 | [火山引擎 TOS](https://docs.volcengine.com/docs/torch-object-storage/regions-and-endpoints?lang=en) |
| bcebos.com | 7 | [百度智能云 BOS](https://intl.cloud.baidu.com/zh/doc/BOS/s/Hjwvyri9y-intl) |
| alibabacloud.com、tencentcloud.com | 0 | 国际站按实际解析地址分流 |

## 91 条历史规则复核

2026-12-13 对照 [调整前的 DIRECT.list](https://github.com/ENTERTEXT404/SG/blob/26a1600a4f2a9bd4635200605bb61b1812ce2abc/RULE-SET/DIRECT.list)。这 91 个域名均出现在 dnsmasq-china-list 的[早期快照](https://github.com/felixonmars/dnsmasq-china-list/blob/99b47bd65362db4ec19f5a7df71fc9b4e61142c8/accelerated-domains.china.conf)，在[后续快照](https://github.com/felixonmars/dnsmasq-china-list/blob/a1d0af0dba014c461a8f545418951e4e6e0e7bd7/accelerated-domains.china.conf)中均已消失。下表域名链接指向各自的移除提交。

首次复核撤销 39 条整域直连，保留 52 条。2026-12-13 追加复核后再撤销 1 条，累计撤销 40 条，保留 51 条。撤销后仍按 IPv4 和后续规则分流。通过 Google Public DNS 和 Cloudflare 查询根域 NS，并参考根域与 www 的 A 记录、注册数据查询协议（RDAP）及[注册状态说明](https://www.icann.org/resources/pages/epp-status-codes-list-2014-06-18-en)。表中“双 DNS 不存在”指两家查询均返回 NXDOMAIN。赎回和暂停状态可能恢复。停放或[挂牌出售](https://www.atom.com/name/WorkChat)不能证明已经易主。单次服务错误和上游移除均不足以单独认定域名失效。

| 域名及上游提交 | 处理 | 本次证据 |
| --- | --- | --- |
| [37.cc](https://github.com/felixonmars/dnsmasq-china-list/commit/dd228f457aecbc42442a3253e25a276fb757e278) | 保留 | 没有足够证据确认失效或易主 |
| [0d263788316151cb.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b28efde11664243516348f9fbf8e130984793c61) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [17oh.com](https://github.com/felixonmars/dnsmasq-china-list/commit/f2242728ed58f0fe3d8c2e07a75af6b80e443906) | 保留 | 两家解析服务均报错，无法判定失效 |
| [25dir.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b7d97f8a0f648e845cf9c4b5b524071ff9d3a69e) | 保留 | 没有足够证据确认失效或易主 |
| [3wcoffee.com](https://github.com/felixonmars/dnsmasq-china-list/commit/bf3cd7730946ee7c5ebcb6fe8742802a4cbc0ea1) | 保留 | 没有足够证据确认失效或易主 |
| [5i5t.com](https://github.com/felixonmars/dnsmasq-china-list/commit/1f6a3aa21a11f8d7504d02527e5ca1dfae58a128) | 保留 | 两家解析服务均报错，无法判定失效 |
| [5usport.com](https://github.com/felixonmars/dnsmasq-china-list/commit/a2b086596f1e0964e906c8ebba044ef1221eb699) | 保留 | 没有足够证据确认失效或易主 |
| [93trf.com](https://github.com/felixonmars/dnsmasq-china-list/commit/6794313e831c7dc42d4706db9273e7520bd21b15) | 保留 | 两家解析服务均报错，无法判定失效 |
| [adjyc.com](https://github.com/felixonmars/dnsmasq-china-list/commit/fa9d0a9f80c92645118fb68a5eae3e97e9e4e138) | 保留 | 没有足够证据确认失效或易主 |
| [bao369.com](https://github.com/felixonmars/dnsmasq-china-list/commit/871bf35de1b2ae1799b40b8d37a9f4c495b4a0a6) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [c705e5bdb71ae01d.com](https://github.com/felixonmars/dnsmasq-china-list/commit/07ed445d08eaf6e6e8f7d6252b3c6f1150cffe03) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [canaan-creative.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b6b21e7d61b0aadd1cc576e7044c50502791c938) | 保留 | 没有足够证据确认失效或易主 |
| [cbdcn.com](https://github.com/felixonmars/dnsmasq-china-list/commit/e6a4e5c7ad539d430672ad902fc680cd819dbf33) | 保留 | 没有足够证据确认失效或易主 |
| [chinavas.com](https://github.com/felixonmars/dnsmasq-china-list/commit/0f4ffcbe01a8a801e08c223a5b04d31d6319d857) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [cntagore.com](https://github.com/felixonmars/dnsmasq-china-list/commit/bda4c51062e243101464c068edaf063cc95238e2) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [d0be5a65855b67f1.com](https://github.com/felixonmars/dnsmasq-china-list/commit/91fc0d9a0f89d140d524e14fe825e8f5fff2d996) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [dalaosz.com](https://github.com/felixonmars/dnsmasq-china-list/commit/ba2ecfd11696b49914680f533c5c97e3d8d7733d) | 保留 | 没有足够证据确认失效或易主 |
| [dnshe.com](https://github.com/felixonmars/dnsmasq-china-list/commit/cb8a97842fcd5735b104f5a66b5dade1a0e8350f) | 保留 | 没有足够证据确认失效或易主 |
| [douyin766.com](https://github.com/felixonmars/dnsmasq-china-list/commit/19942250c86b1fd7f0af698dbaa571f965be4340) | 保留 | 没有足够证据确认失效或易主 |
| [e-cig-market.com](https://github.com/felixonmars/dnsmasq-china-list/commit/1624c63a938bee92445baa609a210dce65423135) | 移除 | 名称服务器指向 suspension*.mydomainprovider.com |
| [e81fd4b49ca5e6a4.com](https://github.com/felixonmars/dnsmasq-china-list/commit/23d03dc0eecd566cef58a52ba5d627e0fd0779c7) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [fashionszshow.com](https://github.com/felixonmars/dnsmasq-china-list/commit/2d87427470d0d0fd8e41fa67272be1c8e7b6322e) | 保留 | 没有足够证据确认失效或易主 |
| [g768r.com](https://github.com/felixonmars/dnsmasq-china-list/commit/258f0e92ae8fadae508a8898b4520036773671ef) | 保留 | 两家解析服务均报错，无法判定失效 |
| [gaibang365.com](https://github.com/felixonmars/dnsmasq-china-list/commit/9ace390040fa958a316765766fc918973b66782c) | 保留 | 没有足够证据确认失效或易主 |
| [gxmanyy.com](https://github.com/felixonmars/dnsmasq-china-list/commit/abbf9ac513db2308dd151d7ede7c64f6aef2d179) | 保留 | 没有足够证据确认失效或易主 |
| [haha9911.com](https://github.com/felixonmars/dnsmasq-china-list/commit/ba7a41b2ecfdd576ad64d755efef79e43f11fe01) | 保留 | 没有足够证据确认失效或易主 |
| [handongruanjian.com](https://github.com/felixonmars/dnsmasq-china-list/commit/0d156175b6c834977a1e74093088dd01bd1f30f5) | 移除 | Google 和 Cloudflare 均将根域解析到本机回环地址 127.0.0.1，撤销整域直连，不据此判定域名失效 |
| [hboxs.com](https://github.com/felixonmars/dnsmasq-china-list/commit/c2d032d07a9e6672098f9ba4e39113ebac515508) | 保留 | 没有足够证据确认失效或易主 |
| [hbrfxh.com](https://github.com/felixonmars/dnsmasq-china-list/commit/5fda1020c097228b488666d2c8750d1a1a600ccb) | 保留 | 两家解析服务均报错，无法判定失效 |
| [homeintour.com](https://github.com/felixonmars/dnsmasq-china-list/commit/2cf65bcd7fc350e45fdca9f9ed0b0c95b35984bf) | 保留 | 没有足够证据确认失效或易主 |
| [huajiaow.com](https://github.com/felixonmars/dnsmasq-china-list/commit/fd8896859fa035ce3a210cfad3fc52061dfa7c06) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [ik123.com](https://github.com/felixonmars/dnsmasq-china-list/commit/34c1c91f34ed0abe443eff4ee90b5fd8a4d5e596) | 保留 | 没有足够证据确认失效或易主 |
| [ioxunyun.com](https://github.com/felixonmars/dnsmasq-china-list/commit/1dc61dab8ffbe8fb56c1e091e04252e094738eed) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [ipr007.com](https://github.com/felixonmars/dnsmasq-china-list/commit/0126bca6d7ac830c1d563631e3f4f53fd62b30e6) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [jccjtwl.com](https://github.com/felixonmars/dnsmasq-china-list/commit/f1612ebed5b3a6f54674450cdcabce958d65934c) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [jfbuilding.com](https://github.com/felixonmars/dnsmasq-china-list/commit/733ba38845800154bf375da56ec9402caf098013) | 保留 | 没有足够证据确认失效或易主 |
| [jsjfz.com](https://github.com/felixonmars/dnsmasq-china-list/commit/bd71ed65b78d4aade83adedf32cd56ef27334879) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [kjyun123.com](https://github.com/felixonmars/dnsmasq-china-list/commit/10e1590f63f4e083f69defd26c812e076f53eae4) | 保留 | 没有足够证据确认失效或易主 |
| [kongapi.com](https://github.com/felixonmars/dnsmasq-china-list/commit/c495b4413ff2bc5d9cf4240cd6e807949821f043) | 保留 | 没有足够证据确认失效或易主 |
| [kunjuke.com](https://github.com/felixonmars/dnsmasq-china-list/commit/a262609352a4ce5b4ee10492484cfb3fdec50e77) | 保留 | 没有足够证据确认失效或易主 |
| [laiqm.com](https://github.com/felixonmars/dnsmasq-china-list/commit/f3b62e4ef3400effd247184f074da2bbf43b7657) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [laomatou.com](https://github.com/felixonmars/dnsmasq-china-list/commit/4f03a8c8f37f08cfcb4fa4b062ba5d1aba1e2b7d) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [liurq.com](https://github.com/felixonmars/dnsmasq-china-list/commit/87591673698b39899e4de7584eaa7c3468d96736) | 移除 | Gname 到期托管，解析到 exp.gname.net |
| [manzx.com](https://github.com/felixonmars/dnsmasq-china-list/commit/4515b58d88b1f0cb75bbd391db8424fca883dc9f) | 保留 | 两家解析服务均报错，无法判定失效 |
| [mashrabiya-screen.com](https://github.com/felixonmars/dnsmasq-china-list/commit/2f1bc1011bdf7fb14f7defefd2d7b46fe30bb2a0) | 保留 | 没有足够证据确认失效或易主 |
| [microfountain.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b9ed64117b946c55bf72e83917d037065fff9f5f) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [ncxinshou.com](https://github.com/felixonmars/dnsmasq-china-list/commit/af01771885928913900815b9a8f5f7d0b182b68f) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [nmt2.com](https://github.com/felixonmars/dnsmasq-china-list/commit/d599736050a78321f18520139f82b334a1732423) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [pan131.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b3332eadb1d67b212bbcc2a503383869726f4bed) | 保留 | 没有足够证据确认失效或易主 |
| [phaser-china.com](https://github.com/felixonmars/dnsmasq-china-list/commit/a91fcbe425c01ba0623db3c0f546be472847e339) | 保留 | 没有足够证据确认失效或易主 |
| [piaobing.com](https://github.com/felixonmars/dnsmasq-china-list/commit/66b487ef0d4bd8ed30dc81330b4b8c1cd38a3a5c) | 保留 | 没有足够证据确认失效或易主 |
| [recovery-transfer.com](https://github.com/felixonmars/dnsmasq-china-list/commit/c258a0db661d0af35dfef67e220f73e2d89d8149) | 保留 | 没有足够证据确认失效或易主 |
| [shjzfutures.com](https://github.com/felixonmars/dnsmasq-china-list/commit/c8d9454bca8d30b42af1bcae0e0cddb1120b8e25) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [sipatsaw.com](https://github.com/felixonmars/dnsmasq-china-list/commit/265b5d0ff8fc694b7c9d0017399b004b2e85908c) | 保留 | 没有足够证据确认失效或易主 |
| [suotn.com](https://github.com/felixonmars/dnsmasq-china-list/commit/542fc780dca5db9e49ce2b70b3ff0e2addfd4645) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [swpubar.com](https://github.com/felixonmars/dnsmasq-china-list/commit/68a5ac8b0803d53fe712ad356f11c3ab45fc1ffd) | 保留 | 没有足够证据确认失效或易主 |
| [szstndzsw.com](https://github.com/felixonmars/dnsmasq-china-list/commit/acffd1e56deb1f829dbc9b77f4908de2f7d15bac) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [tced-transsion.com](https://github.com/felixonmars/dnsmasq-china-list/commit/48439b4f86eebc0a5c64f1dc5b95294f7d485e96) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [tohfox.com](https://github.com/felixonmars/dnsmasq-china-list/commit/f9d91b1cc6acd07de2583fea33bf7bbb4700d25a) | 保留 | 没有足够证据确认失效或易主 |
| [trueart.com](https://github.com/felixonmars/dnsmasq-china-list/commit/6a4d2525327edfeb02e0169d26291640b7446763) | 保留 | 没有足够证据确认失效或易主 |
| [u69cn.com](https://github.com/felixonmars/dnsmasq-china-list/commit/aed72165f93a13fcee3c5956cd9d3e5272964792) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [uumachine.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b31c4c40104f7520070f8ceee44c1485c23ebe38) | 保留 | 没有足够证据确认失效或易主 |
| [v977.com](https://github.com/felixonmars/dnsmasq-china-list/commit/89091fad3819da46c0e104e3d17f84c51690ce13) | 保留 | 没有足够证据确认失效或易主 |
| [wdiyi.com](https://github.com/felixonmars/dnsmasq-china-list/commit/704a87cc056783ef3f0eda0e554e255f3169165b) | 保留 | 没有足够证据确认失效或易主 |
| [whqcpx.com](https://github.com/felixonmars/dnsmasq-china-list/commit/8b7d01b47c08a3897a099d480c222c1b789e54ee) | 保留 | 没有足够证据确认失效或易主 |
| [workchat.com](https://github.com/felixonmars/dnsmasq-china-list/commit/c8a960bc7aa1fe11608b07848723017b6fccae3a) | 移除 | Atom 在售，名称服务器指向 Atom |
| [xa4.com](https://github.com/felixonmars/dnsmasq-china-list/commit/979913bd032a8236d2e6bcaf626d7b1bd1dee036) | 保留 | 没有足够证据确认失效或易主 |
| [xzhh966888.com](https://github.com/felixonmars/dnsmasq-china-list/commit/182eed83a6365e5f05e2a32c71ac24ef20520114) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [yf520.com](https://github.com/felixonmars/dnsmasq-china-list/commit/a1d0af0dba014c461a8f545418951e4e6e0e7bd7) | 保留 | 没有足够证据确认失效或易主 |
| [yingzicms.com](https://github.com/felixonmars/dnsmasq-china-list/commit/772d30b0a26b92ce69e640f500987a03037be4a0) | 保留 | 没有足够证据确认失效或易主 |
| [yu7l.com](https://github.com/felixonmars/dnsmasq-china-list/commit/b69ed894d1bf9dfa0978bf8ed272cc0c0cb744cd) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [yuewanggd.com](https://github.com/felixonmars/dnsmasq-china-list/commit/6eefb72482a05e7beef95005de0c4cf8e2d9a486) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [zhengxing021.com](https://github.com/felixonmars/dnsmasq-china-list/commit/81c9b7994d13d76851a2b2ab6639c9975832d946) | 保留 | 没有足够证据确认失效或易主 |
| [zhuishuyun.com](https://github.com/felixonmars/dnsmasq-china-list/commit/6a38c4b5c4cda07a6486a8500b108e8b815bc17a) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [zsbyw.com](https://github.com/felixonmars/dnsmasq-china-list/commit/7530391e18d77ab87dc3be566926ee170a08983e) | 保留 | 没有足够证据确认失效或易主 |
| [gegeselect.hk](https://github.com/felixonmars/dnsmasq-china-list/commit/d74460153f668f083e9cd235b76909d9de3dc657) | 移除 | 双 DNS 不存在，注册查询未返回记录 |
| [clfdked.icu](https://github.com/felixonmars/dnsmasq-china-list/commit/94f847777e3a7a1bf9d286203276802ae80214ee) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [38hot.net](https://github.com/felixonmars/dnsmasq-china-list/commit/5bcfaa77007875fc016319186251e02670de7f4c) | 保留 | 没有足够证据确认失效或易主 |
| [bigaaa.net](https://github.com/felixonmars/dnsmasq-china-list/commit/00c52bc8d05d59474839a5c4ed4dae250971f6f8) | 移除 | Gname 到期托管，解析到 exp.gname.net |
| [house5.net](https://github.com/felixonmars/dnsmasq-china-list/commit/eb2fc7ffb295b453afeebd6587438dbc2fbcbb25) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [upzxt.net](https://github.com/felixonmars/dnsmasq-china-list/commit/28a298324f6ef1c77da86c35a02101e029c84866) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [aixinwu.org](https://github.com/felixonmars/dnsmasq-china-list/commit/1f37076fc8d34c0de94545afcefd71c5db9170f3) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [mineplugin.org](https://github.com/felixonmars/dnsmasq-china-list/commit/4674564a73ce7b1317d08e875b1a9359e7661132) | 保留 | 没有足够证据确认失效或易主 |
| [logoly.pro](https://github.com/felixonmars/dnsmasq-china-list/commit/bac0c6868a1597d5f85f628821e9ecab1c6a89a4) | 保留 | 没有足够证据确认失效或易主 |
| [youkuyouku.pro](https://github.com/felixonmars/dnsmasq-china-list/commit/80d604cbc5a6d3ebee7e761408a97bc92340c70f) | 保留 | 没有足够证据确认失效或易主 |
| [au-daiwa.shop](https://github.com/felixonmars/dnsmasq-china-list/commit/3c92a1ad947046afa496b98d7edee7d9d0e8e0b6) | 移除 | 双 DNS 不存在，注册商暂停解析 |
| [nainiu23.site](https://github.com/felixonmars/dnsmasq-china-list/commit/2d5c84944c18293f6ffcea0c73e117ac74171ad2) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
| [atb.so](https://github.com/felixonmars/dnsmasq-china-list/commit/17f2a3adb866f52d3f3a764d7826032f3a4f6400) | 保留 | 注册查询未返回记录，但 DNS 仍有应答 |
| [byr.wiki](https://github.com/felixonmars/dnsmasq-china-list/commit/9687f3aad58f143003f72d63dbdad9d6b4ae4f23) | 保留 | 没有足够证据确认失效或易主 |
| [b9noqayb1s.work](https://github.com/felixonmars/dnsmasq-china-list/commit/2c5545022dc65153fa64259e5be4df74668e3aa2) | 移除 | 名称服务器指向 ParkLogic 域名停放服务 |
| [fanjunyang.zone](https://github.com/felixonmars/dnsmasq-china-list/commit/0cdc60196ce732ae62b783e499525e91ff8d2c9a) | 移除 | 双 DNS 不存在，注册状态为赎回期 |
