---
name: procurement-selection
description: Compare up to ten 1688 products from a user image or previous purchase, verify specifications and supplier statements, and save a procurement recommendation using two user-selected priorities. Use for 1688 sourcing, supplier inquiries and repeat purchase selection, without payment or order submission.
---

# 1688 选品助手

本技能把 WorkBuddy 的视觉理解和已授权浏览器操作与本地采购工作台连接。工作台不是1688接口；没有登录或数据访问能力时必须如实报告，不伪造搜索、客服回复、好评比例或加购成功。

## 启动与用户入口

1. 在包含 `server.py` 的完整原型目录运行 `python3 server.py --port 3000`（Windows可用 `py`）。默认仅监听本机；不关闭现有占用端口的其他服务。
2. 让用户打开本机工作台，上传原图或填写原购商品，提供关键规格和采购数量。
3. 主次偏好必须由用户点选「价格」「评价表现」「发货速度」中的两个不同选项。不要求用户填写权重或自然语言排序；不替用户默选。
4. 用户在工作台建立采购单后，复制「采集任务」到当前对话。没有采购单ID时，用下面CLI的 `list` 查找，不能猜测ID。

脚本路径为本技能内 `scripts/procurement.py`。以下以 `CLI` 指代其实际绝对路径，执行时正确引用路径，不使用字面占位符：

```text
python3 CLI list
python3 CLI task --task TASK_ID
python3 CLI image --task TASK_ID --output ORIGINAL_IMAGE_PATH
```

CLI不输出原图base64。读取原图应使用 WorkBuddy 自身图片查看能力。原图不足以识别尺寸、材质、型号时，先让用户确认规格，再采集候选。不能把外观相似自动当同款。

如果用户直接在对话中给出图片，先引导其进入工作台完成两个偏好的点选。图片或需求可由用户在工作台保存，避免在聊天中来回填写。

## 采集与平台操作

- 使用 WorkBuddy 官方浏览器操控能力和用户本人1688账号，不自行安装未知采集插件，不读取、导出、粘贴Cookie，不使用私有接口或验证码绕过方法。
- 遇到登录、滑块、图片验证码、短信或扫码验证时，按 [浏览器工作流](references/browser-workflow.md) 用workflow pause保存阶段、原标签引用和已完成链接；停止受阻步骤并交还用户。用户点击「我已处理，请复核」仅请求复核，必须由执行器在原标签观察页面可用后上报workflow verify才能继续。明确风控拒绝时停止当前任务。云端任务不能假定拥有本地浏览器登录态。
- 用户提供原图时，必须优先在1688官方以图搜图入口上传该原图，并确认已进入图搜结果。关键词只能在图搜不可用或没有合适结果、用户明确同意后补搜，不能静默替代。每个候选记录sourceMethod及sourceEvidence。向1688上传用户图片前，说明使用目的并确认用户授权。
- 先建立最多10个候选，不足不凑数。平台推荐顺序只用于发现候选，不等同于质量排名。
- 在已授权可见页面逐个核对商品链接、店铺、选定规格、采购数量对应的阶梯报价、运费、起订量、在售状态、评价统计及样本量、销量口径、发货承诺。不要将起步价、最低SKU价格或不适用优惠当作本次报价。
- 无法核实的数字用 `null`，不能填0；0元运费仅在确认包邮后使用。规格状态为 `unknown` 时不会参与最终推荐。
- 「评价表现」在v0.1使用平台可读取的评价比例及样本量。若平台不提供可靠比例，保留未知并告知用户；不得用店铺服务分换算好评率。不同统计口径必须在来源文本中保留。
- 每条信息都记录来源、原文要点、采集时间。客服说法和平台数据分开描述。

JSON结构见 [候选字段](references/candidate-schema.md)，模板在 [candidate-template.json](references/candidate-template.json)。先写UTF-8文件再导入，不能把来源文字直接拼进shell命令：

```text
python3 CLI import --task TASK_ID --file CANDIDATES_JSON
```

这是替换候选池的操作，仅在该采购单未确认方案时允许。导入会重新生成候选ID；后续应重新读取任务，不能使用旧ID。

## 客服核实与近期活动

使用 `inquiries` 读取按店铺合并的询价草稿。只针对未排除候选询问；先读页面信息，再补问缺失项、规格差异、实际发货和近期活动。

```text
python3 CLI inquiries --task TASK_ID
```

本技能要求：向实际商家发送前展示店铺、涉及商品及消息内容，并取得用户对本次批次询价的明确确认。仅有生成草稿不等于发送成功；当前聊天不应无条件对外发消息。不得发送账号凭据、历史订单列表或无关个人资料。

用户确认后，可在平台内按店铺发送。发送后核对页面回执。等待答复不要无限阻塞；给用户返回初步比较和待回复项。不能把发送中、已读或等待回复写成已核实。

客服回复逐字保存在 `reply`；从明确答复提取字段，标记 `evidence` 为客服原文及时间；评价/销量尽量以平台可见数据为准。回复含糊仍保留null。

活动分为未知、无已知活动、提及但条件不明、条件已记录四类。记录日期、优惠、适用条件、来源；不预扣未来优惠，不自动延迟采购，用户在确认方案时选择「现在采购」或「等待活动」。

```text
python3 CLI update --task TASK_ID --candidate CANDIDATE_ID --file VERIFIED_PATCH_JSON
```

## 推荐、确认和复用

工作台先过滤硬条件，再按第一侧重点排序，仅第一项相同时按第二项排序。不要以模型的综合分覆盖用户选择。

介绍首选及必要备选，解释规格、含运费总价、评价证据、发货和活动风险。用户在工作台点选确认，或在对话明确确认后，用以下CLI保存方案：

```text
python3 CLI confirm --task TASK_ID --candidate CANDIDATE_ID --decision buy_now
python3 CLI confirm --task TASK_ID --candidate CANDIDATE_ID --decision wait
```

同一采购单重复确认相同方案会返回同一记录，不重复创建。本版只保存方案和本地待购清单，不加入1688购物车，不提交订单，不选择先用后付，不支付。

复用已确认方案时使用 `repurchase`：它会建立新采购单并清空旧报价、发货和活动的核实状态；保留链接及采购要求供重新核对。对于用户提供的多个复购商品，逐项建立独立采购单；v0.1不支持同一采购单多个商品的混合数量和合单优化，必须说明，不可悄悄按统一数量采购。

```text
python3 CLI repurchase --task TASK_ID
python3 CLI export --task TASK_ID --output PROCUREMENT_RECORD_JSON
```

## 当前能力边界

排序、导入、核验记录、活动决策、确认、导出及复用由程序实现且可离线验证。图片理解、1688搜索、历史订单访问和客服消息依赖 WorkBuddy 本身的工具及用户登录，本技能不宣称已通过真实账号端到端验证。无法执行时交付现有结果与明确受阻步骤，不把示例数据冒充实时选品。


## v0.1.1 浏览器接续工具

```text
python3 CLI workflow --task TASK_ID --file WORKFLOW_JSON
```

工作流操作、图搜来源和复核示例见 [browser-workflow.md](references/browser-workflow.md)。本版实现的是进度保存及人工验证接续，不包含自动解滑块算法；网页工作台不替代浏览器实测。
