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

## 待复核的 91 条历史规则

以下规则均见于[旧版文件](https://github.com/ENTERTEXT404/SG/blob/ec345574613b808b0da4c12041b228c8e0b484d3/RULE-SET/DIRECT.list)。本次未删除。仅凭上游差异无法判断域名已失效或易主。

```text
DOMAIN-SUFFIX,37.cc
DOMAIN-SUFFIX,0d263788316151cb.com
DOMAIN-SUFFIX,17oh.com
DOMAIN-SUFFIX,25dir.com
DOMAIN-SUFFIX,3wcoffee.com
DOMAIN-SUFFIX,5i5t.com
DOMAIN-SUFFIX,5usport.com
DOMAIN-SUFFIX,93trf.com
DOMAIN-SUFFIX,adjyc.com
DOMAIN-SUFFIX,bao369.com
DOMAIN-SUFFIX,c705e5bdb71ae01d.com
DOMAIN-SUFFIX,canaan-creative.com
DOMAIN-SUFFIX,cbdcn.com
DOMAIN-SUFFIX,chinavas.com
DOMAIN-SUFFIX,cntagore.com
DOMAIN-SUFFIX,d0be5a65855b67f1.com
DOMAIN-SUFFIX,dalaosz.com
DOMAIN-SUFFIX,dnshe.com
DOMAIN-SUFFIX,douyin766.com
DOMAIN-SUFFIX,e-cig-market.com
DOMAIN-SUFFIX,e81fd4b49ca5e6a4.com
DOMAIN-SUFFIX,fashionszshow.com
DOMAIN-SUFFIX,g768r.com
DOMAIN-SUFFIX,gaibang365.com
DOMAIN-SUFFIX,gxmanyy.com
DOMAIN-SUFFIX,haha9911.com
DOMAIN-SUFFIX,handongruanjian.com
DOMAIN-SUFFIX,hboxs.com
DOMAIN-SUFFIX,hbrfxh.com
DOMAIN-SUFFIX,homeintour.com
DOMAIN-SUFFIX,huajiaow.com
DOMAIN-SUFFIX,ik123.com
DOMAIN-SUFFIX,ioxunyun.com
DOMAIN-SUFFIX,ipr007.com
DOMAIN-SUFFIX,jccjtwl.com
DOMAIN-SUFFIX,jfbuilding.com
DOMAIN-SUFFIX,jsjfz.com
DOMAIN-SUFFIX,kjyun123.com
DOMAIN-SUFFIX,kongapi.com
DOMAIN-SUFFIX,kunjuke.com
DOMAIN-SUFFIX,laiqm.com
DOMAIN-SUFFIX,laomatou.com
DOMAIN-SUFFIX,liurq.com
DOMAIN-SUFFIX,manzx.com
DOMAIN-SUFFIX,mashrabiya-screen.com
DOMAIN-SUFFIX,microfountain.com
DOMAIN-SUFFIX,ncxinshou.com
DOMAIN-SUFFIX,nmt2.com
DOMAIN-SUFFIX,pan131.com
DOMAIN-SUFFIX,phaser-china.com
DOMAIN-SUFFIX,piaobing.com
DOMAIN-SUFFIX,recovery-transfer.com
DOMAIN-SUFFIX,shjzfutures.com
DOMAIN-SUFFIX,sipatsaw.com
DOMAIN-SUFFIX,suotn.com
DOMAIN-SUFFIX,swpubar.com
DOMAIN-SUFFIX,szstndzsw.com
DOMAIN-SUFFIX,tced-transsion.com
DOMAIN-SUFFIX,tohfox.com
DOMAIN-SUFFIX,trueart.com
DOMAIN-SUFFIX,u69cn.com
DOMAIN-SUFFIX,uumachine.com
DOMAIN-SUFFIX,v977.com
DOMAIN-SUFFIX,wdiyi.com
DOMAIN-SUFFIX,whqcpx.com
DOMAIN-SUFFIX,workchat.com
DOMAIN-SUFFIX,xa4.com
DOMAIN-SUFFIX,xzhh966888.com
DOMAIN-SUFFIX,yf520.com
DOMAIN-SUFFIX,yingzicms.com
DOMAIN-SUFFIX,yu7l.com
DOMAIN-SUFFIX,yuewanggd.com
DOMAIN-SUFFIX,zhengxing021.com
DOMAIN-SUFFIX,zhuishuyun.com
DOMAIN-SUFFIX,zsbyw.com
DOMAIN-SUFFIX,gegeselect.hk
DOMAIN-SUFFIX,clfdked.icu
DOMAIN-SUFFIX,38hot.net
DOMAIN-SUFFIX,bigaaa.net
DOMAIN-SUFFIX,house5.net
DOMAIN-SUFFIX,upzxt.net
DOMAIN-SUFFIX,aixinwu.org
DOMAIN-SUFFIX,mineplugin.org
DOMAIN-SUFFIX,logoly.pro
DOMAIN-SUFFIX,youkuyouku.pro
DOMAIN-SUFFIX,au-daiwa.shop
DOMAIN-SUFFIX,nainiu23.site
DOMAIN-SUFFIX,atb.so
DOMAIN-SUFFIX,byr.wiki
DOMAIN-SUFFIX,b9noqayb1s.work
DOMAIN-SUFFIX,fanjunyang.zone
```
