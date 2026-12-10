# 选物 · 1688采购工作台 v0.1.1

一个可运行的选品原型，以及可由 WorkBuddy 调用的采购技能和专家定义。用户点选「最看重」「其次看重」，程序核对硬性条件后比较候选，保存确认方案。

## 下载与使用

- [下载 v0.1.1 完整原型与 WorkBuddy 技能包](https://github.com/cxq24/E-commerce/raw/refs/heads/main/downloads/sourcing-studio-v0.1.1.zip)
- [WorkBuddy 快速开始](WORKBUDDY-QUICKSTART.md)
- 也可以点击仓库的 **Code → Download ZIP** 下载全部源码。

解压下载包后，先阅读 `WORKBUDDY-QUICKSTART.md`。本版本是选品原型，真实1688搜索与客服仍需在用户本机WorkBuddy登录后联调。

## 立即运行

需要 Python 3.10+，无第三方Python依赖。

```sh
python3 server.py --port 3000
```

Windows可用 `py server.py --port 3000`。然后在运行服务的同一台电脑浏览器打开 `http://127.0.0.1:3000`。默认只监听本机。云端预览由部署者使用 `--host 0.0.0.0` 启动，勿把带个人数据的本机服务随意开放到公网。

点击「体验示例」可跑通比较、偏好切换、核验补充、活动选择、方案确认及复用。所有示例商品、店铺、价格和商家回复为虚构，不代表实际平台数据。

## 已实现

- 图片上传、原图保存与预览；商品名称、关键规格、采购数量。
- 价格、评价表现、发货速度中点选主次两项；不可重复选择，不填写权重。
- 最多10个候选，按规格、在售状态、起订量、报价及所选指标的证据过滤。
- 按主次严格排序，无隐藏权重。缺失指标不自动补值；不同优先项会重新筛选。
- 商品核验编辑、客服原文、来源、评价样本量、销量口径、活动条件记录。
- 按店铺合并的询价草稿，仅复制，不自动发送。
- 活动不预扣优惠，确认时由用户决定现在采购还是等待。
- 方案快照保存、确认去重、SQLite持久化、JSON与防公式注入的UTF-8 CSV导出。
- 方案复用会清空旧价格、运费、发货和活动，重新核验。
- 本地HTTP API及标准库CLI，可供 WorkBuddy技能调用。

## 尚未完成真实账号联调

- 本网页不直接登录1688、不直接搜图、不读取用户平台订单、不自动联系商家。
- 图片理解、1688搜索、平台字段读取、历史订单匹配及客服收发由 WorkBuddy 本身的浏览器工具执行，实际可用性仍需在用户账号及客户端验证。
- 包内技能提供上述采集工作的流程、数据契约和本地读写工具，不是已验证的1688专用API连接器。
- 不加入1688购物车，不创建订单，不支付。「本地待购清单」明确区别于平台购物车。
- v0.1.1每张采购单只处理一个规格目标、一种单位和一个采购数量。多商品清单需逐项建单；不做混合数量合单优化。

## 在 WorkBuddy 使用

1. 解压完整包，启动本机工作台。
2. 在 WorkBuddy 的技能页选择从本地添加，选择 `skills/procurement-selection` 目录（界面名称以客户端版本为准）。该技能需配合已启动的本机工作台。
3. 在专家中心创建自己的专家，使用 `agents/sourcing-advisor.md` 中的角色正文，并绑定该技能。专家配置草稿另见 `.codebuddy-plugin/plugin.json`；尚未经过客户端导入和市场审核验证。无需上架即可先用个人技能测试。
4. 在 WorkBuddy 设置中启用官方浏览器操控能力，在用户自己的浏览器按需登录1688。不要导出Cookie或复制凭据到聊天。
5. 在工作台新建采购单、上传图片、点选侧重点，点击「采集任务」并复制给 WorkBuddy，必要时另附原图。
6. WorkBuddy按技能采集真实候选，写JSON文件，通过脚本导入；在工作台刷新即可比较。技能包带字段说明和空模板。
7. 商家询价先预览并确认本批次消息，发送和回复读取需依赖客户端实际工具；未回复信息保留未知。
8. 用户在工作台确认商品与活动决定，保存方案并导出。当前版本到选品结束。

## CLI 示例

```sh
python3 skills/procurement-selection/scripts/procurement.py list
python3 skills/procurement-selection/scripts/procurement.py task --task TASK_ID
python3 skills/procurement-selection/scripts/procurement.py import --task TASK_ID --file candidates.json
python3 skills/procurement-selection/scripts/procurement.py inquiries --task TASK_ID
python3 skills/procurement-selection/scripts/procurement.py update --task TASK_ID --candidate CANDIDATE_ID --file patch.json
```

ID来自工作台，不要照抄占位符。CLI只连接本机HTTP地址，模型输出不包含图片base64。`image`命令可以保存原图供 WorkBuddy查看；`export` 导出完整记录。

## 数据与运行

- 默认数据库：`data/sourcing.sqlite3`；可用 `SOURCING_DB` 指定。程序包下载会排除整个data目录，避免泄露采购记录及原图。
- 原图只保存至运行工作台的数据库，不自动上传1688或外部模型。使用WorkBuddy执行搜图时另按用户授权上传。
- 默认无账号体系，适用于单用户本机或当前用户私有云预览，不用于多租户生产部署。
- 默认不设置计划任务，不处理支付信息。
- 客服回复是商家陈述，平台统计不保证质量；界面保留证据供用户判断。

## 验证

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

另附 `tests/browser-smoke.js`，需要系统已有Playwright与Chromium，验证点选、排序、保存、复用与移动布局；运行报告见 `VALIDATION.md`。

## 后续真实联调门槛

使用用户本人1688账号，验证原图搜索 → 最多10个候选 → 可读取规格/阶梯价/运费 → 预览确认后的客服询价及回复 → 实际数据导入 → 推荐与用户确认。通过后，再实现平台购物车与待付款订单，不将本地记录冒充平台执行。

## v0.1.1 更新：图搜优先与验证接续

- 有原图先使用1688官方以图搜图，候选保留sourceMethod与sourceEvidence；禁止静默退回关键词。图搜不可用时，用户可在采集任务弹窗明确同意关键词补搜。
- 新增workflow API与CLI，保存采集阶段、同一浏览器标签引用和已完成商品链接；链接不保留会话查询参数。
- 新增滑块、图片验证码、登录、短信、扫码等暂停状态；工作台显示接管提示，并定期检查执行器上报的流程状态。
- 用户点击已处理只进入待复核状态；执行器必须上报原标签验证消失、目标页面可用的观察证据后才能继续。风控明确拒绝时任务停止。
- 这是浏览器执行器接续协议及界面支持，不是自动滑块求解器。1688真实搜图、验证识别和原标签恢复仍需在用户WorkBuddy客户端联调。
- [技术说明与开源项目调研](skills/procurement-selection/references/browser-workflow.md)。
