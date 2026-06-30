# CoreTrans `handleStart` 与 ASR 启动调用链路详解

本文围绕下面两个问题展开：

1. `handleStart(...)` 之后，后端是如何一步步启动 ASR 的。
2. `emitOriginalAsrResult(...)` 在整条链路中到底负责什么，它是不是“调用 ASR”的地方。

结论先说：

- `emitOriginalAsrResult(...)` 不是调用 ASR 的地方。
- 它的职责是：把已经从 provider 收到并整理好的原文，封装成 `AsrResult`，然后通过回调送回业务主链路。
- 真正发起 ASR 的统一入口是 `IAsrService.startRecognition(...)`。
- 在当前 Soniox 链路下，具体实现类是 `CoreTransAsrService`，真正消费 provider 返回结果的是 `SonioxWebSocketListener`。

---

## 1. 顶层入口：WebSocket 收到 START 消息

前端启动实时任务时，会通过 WebSocket 发 `START` 消息。

入口在：

- `CoreTransWebSocket.handleActionMessage(...)`
- 当 `message.getAction()` 是 `WsAction.START` 时：
  - 先把消息体反序列化成 `StartActionMessage`
  - 然后调用 `handleStart(startMessage, state)`

对应代码位置：

- `CoreTransWebSocket.java:217`
- `CoreTransWebSocket.java:429`
- `CoreTransWebSocket.java:433`

这一层的职责是：

- 接住前端 START 指令
- 校验当前 session 状态
- 开始准备一次实时翻译 / 实时识别任务

---

## 2. `handleStart(...)` 做了什么

`handleStart(StartActionMessage message, CoreTransSessionState state, String responseAction)` 是这条链路真正的业务起点。

它会做几件大事：

1. 校验当前 session 是否已在转写中。
2. 解析启动参数，例如：
   - 语言对
   - 模型
   - modeCode
   - translationMode
   - aiContextData
   - vocabularyId
3. 通过模型路由和 provider 注册表，选出本次应该使用的 `IAsrService` 实现。
4. 创建一次 `StartAttemptContext`，也就是“本次启动尝试”的运行上下文。
5. 调用 `openStartAttempt(...)` 真正把 ASR、翻译、音频处理器等都挂起来。

相关关键位置：

- `CoreTransWebSocket.java:562` 开始创建 attempt
- `CoreTransWebSocket.java:578` 调用 `openStartAttempt(flow, attempt)`

可以把它理解成：

`handleStart(...)` 负责“组装启动方案”，但还没有真正连上 provider。

---

## 3. `StartAttemptContext` 里有哪些关键内容

在真正启动前，后端会先准备一个 `StartAttemptContext`，里面会包含：

- 这次选中的 `asrService`
- `asrProvider`
- `actualAsrModel`
- `translationMode`
- `vocabularyId`
- `channelConfigs`
- `audio processors`
- `CompositeDisposable subscriptions`

在当前实时链路里，这一步相当于：

- 先把本次任务要用哪家 ASR、哪种模型、几个通道、什么翻译模式全部定下来
- 然后再真正启动 provider 连接

---

## 4. 真正启动的一步：`openStartAttempt(...)`

真正进入 ASR 启动的是：

- `CoreTransWebSocket.openStartAttempt(...)`
- 代码位置：`CoreTransWebSocket.java:739`

这个方法里会做几件关键事：

1. 初始化任务对象 `TransTask`。
2. 把 `attempt.processors` 挂到 `state.audioProcessors` 上。
   - 代码位置：`CoreTransWebSocket.java:764`
3. 遍历 channel，为每个 channel 启动一次识别订阅。
4. 在循环里调用：
   - `attempt.asrService.startRecognition(...)`
   - 代码位置：`CoreTransWebSocket.java:798`

这一句是整条链路里“真正调用 ASR provider”的统一入口。

也就是说，到了这里，后端才正式开始：

- 建立 provider 连接
- 准备把前端发来的音频帧送进去
- 准备接收 provider 的识别结果

---

## 5. 统一 ASR 接口：`IAsrService.startRecognition(...)`

所有 ASR provider 都实现同一个接口：

- `IAsrService.startRecognition(...)`
- 定义位置：`IAsrService.java:21`

这个接口的输入包括：

- `CoreTransSessionState state`
- `AsrParam param`
- `PublishProcessor<ByteBuffer> audioStream`
- `Consumer<AsrResult> resultCallback`
- `Consumer<AsrTranslateResult> translateResultCallback`
- `Consumer<Throwable> errorCallback`
- `Runnable connectionCallback`

这几个参数很关键：

- `audioStream`：后续前端音频帧会不断灌进来
- `resultCallback`：provider 产生“原文结果”时回调
- `translateResultCallback`：provider 直接产生“译文结果”时回调
- `errorCallback`：出错时回调

所以 `startRecognition(...)` 的本质就是：

- 启动 provider 会话
- 建立音频输入流
- 注册识别结果 / 翻译结果 / 错误回调

---

## 6. 当前 Soniox 实现：`CoreTransAsrService.startRecognition(...)`

如果这次选择的是 Soniox，对应实现类是：

- `CoreTransAsrService`
- 关键入口：`CoreTransAsrService.startRecognition(...)`
- 代码位置：`CoreTransAsrService.java:113`

这个方法的职责主要是：

1. 初始化运行态标记
   - `isDisposed`
   - `isRestarting`
   - `currentDisposableRef`
2. 构造 Soniox 的运行配置、重连控制、endpoint plan。
3. 构造 provider 连接失败/重启/暂停等回调。
4. 调用 `startEndpointPlan(...)` 去真正建立连接。

其中：

- `startEndpointPlan(...)` 会根据 endpoint fallback 配置决定连哪个 Soniox endpoint
- 如果没有 fallback，就直接创建单连接

相关位置：

- `CoreTransAsrService.java:250` 左右：`startEndpointPlan(...)`
- `CoreTransAsrService.java:296`：`coordinator.start()`

---

## 7. 真正建立 Soniox 连接：`createConnection(...)`

在 Soniox 实现里，真正发起 WebSocket 连接的是：

- `CoreTransAsrService.createConnection(...)`

这个方法内部会：

1. 创建 `OkHttpClient`
2. 根据连接模式配置代理 / timeout
3. 创建 `SonioxHealthMonitor`
4. 创建 `SonioxWebSocketListener`
5. 构造 `Request`
6. 调用：
   - `client.newWebSocket(request, listener)`

这是 Soniox provider 连接真正建立的时刻。

也就是：

- `handleStart(...)` 不是在这里调用 provider
- `openStartAttempt(...)` 也只是调统一接口
- 到 `CoreTransAsrService.createConnection(...)` 这里，才是 Soniox WebSocket 真正起飞

---

## 8. 前端音频是怎么进入 ASR 的

连接建立后，前端会持续通过 WebSocket binary message 把音频帧发给后端。

入口在：

- `CoreTransWebSocket.handleBinaryMessage(...)`

关键逻辑：

1. 从 `state.audioProcessors` 里拿到 processor 数组
   - `CoreTransWebSocket.java:265`
2. 把收到的 `BinaryMessage` 转成 `byte[]`
3. 为每个 processor 包装成 `ByteBuffer`
4. 调用 `processor.onNext(buffer)`

这些 processor 正是之前 `openStartAttempt(...)` 挂到 state 上的 `attempt.processors`。

也就是说音频路径是：

前端麦克风音频
-> WebSocket binary
-> `handleBinaryMessage(...)`
-> `PublishProcessor<ByteBuffer>`
-> `IAsrService.startRecognition(...)` 里注册的 provider 音频流订阅
-> Soniox WebSocket

---

## 9. Soniox 返回结果后，谁来处理

Soniox 返回识别结果时，会进入：

- `SonioxWebSocketListener.onMessage(...)`

关键位置：

- `SonioxWebSocketListener.java` 中 `onMessage(...)`

这里的流程是：

1. 收到 provider 返回的 JSON 字符串
2. 反序列化成 `SonioxResponse`
3. 调用 `processSonioxResponse(response)`
4. 再进入 `processTokenGroup(...)` 按 token 组处理

也就是说，provider 的原始文本不是直接进业务逻辑，而是先经过 listener 做 token 清洗、拼接、final/non-final 拆分。

---

## 10. `processTokenGroup(...)` 在做什么

`processTokenGroup(...)` 是 Soniox 原文/译文分流的核心方法。

它会：

1. 遍历 provider token
2. 调 `cleanTokenText(...)` 清理 token 文本
   - 当前只去掉 `-`
3. 把 token 拼成完整 text
4. 判断这一组 token 是：
   - 原文 `original`
   - 译文 `translated`
5. 如果是原文，则调用 `emitOriginalAsrResult(...)`
6. 如果是译文，则构建 `AsrTranslateResult`

关键位置：

- `SonioxWebSocketListener.java:1064` `processTokenGroup(...)`
- `SonioxWebSocketListener.java:1085` `cleanTokenText(...)`
- `SonioxWebSocketListener.java:1228` `emitOriginalAsrResult(...)`

---

## 11. `emitOriginalAsrResult(...)` 到底做什么

这是最容易误会的地方。

`emitOriginalAsrResult(...)` 不负责“调用 ASR”，而负责：

- 把已经整理好的原文文本封装成 `AsrResult`
- 补齐 sentenceId / transType / lang / finalIndex / sentenceEnd / vadEnd / 时间戳
- 通过 `resultCallback.accept(asrResult)` 把结果交回业务主链路

关键位置：

- 方法定义：`SonioxWebSocketListener.java:1280`
- 设置原文文本：`SonioxWebSocketListener.java:1294`
- 调用回调：`SonioxWebSocketListener.java:1307`

所以它更准确的角色是：

- “原文结果投递器”
- 不是“ASR 调用器”

---

## 12. `resultCallback.accept(asrResult)` 之后去哪了

在 `openStartAttempt(...)` 调 `startRecognition(...)` 的时候，传进去的原文回调是：

- `asrResult -> handleOptimizedAsrResult(asrResult, config, flow.state, flow.firstRealtimePayloadSent)`
- 位置：`CoreTransWebSocket.java:802`

也就是说：

`emitOriginalAsrResult(...)`
-> `resultCallback.accept(asrResult)`
-> `CoreTransWebSocket.handleOptimizedAsrResult(...)`

后面这个方法才会继续：

- 保存 ASR 原文
- 发前端原文消息
- 交给后置翻译队列
- 触发多目标翻译等逻辑

---

## 13. `job.sourceText` 是从哪里来的

如果你继续往后看后置翻译队列，`DirectionalTranslationQueueManager` 里：

- `TranslationJob` 构造时直接做：
  - `this.sourceText = asrResult.getText();`
- 位置：`DirectionalTranslationQueueManager.java:1391`

所以：

- `job.sourceText`
- 来源于 `AsrResult.text`
- 而 `AsrResult.text`
- 来源于 `emitOriginalAsrResult(...)` 传入的 `text`
- 而那个 `text`
- 来源于 Soniox provider 返回 token 拼出来的结果

因此如果你看到 `job.sourceText` 是简体，说明在进入队列前它就已经是简体了。

---

## 14. 一条完整链路串起来

把整条链路压缩成一条线，就是：

1. 前端发送 `START`
2. `CoreTransWebSocket.handleActionMessage(...)`
3. `handleStart(...)`
4. 创建 `StartAttemptContext`
5. `openStartAttempt(...)`
6. `attempt.asrService.startRecognition(...)`
7. `CoreTransAsrService.startRecognition(...)`
8. `createConnection(...)`
9. `client.newWebSocket(request, listener)`
10. 前端不断发送音频 binary
11. `handleBinaryMessage(...)` -> `processor.onNext(...)`
12. Soniox 收到音频并返回 token/json
13. `SonioxWebSocketListener.onMessage(...)`
14. `processSonioxResponse(...)`
15. `processTokenGroup(...)`
16. `emitOriginalAsrResult(...)`
17. `resultCallback.accept(asrResult)`
18. `CoreTransWebSocket.handleOptimizedAsrResult(...)`
19. 如需后置翻译，再进入 `DirectionalTranslationQueueManager`
20. `TranslationJob.sourceText = asrResult.getText()`

---

## 15. 对排查问题最有价值的观察点

如果你要排查“原文为何变成简体”或者“到底哪层改写了文本”，最值得打日志的点有这几个：

1. `SonioxWebSocketListener.onMessage(...)`
- 看 provider 返回的原始 JSON
- 这一步可以确认 Soniox 原始返回是否已经是简体

2. `processTokenGroup(...)` 里 `textBuilder.toString()`
- 看 token 拼接后文本
- 这一步能确认是不是拼接阶段发生变化

3. `emitOriginalAsrResult(...)` 调 `asrResult.setText(text)` 之前
- 看投递给业务主链路前的原文

4. `DirectionalTranslationQueueManager.TranslationJob(...)`
- 看 `this.sourceText = asrResult.getText()` 时的值
- 这一步能确认进入翻译队列时到底拿到的是什么

如果这几个点一路都是简体，那么就不是队列改写，而是 provider 原始识别就已经是简体。

---

## 16. 最后结论

- `emitOriginalAsrResult(...)` 是“构建并投递原文结果”，不是“调用 ASR”。
- 真正调用 ASR 的统一入口是：
  - `attempt.asrService.startRecognition(...)`
- 当前 Soniox 实现里，真正建立 provider 连接的是：
  - `CoreTransAsrService.createConnection(...)`
- 真正处理 provider 返回文本的是：
  - `SonioxWebSocketListener.onMessage(...)` -> `processTokenGroup(...)`
- `job.sourceText` 来源于 `AsrResult.text`，不是在 `handleFinalJob(...)` 里生成的。

因此：

如果 `job.sourceText` 是简体，优先怀疑的是上游 ASR provider 返回本身就是简体，而不是 `emitOriginalAsrResult(...)` 或 `DirectionalTranslationQueueManager` 把它转成了简体。
