# 候选数据格式 v0.1.1

导入结构：`{"mode":"live","candidates":[...]}`。示例采购单仅接受 `demo`，真实采购单仅接受 `live`，每次1–10个。导入替换当前候选池；已确认采购单不可替换。

| 字段 | 类型 | 说明 |
|---|---|---|
| title / shop / spec | string | 商品标题、店铺、明确的规格文字 |
| url | string | 必须是实际读取的 HTTPS 1688 商品链接，不能编造 |
| unit | string | 件、个、盒等单位 |
| available | boolean | 已读取的在售状态；不在售排除 |
| specStatus | string | confirmed / unknown / mismatch；同款必须有证据 |
| unitPrice | number/null | 按本次数量对应阶梯、所选SKU的单价 |
| shipping | number/null | 本次数量的总运费，不是每件运费；0必须有包邮依据 |
| moq | integer/null | 起订量；超过需求数量则排除 |
| reviewRate | number/null | 平台直接可核验的评价比例，0–100，不能由星级换算 |
| reviewCount | integer/null | 对应比例的样本量；缺失则该评价指标不可用于排名 |
| sales | integer/null | 销量；原统计周期/口径写入来源文本 |
| dispatchDays | number/null | 预计发货天数，不是到货时间 |
| evidence | object | spec / price / shipping / moq / review / sales / dispatch 各字段的来源字符串 |
| capturedAt | string | ISO 8601时间，如带+08:00或Z的实际采集时间 |
| reply | string | 客服原始回复，不自动当成平台事实 |
| activity | object | 见下文 |

活动结构：`{"status":"unknown","startsAt":"","benefit":"","conditions":"","evidence":""}`。

- status为 `unknown` / `none` / `announced` / `verified`。
- verified意为「条件已记录」，不是保证未来一定优惠，需同时填写日期、优惠内容、适用条件和来源。
- startsAt仅允许 `YYYY-MM-DD`。
- 活动不计入当前比较总价，由用户选择是否等待。

金额统一为人民币元。程序以Decimal计算 `单价 × 数量 + 总运费`，保留两位小数。主次排序是词典序：第一项相同时才看第二项；无隐藏加权分数。

补充核验接口接受部分更新；若传入 evidence 或 activity 对象，应包含该对象的完整现有字段，避免覆盖丢失。建议先读取任务、保留原字段、再合并实际确认的数据。

## 演示与真实数据隔离

模板中使用 `REPLACE_WITH_REAL_ID` 和空标题，故不能直接导入；必须替换为实际采集信息。禁止为测试补造商品链接或客服证据。体验功能使用单独的demo模式，虚构数据始终明确标记。

## 图搜来源（v0.1.1）

`sourceMethod`取image（1688官方以图搜图）、keyword（关键词）、history（历史订单）、unknown；`sourceEvidence`记录实际发现方式及来源。带原图的新选品任务要求图搜来源证据；关键词候选需先由用户明确同意本次补搜，不能把关键词候选当作图搜结果。无原图的文字选品和原链接复购仍按各自输入方式执行。
