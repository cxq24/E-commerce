# 图搜优先与验证接续（v0.1.1）

本工作流记录的是 WorkBuddy 浏览器执行器上报的观察。网页工作台不独立连接1688，不自动识别或解答滑块，不证明页面观察一定正确。必须在用户实际浏览器中联调。

## 1688图片搜索

1. 读取任务原图；必要时通过 `image` 命令保存为本地文件供查看及上传。不能用示例图替代。
2. 在1688页面实际找到相机/以图搜图入口。页面结构可变化，不能硬编码不存在的入口坐标。
3. 按用户授权上传原图；确认页面实际进入图片搜索结果，才记录 `sourceMethod: "image"`。
4. 每个候选填写 `sourceEvidence`，说明来自本次原图的图搜结果及采集时间。视觉相似仍需检查规格、材质、包装和数量。
5. 图搜不可用或无合适候选时，说明受阻原因。用户可在采集任务弹窗点「图搜不可用时，允许关键词补搜」，明确同意后才允许关键词候选参与推荐。没有图搜来源且没有补搜授权，不得以关键词结果冒充图搜完成。

## 保存进度与暂停

CLI使用 `workflow --task TASK_ID --file WORKFLOW_JSON`，JSON不要直接拼到shell。每到一个有效检查点或出现验证时保存当前阶段、原标签引用和已完成商品链接；列表最大100个。不记录Cookie、短信码、密码或网页会话参数。

暂停示例（以下字段必须替换成实际观察，不能照抄示例声称遇到了验证）：

```json
{
  "action": "pause",
  "kind": "slider",
  "stage": "detail_verification",
  "tabRef": "原浏览器工具返回的标签引用",
  "pageUrl": "https://detail.1688.com/offer/实际商品ID.html",
  "completedUrls": [],
  "note": "当前商品规格页出现滑块，需要用户在原标签完成验证。"
}
```

kind支持 `slider`、`image_captcha`、`login`、`sms`、`scan`、`risk_control`。普通滑块或登录要求不等于明确风控拒绝；只有页面明确拒绝访问时使用risk_control。后者会停止当前任务，不允许通过换路线或改状态自动续跑。

stage支持 `image_search`、`candidate_collection`、`detail_verification`、`supplier_inquiry`、`comparison`。

无验证的进度使用同样字段并将action设为 `checkpoint`。暂停时不可用checkpoint绕过状态锁。完成链接仅用于去重与定位进度，不把已保存URL当登录凭据；页面查询参数和片段会被移除，应保留原浏览器标签以继续会话。

## 人工处理与复核

1. 暂停后通知用户在**原浏览器标签**处理验证，执行器停止向受阻页面发送操作。不无限刷新、模拟验证请求、改变指纹或接入不明打码服务。
2. 用户在工作台点击「我已处理，请复核」；状态只进入 `recheck_required`，并不假定验证已通过。
3. 执行器重新读取同一标签，确认验证控件消失且目标页面可用，记录可见页面依据。不要仅凭用户点击或URL变化判成功。
4. 用当前验证ID报告复核：

```json
{
  "action": "verify",
  "verificationId": "pause响应中的实际challenge.id",
  "tabRef": "与暂停时相同的原标签引用",
  "pageUsable": true,
  "verificationPresent": false,
  "evidence": "填写实际观察到的目标页面标题、商品信息或操作入口，并确认验证控件已消失"
}
```

5. 如仍有验证，重新pause并告知用户实际情况；不得伪造以上布尔值。复核通过后从原阶段继续，不重复发送询价，不清空原候选池。

## 开源工具调研与范围

- [Playwright](https://github.com/microsoft/playwright)：网页操控、可见状态检查和自动化测试基础；本项目本地界面测试已使用它，不等于已经实现1688搜图适配。
- [Browser Use](https://github.com/browser-use/browser-use)：浏览器Agent项目；其开源执行器和配套云服务能力需要分别核实，不能把云服务宣传等同于本地开源能力。
- [ddddocr](https://github.com/sml2h3/ddddocr)：提供OCR和滑块图像匹配等能力；图像定位不等于平台完整验证成功。本版不安装或集成自动验证码求解器。

上述链接是公开项目资料，不是对这些项目在1688的可用性、合规性或通过率背书。此次实现的是可观察、可接管、可复核的恢复流程。

当前工作台没有主动唤醒WorkBuddy的回调。用户点「我已处理，请复核」后，需要回到原对话说「继续复核」；执行器在下一轮读取工作流并复核原标签。不要宣称按钮会自动唤醒或操控WorkBuddy。
