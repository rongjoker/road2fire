# 更新弹窗去重优化方案（2.1.1 最小改动版）

## 1. 背景与目标

当前 `2.1.1` 中，更新检查挂在 `HomePage` 的 `onMounted` 上。每次重新进入首页都会再次执行 `versionManager.checkUpdate()`，导致：

- APP 端：回首页可能重复弹
- Windows / mac 基座：回首页可能重复弹
- Web 端：刷新后如果版本比较状态没同步好，也可能重复弹
- `capacitor` 热更新：存在“本次使用内重复触发”和“更新已生效后仍无法准确停弹”的风险

目标行为统一为：

| 端 | 目标行为 |
| --- | --- |
| iOS / Android APP | 每次冷启动最多弹一次；不杀进程返回首页不再弹；升级到最新后彻底不弹 |
| Windows / mac 基座 | 与 APP 一致：每次冷启动最多弹一次；升级到最新后彻底不弹 |
| Web | 检测到新版本时弹一次；刷新后同版本不再弹；部署新版本后再次刷新可再弹一次 |
| `capacitor` 热更新 | 每次冷启动最多弹一次；同一次使用内不重复弹；当前运行 bundle 已升级到服务端最新 `capacitor` 版本后彻底不弹 |
| 强更 | 不受“本次已弹过”限制，继续允许弹出 |

要求：**改动量尽量小，不重构更新链路。**

---

## 2. 现有初步方案的合理性与不足

现有文档 `update-dialog-once-per-session.md` 的主方向是合理的：

1. 修 Web 端 `webOldBuildVersionCode` 的 stale ref 问题
2. 给 APP / 基座增加 session 级别去重

这是正确方向，但还不够完整，主要有 3 个问题。

### 2.1 问题一：只修 Web stale ref，不足以解决 APP / 基座重复弹

实际触发链在：

- `src/renderer/views/HomePage.vue`
- `src/renderer/stores/versionManager.ts`

`HomePage` 每次挂载都会：

1. `versionManager.initVersionInfo()`
2. `versionManager.checkUpdate()`

因此 APP、Electron 基座端的重复弹并不是 Web 特有问题，而是“页面重新挂载就会重复执行检查”。  
所以去重必须放在 `versionManager` 内部，而不是仅依赖页面生命周期。

### 2.2 问题二：`capacitor` 不能只按 `versionCode` 去重

当前 `capacitor` 更新逻辑是：

- 命中 `platform = 'capacitor'`
- 调 `startCapUpdate(newestAppVersion)`
- 内部通过 `CapacitorUpdater.download(...)`
- 再通过 `CapacitorUpdater.next(...)` 安排**下次启动**切换 bundle

这意味着：

- 热更新不是立刻生效
- 真正“更新完成”的时刻，是下次启动后运行到了新 bundle

如果只用 `sessionStorage(versionCode)` 去重：

- 本次使用内可以去重
- 但无法准确判断“更新是否已经真正生效”
- 如果同一原生壳版本下还有新的 `capacitor` 更新记录，只按 `versionCode` 也容易误吞新提示

### 2.3 问题三：缺少“已生效后彻底不弹”的明确判定

用户要求的关键点是：

> 当前运行 bundle 已经升级到服务端最新 `capacitor` 版本后，彻底不弹

这不能只靠“弹过一次”实现，而要靠“当前运行版本是否已经等于服务端目标版本”实现。

---

## 3. 推荐方案总览

推荐采用“两层去重 + 一个生效判定点”的最小改动方案：

### 3.1 第一层：统一的“本次会话只弹一次”

对以下端统一增加 **session 级** 去重：

- iOS
- Android
- Windows
- mac
- `capacitor`

实现方式：

- 使用 `sessionStorage`
- 记录“本次会话已经展示过的更新标识”
- 同一次进程生命周期内，只弹一次
- 杀掉应用后，`sessionStorage` 清空，下次冷启动允许再弹一次

这层解决的是：

- 回首页重复弹
- 路由切换重复弹
- 同一次使用内重复调用 `checkUpdate()` 导致的重复弹

### 3.2 第二层：Web 保持版本级去重

Web 不需要 session 级去重，继续使用现有 `localStorage` 思路即可，但要补齐内存同步：

- `getLastSeenWebVersion()`
- `setLastSeenWebVersion(...)`
- `webOldBuildVersionCode.value`

只要修复 `setLastSeenWebVersion` 后 ref 不同步的问题，Web 就可以满足：

- 刷新检测到新版本时弹一次
- 后续同版本刷新不再弹
- 部署新版本后，用户再次刷新还能再弹一次

### 3.3 第三层：`capacitor` 用“当前运行 bundle 是否已是最新”决定彻底停弹

这是本方案和初版方案的最大区别。

对于 `capacitor`，彻底不弹的判定不看“曾经弹过”，而看：

- 当前运行 bundle 的版本
- 是否已经等于服务端返回的最新 `capacitor` 版本

现成能力可直接复用 `@capgo/capacitor-updater`：

- `CapacitorUpdater.current()`：获取当前运行 bundle
- 返回结构中 `bundle.version`

因此判定规则可以定义为：

> 如果当前运行 bundle 的 `version` 已等于服务端最新 `capacitor` 记录的 `versionName`，则本次 `checkUpdate()` 直接视为“已更新完成”，不再弹窗，也不再触发下载。

这正好满足：

- 第一次发现热更新：可以弹
- 本次使用内：只弹一次
- 用户杀掉应用重开，切到新 bundle 后：彻底不再弹

---

## 4. 统一行为定义

### 4.1 iOS / Android 原生整包更新

- 命中更新时，第一次冷启动弹一次
- 本次进程内回首页不再弹
- 杀进程重开，如果仍未升级原生版本，可再弹一次
- 升级到最新原生版本后，服务端不再返回更新，彻底不弹

### 4.2 Windows / mac 基座

- 与 APP 原生整包更新逻辑一致
- 只是在桌面弹窗组件上展示

### 4.3 Web

- 以 `__BUILD_DATE__` / 当前 Web build 作为“版本已看过”标识
- 新版本首次刷新时弹一次
- 同版本后续刷新不再弹
- 新版本再次部署后，刷新可再次弹

### 4.4 `capacitor` 热更新

- 当前运行 bundle 不是最新时：允许提示
- 同一次会话内只弹一次
- 下载并 `next(...)` 成功后，本次会话内不再弹
- 下次重启若已切到最新 bundle，则彻底不弹
- 若下载失败或未切换成功，下次冷启动仍可再次弹

### 4.5 强更

强更继续单独处理：

- 不受“本次已弹过”短路限制
- 始终允许弹出

说明：如果未来希望“强更也限制一次会话一次”，可以单独再收口；当前不建议改变已有强更语义。

---

## 5. 具体实现方案

## 5.1 在 `version.ts` 增加统一的会话去重工具

文件：

- `src/renderer/utils/version.ts`

新增能力：

1. `getUpdateSessionKey(platform, newestAppVersion)`
2. `hasShownUpdateThisSession(sessionKey)`
3. `markUpdateShownThisSession(sessionKey)`

推荐 session key：

```ts
${platform}:${versionCode}:${publishTime}
```

原因：

- 比单纯 `versionCode` 更稳
- 不引入新服务端字段
- 对原生整包 / 桌面整包 / `capacitor` 都可复用

说明：

- 对 `capacitor` 而言，虽然 `versionName` 更贴近 bundle version，但仍建议 session key 继续沿用 `versionCode + publishTime`，因为这里只是“本次会话是否已展示过”的去重，不承担“是否已生效”的最终判定职责

## 5.2 在 `version.ts` 增加 `capacitor` 当前 bundle 查询工具

文件：

- `src/renderer/utils/version.ts`

新增能力：

1. `getCurrentCapacitorBundleVersion(): Promise<string | null>`

实现：

- 仅在 `isApp()` 时调用
- 使用 `CapacitorUpdater.current()`
- 读取 `result.bundle.version`
- 异常时返回 `null`，不阻塞原有逻辑

## 5.3 修 Web stale ref

文件：

- `src/renderer/stores/versionManager.ts`

在 Web 分支里：

```ts
setLastSeenWebVersion(webBuildVersion.value)
webOldBuildVersionCode.value = getLastSeenWebVersion()
```

目的：

- 让当前 store 内的 ref 与 `localStorage` 同步
- 避免同一会话内反复认为“旧值没更新”

## 5.4 在 `versionManager.checkUpdate()` 内统一做会话去重

文件：

- `src/renderer/stores/versionManager.ts`

处理顺序建议如下：

1. `const newestAppVersion = await getNewestVersion()`
2. 没有更新则返回
3. 若 `platform === 'capacitor'`，先做“当前 bundle 是否已是最新”判定
4. 若是强更，不走普通去重短路
5. 若是普通更新，按 session key 判断本次会话是否已弹过
6. 没弹过则记录，再继续原有弹窗逻辑

关键点：

- 去重逻辑放在 store 内，而不是放回 `HomePage`
- 这样即便未来别的入口也调用 `checkUpdate()`，规则仍然成立

## 5.5 `capacitor` 的“彻底停弹”判定

文件：

- `src/renderer/stores/versionManager.ts`

新增逻辑：

```ts
if (newestVersionPlatform === 'capacitor') {
  const currentBundleVersion = await getCurrentCapacitorBundleVersion()
  if (currentBundleVersion && currentBundleVersion === newestAppVersion.versionName) {
    return
  }
}
```

这段逻辑应放在普通会话去重前面。

原因：

- 一旦当前运行 bundle 已是服务端最新 `capacitor` 版本，就说明更新已经真正生效
- 这时应该直接停弹，而不是还依赖“弹过没弹过”

## 5.6 保持 `startCapUpdate()` 现有行为不变

文件：

- `src/renderer/utils/capupdate.ts`

当前逻辑：

- `download(...)`
- `next(...)`

建议暂不改为 `set(...)` 或即时 reload，原因：

- 这会改变现有用户体验
- 也会引入更大测试面
- 当前需求只是“避免重复弹”和“更新生效后彻底消失”，不需要重构热更新生效时机

---

## 6. 为什么这是更好的方案

相比初步方案，这版更好的地方在于：

### 6.1 兼容现有架构

- 不改 `HomePage` 的调用方式
- 不改接口协议
- 不改服务端
- 不改弹窗组件
- 只是在 `version.ts` 和 `versionManager.ts` 补一层更完整的判定

### 6.2 准确覆盖 `capacitor` 语义

`capacitor` 的核心不是“弹过一次就别弹了”，而是：

- 本次使用里别重复打扰
- 更新真正生效后彻底消失

这正是“session 去重 + current bundle 生效判断”组合的价值。

### 6.3 改动量小

主要只改两个文件：

- `src/renderer/utils/version.ts`
- `src/renderer/stores/versionManager.ts`

可选地在 `capupdate.ts` 增加日志，但不是必须。

---

## 7. 建议的代码改动清单

### 必改

1. `src/renderer/utils/version.ts`
   - 增加 session 去重工具
   - 增加 `getCurrentCapacitorBundleVersion()`

2. `src/renderer/stores/versionManager.ts`
   - 修 Web stale ref
   - 在 `checkUpdate()` 中统一加 session 去重
   - 在 `capacitor` 分支增加“当前 bundle 已是最新”的停弹判断

### 非必改

3. `src/renderer/utils/capupdate.ts`
   - 只补日志或注释，帮助排查

---

## 8. 伪代码示意

```ts
const checkUpdate = async () => {
  const newestAppVersion = await getNewestVersion()
  if (!newestAppVersion) return

  if (newestAppVersion.platform === 'capacitor') {
    const currentBundleVersion = await getCurrentCapacitorBundleVersion()
    if (currentBundleVersion === newestAppVersion.versionName) {
      return
    }
  }

  if (!newestAppVersion.isForceUpdate) {
    if (shouldUseSessionDedupe(newestAppVersion.platform)) {
      const sessionKey = getUpdateSessionKey(newestAppVersion.platform, newestAppVersion)
      if (hasShownUpdateThisSession(sessionKey)) {
        return
      }
      markUpdateShownThisSession(sessionKey)
    }
  }

  if (newestAppVersion.platform === 'capacitor') {
    const updateResult = await startCapUpdate(newestAppVersion)
    if (updateResult == null) return
    if (!newestAppVersion.isForceUpdate) return
    newestAppVersion.capUpdateBundle = updateResult
  }

  // 保持现有弹窗分发逻辑
}
```

---

## 9. 风险与注意事项

### 9.1 `CapacitorUpdater.current().bundle.version` 必须和服务端 `versionName` 对齐

当前 `startCapUpdate()` 下载时传的是：

```ts
version: newestAppVersion.versionName
```

因此理论上：

- 下载后的 bundle version
- 服务端 `versionName`

应该是一致的。  
只要这条约定不变，方案成立。

### 9.2 若 `current()` 查询失败，不应阻塞现有更新提示

建议：

- 查询失败时返回 `null`
- 继续走现有流程

这样不会因为插件偶发异常导致“完全不提示更新”。

### 9.3 强更是否完全绕过去重

本方案默认沿用现有语义：强更不做普通去重短路。  
如果后续发现强更也会因为页面重进造成体验问题，可以再单独定义“强更每次冷启动最多弹一次”的规则，但这属于后续优化，不建议这次一起改。

---

## 10. 最终结论

最小改动且语义最准确的方案是：

1. Web：修复 `lastSeen` 的 ref 同步，继续用 `localStorage` 做版本级去重
2. APP / Windows / mac：用 `sessionStorage` 做“每次冷启动最多弹一次”
3. `capacitor`：在第 2 条基础上，再增加“当前运行 bundle 已等于服务端最新 `versionName` 时，彻底停弹”的判断
4. 强更保持现状，不纳入普通去重短路

这样既能解决“回首页重复弹”，又能满足：

> `capacitor` 当前运行 bundle 已升级到服务端最新版本后，彻底不弹

同时改动面仍然控制在前端两个核心文件内，适合在 `2.1.1` 上快速落地。
