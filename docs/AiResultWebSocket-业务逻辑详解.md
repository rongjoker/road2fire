# AiResultWebSocket 业务逻辑详解

> **项目:** Transync AI (同言翻译)  
> **文件:** `TranSyncServer/.../websocket/airesult/AiResultWebSocket.java`  
> **分析日期:** 2026-06-14

---

## 一、整体定位

```
前端连 /api/ws/gpt → AiResultWebSocket → DashScope Qwen GPT → 流式返回 → 前端展示
```

只处理 **一个 action：START**，整个生命周期就是：「取原文 → 拼 prompt → 调 GPT → 流式推结果 → 保存」。

与另外两个 WebSocket 的对比：

| | `/ws/asr` (CoreTrans) | `/ws/gpt` (AiResult) | `/ws/speech` (Speech) |
|---|---|---|---|
| 业务 | 实时语音翻译 | AI 会议总结 | 旧版翻译（兼容） |
| 输入 | 音频流 (Binary) | 纯文本 prompt | 音频流 |
| 输出 | 识别+翻译结果 | Markdown 纪要 | 识别+翻译结果 |
| 状态 | ⭐ 主力 | 正常 | 🔻 废弃/转发 |

---

## 二、类结构

```
CommonWebSocket<AiResultSessionState>        ← 父类，处理 WebSocket 连接/JSON 解析
    ↑
AiResultWebSocket                            ← 子类，实现 handleActionMessage
    │
    ├── AiResultSessionState                 ← 会话状态（持有 GenerationResult + TransTaskAnalysis）
    ├── AiResultStartActionMsg               ← 前端入参 { taskId, lang, sysRole }
    ├── GptResponse                          ← 返回给前端 { text, finishReason }
    │
    └── 依赖服务
        ├── ITransTaskService                ← 查翻译任务
        ├── ITransTaskContentService         ← 查翻译原文（拼接给 GPT）
        ├── ITransTaskAnalysisService        ← 读写 AI 分析记录
        ├── IGptService                      ← 调 DashScope GPT
        └── AiSummaryPromptUtils             ← 拼 prompt 工具类
```

### 关键类说明

**AiResultStartActionMsg** — 前端入参：
```java
public class AiResultStartActionMsg extends CommonGptStartActionMsg {
    private String taskId;   // 翻译任务 ID
    private String lang;     // AI 总结输出语言代码 (zh/en/ja/ko...)
}
```

**GptResponse** — 每次流式推送：
```java
public class GptResponse {
    private String text;          // 当前 token 的增量文本
    private String finishReason;  // 结束原因（null=进行中, "stop"=正常结束, ...）
}
```

**AiResultSessionState** — 会话状态：
```java
public class AiResultSessionState extends CommonSessionState {
    private GenerationResult result;          // 当前 GPT 返回结果
    private TransTaskAnalysis taskAnalysis;   // 关联的分析记录
}
```

---

## 三、核心流程（按时间线）

### 📥 阶段 1：接收 START 请求 (line 78-112)

```
前端 send({ action: "START", data: { taskId, lang, sysRole } })
         │
         ▼
handleActionMessage() → case START → handleStart()
         │
         ├── ① 解析 taskId（String → Long）
         ├── ② 鉴权：ensureTaskAccessibleForSession()
         │       校验 task.userId == session.userId
         │       校验 enterpriseAccountId 归属
         ├── ③ 解析目标语言：zh / en / ja / ko ...（默认 en）
         └── ④ 查/建 TransTaskAnalysis 记录
```

```java
// line 66-76: action 路由
@Override
protected void handleActionMessage(CommonWsMessage message, AiResultSessionState state) {
    switch (message.getAction()) {
        case WsAction.START:
            AiResultStartActionMsg startMessage = JSON.parseObject(
                    JSON.toJSONString(message.getData()), AiResultStartActionMsg.class);
            handleStart(startMessage, state);
            break;
        default:
            log.info("未知的消息类型: {}", message.getAction());
    }
}
```

---

### 🔍 阶段 2：准备素材 (line 114-153)

```
         ┌── 查 trans_task_analysis 表
         │   条件: transTaskId + lang, 取最新一条
         │
         ├── 不存在 → 从 trans_task_content 拼原文
         │     content.getSourceText() 逐条拼接
         │     → new TransTaskAnalysis() → save()
         │
         ├── 存在但无 text → 同上，拼原文
         │
         └── 存在且有 text → 直接用 taskAnalysis.getText()
              （可能是之前中断重试的场景）
         
         然后做两重校验：
         ├── content.length() < 100 → 拒绝："内容太短无法总结"
         └── aiResult 已有值 → 拒绝："已生成过总结，勿重复"
```

```java
// line 114-120: 查历史分析记录
TransTaskAnalysis taskAnalysis = transAnalysisService.getOne(
        new LambdaQueryWrapper<TransTaskAnalysis>()
                .eq(TransTaskAnalysis::getTransTaskId, taskId)
                .eq(TransTaskAnalysis::getLang, finalTargetLang)
                .orderByDesc(TransTaskAnalysis::getUpdateTime)
                .last("LIMIT 1"));

// line 122-141: 构建原文素材
StringBuilder sb = new StringBuilder();
if (taskAnalysis == null || !StringUtils.hasText(taskAnalysis.getText())) {
    List<TransTaskContent> contentList = transTaskContentService.getTotalContent(taskId);
    for (TransTaskContent content : contentList) {
        if(StringUtils.hasText(content.getSourceText())) {
            sb.append(content.getSourceText());
        }
    }
    taskAnalysis = new TransTaskAnalysis();
    taskAnalysis.setTransTaskId(taskId);
    taskAnalysis.setLang(finalTargetLang);
    taskAnalysis.setText(sb.toString());
    taskAnalysis.setAiStatus(TransTaskAnalysis.STATUS_PARSING);
    transAnalysisService.save(taskAnalysis);
}

// line 143-153: 校验
String content = sb.toString();
if (content.length() < 100) {
    serviceError(state, "内容太短无法总结", true);  // line 145
    return;
}
if (StringUtils.hasLength(taskAnalysis.getAiResult())) {
    serviceError(state, "已生成过总结，勿重复", true);  // line 151
    return;
}
```

---

### 🚀 阶段 3：调 GPT 流式生成 (line 160-191)

```java
// line 160-163: 构建 prompt
List<Message> messages = AiSummaryPromptUtils.buildSummaryMessages(
        finalTargetLang,
        content,
        message.getSysRole());

// line 167-185: 流式调用 GPT
state.setSubscription(gptService.streamCallWithMessage(messages)
        .doOnSubscribe(disposable -> {
            // 订阅成功 → 回复前端 START_RESPONSE { taskId, lang }
            WsMessage response = WsMessage.success(WsAction.START_RESPONSE, responseData);
            state.sendMessage(response);
        })
        .subscribe(
                result -> sendResultToClient(result, state),  // 每个 token 推送
                error -> {
                    // 出错 → 标记 ERROR → 推错误消息 → 关闭连接
                    markAnalysisError(state);
                    String errorMessage = handleAiSummaryError(error, finalTargetLang);
                    serviceError(state, errorMessage, true);
                }
        ));
```

---

### 📤 阶段 4：流式推结果 + 完成保存 (line 210-261)

这是 $`sendResultToClient()`$ 的核心逻辑——每次 GPT 返回一个 token chunk 都会触发。

```
GPT 每次返回一个 token chunk
         │
         ▼
sendResultToClient(GenerationResult, state)
         │
         ├── 校验 result / output / text 非空
         │
         ├── ① 推给前端: WsMessage.success(AI_RESULT, { text, finishReason })
         │     前端 handleAiResult() 接收 → 逐字展示
         │
         ├── ② finishReason != null && != "null" ?
         │      │
         │      ├── YES → GPT 结束了
         │      │   ├── ensureFinalSummaryTargetLanguage() ← 语言校验
         │      │   │   如果 GPT 输出语言不对 → 用 rewrite prompt 重写一次
         │      │   │
         │      │   ├── analysis.setAiResult(finalText)    ← 保存最终文本
         │      │   ├── analysis.setAiStatus(COMPLETED)    ← 标记完成
         │      │   ├── transAnalysisService.updateById()  ← 写库
         │      │   │
         │      │   └── serviceFinish(state)               ← 发 FINISH 给前端
         │      │                                          ← 📌 AI 命名应插这里
         │      │
         │      └── NO → 继续等下一个 token
```

关键代码：

```java
// line 234-254
try {
    state.setResult(result);
    // ① 推每一个 token 给前端
    WsMessage response = WsMessage.success(WsAction.AI_RESULT, 
        new GptResponse(text, output.getFinishReason()));
    state.sendMessage(response);
    
    // ② GPT 结束了？
    if (output.getFinishReason() != null && !"null".equals(output.getFinishReason())) {
        if (state.getResult() != null) {
            TransTaskAnalysis analysis = state.getTaskAnalysis();
            
            // 语言兜底
            String finalText = ensureFinalSummaryTargetLanguage(
                    analysis.getTransTaskId(),
                    analysis.getLang(),
                    state.getResult().getOutput().getText(),
                    state);
            
            // 保存最终结果
            analysis.setUpdateTime(null);
            analysis.setAiResult(finalText);
            analysis.setAiStatus(TransTaskAnalysis.STATUS_COMPLETED);
            transAnalysisService.updateById(analysis);
        }
        serviceFinish(state);  // ← 通知前端完成
    }
} catch (Exception e) {
    markAnalysisError(state);
    serviceError(state, errorMessage, true);
}
```

---

### 🔄 语言兜底机制 (line 263-283)

```
ensureFinalSummaryTargetLanguage()
         │
         ├── GPT 输出语言 ≈ 目标语言？ → 直接通过
         │
         └── 不匹配（比如要 en 却出了 zh）
              → gptService.callWithMessage(buildRewriteMessages())
              → 用 rewrite prompt 让 GPT 翻译/重写
              → 把重写结果推给前端（覆盖原结果）
              → 返回重写后的文本
              → 仍不匹配 → 抛异常
```

```java
// line 263-283
private String ensureFinalSummaryTargetLanguage(Long taskId,
                                                String targetLang,
                                                String generatedText,
                                                AiResultSessionState state) throws Exception {
    if (AiSummaryPromptUtils.isLikelyInTargetLanguage(targetLang, generatedText)) {
        return generatedText;  // 语言匹配，直接通过
    }
    log.warn("AI总结输出语言不匹配，尝试重写: taskId={}, lang={}", taskId, targetLang);
    
    // 用 rewrite prompt 重写
    GenerationResult rewriteResult = gptService.callWithMessage(
            AiSummaryPromptUtils.buildRewriteMessages(targetLang, generatedText));
    String rewrittenText = extractGenerationText(rewriteResult);
    
    if (!StringUtils.hasText(rewrittenText)
            || !AiSummaryPromptUtils.isLikelyInTargetLanguage(targetLang, rewrittenText)) {
        throw new IllegalStateException("AI summary output target language mismatch");
    }
    
    // 把重写结果推给前端
    state.sendMessage(WsMessage.success(WsAction.AI_RESULT, 
        new GptResponse(rewrittenText, finishReason)));
    return rewrittenText;
}
```

---

## 四、全部 Action 一览

| Action | 触发方 | 作用 |
|--------|--------|------|
| `START` | 前端 `useTransAiResult.ts:135` | 发起 AI 总结 |
| `STOP` | 前端 `useTransAiResult.ts:162` | 中断 AI 生成 |

> 注意：AiResultWebSocket 没有显式的 `case WsAction.STOP`，STOP 由父类 `CommonWebSocket` 处理（关闭订阅 + 清理 session）。

---

## 五、错误处理一览

| 场景 | 处理方式 | aiStatus |
|------|---------|----------|
| taskId 为空 | `serviceError(state, "need task id", close=true)` | — |
| 任务不属于当前用户 | `serviceError(state, "task not found", close=true)` | — |
| 不支持的语言 | `serviceError(state, "unsupported language", close=true)` | — |
| 原文 < 100 字符 | `serviceError(state, "内容太短", close=true)` | — |
| 已生成过总结 | `serviceError(state, "已生成过", close=true)` | — |
| GPT 订阅失败 | `markAnalysisError(state)` + `serviceError()` | -1 (ERROR) |
| 敏感内容检测失败 | `serviceError(state, "内容不当", close=true)` | — |
| GPT 输出语言不匹配 | 自动 rewrite；仍不匹配则抛异常 | — |

---

## 六、数据流图

```
┌── 前端 ──┐          ┌── AiResultWebSocket ──┐          ┌── 数据库 ──┐
│           │  START   │                        │ 查询     │            │
│ TaskDetail│─────────→│ ① 鉴权 + 解析参数       │────────→│ trans_task │
│   View    │          │                        │          │ trans_task │
│           │←─────────│ ② START_RESPONSE       │←────────│ _content   │
│           │          │                        │ 保存     │ trans_task │
│           │ AI_RESULT│                        │────────→│ _analysis  │
│           │←─────────│ ③ 流式推送每个 token    │          │            │
│           │  (×N)   │                        │          │            │
│           │          │                        │          │            │
│           │  FINISH  │ ④ 保存 aiResult         │          │            │
│           │←─────────│    analysis.status=2   │          │            │
└───────────┘          │    serviceFinish()     │          └────────────┘
                       └────────────────────────┘
                               │
                               ▼
                       ┌── DashScope GPT ──┐
                       │  Qwen 大模型        │
                       │  streamCall 流式    │
                       └────────────────────┘
```

---

## 七、关联的前端逻辑

| 文件 | 行号 | 角色 |
|------|------|------|
| `useTransAiResult.ts` | 100-151 | `startTransTask()` — 连接 `/ws/gpt` + 发 START |
| `useTransAiResult.ts` | 43 | 注册 `AI_RESULT` 事件处理器 |
| `useTransAiResult.ts` | 80-82 | `handleAiResult()` — 逐字渲染 AI 文本 |
| `useTransAiResult.ts` | 85-88 | `handleFinish()` — AI 总结完成回调 |
| `TaskDetailView.vue` | 445 | `startTransTask()` — 用户点击「开始总结」按钮 |

---

## 八、关键数据库表

| 表 | 字段 | 说明 |
|----|------|------|
| `trans_task_analysis` | `trans_task_id` | 关联的翻译任务 |
| | `lang` | 总结语言 (zh/en/ja/ko...) |
| | `text` | 给 GPT 的原文素材 |
| | `ai_result` | GPT 返回的 Markdown 纪要 |
| | `ai_status` | 0=待解析, 1=解析中, 2=完成, -1=错误 |
| `trans_task_content` | `source_text` | 识别的原始文本（逐条保存） |
| `trans_task` | `name` | 任务名称（当前为时间戳） |
| | `use_custom_name` | 是否自定义名称 |

---

## 九、与 AI 自动命名的关系

当前 `serviceFinish(state)` 只是通知前端「完成了」，**没有任何更新 `TransTask.name` 的逻辑**。

**插入点就在 line 248-253 之间：**

```java
// ===== 已有：保存 AI 结果 ===== (line 248-250)
analysis.setAiResult(finalText);
analysis.setAiStatus(TransTaskAnalysis.STATUS_COMPLETED);
transAnalysisService.updateById(analysis);

// ===== 📌 新增：AI 自动命名 =====
String aiTitle = generateTaskTitle(finalText);  // 调轻量 GPT 生成标题
TransTask task = transTaskService.getById(analysis.getTransTaskId());
task.setName(aiTitle);
task.setUseCustomName(true);
transTaskService.updateById(task);

// ===== 已有：通知前端完成 ===== (line 253)
serviceFinish(state);
```

**为什么这个点最合适：**

1. `finalText`（完整 Markdown 会议纪要）此时已就绪，可直接取前几行或调 GPT 提取标题
2. 此时任务已经结束，不会与实时翻译流程冲突
3. 设 `useCustomName=true` 后，前端 `getTaskDisplayName()` 无需任何改动即可自动展示新名称
4. 如果生成标题失败，不影响已保存的 AI 总结结果（降级为保留时间戳）
