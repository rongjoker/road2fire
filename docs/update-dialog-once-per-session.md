# 更新弹窗去重优化方案（简化版）

## 问题

`checkUpdate()` 每次 HomePage 挂载都调 API、都有返回就弹窗，无任何客户端去重。

## 目标

| 端 | 行为 |
|------|------|
| **APP / Electron 基座** | 打开应用弹一次，页面跳转不重复；杀进程重开会再弹 |
| **Web / Electron 非基座** | 刷新检测到更新后弹一次，之后同版本不再弹 |
| **强更** | 不受去重限制，始终弹 |

## 方案

### 改动一：修复 Web 端 stale ref → 自然去重

**文件：** `src/renderer/stores/versionManager.ts`

**原因：** `webOldBuildVersionCode` ref 只在 `initVersionInfo` 中设一次，之后 `setLastSeenWebVersion` 只写 localStorage 不更新 ref，导致每次回首页都认为版本变化、重复调 API。

**修法：** `getNewestVersion()` 中写 localStorage 后，立刻同步 ref。

```diff
  const oldVersionCode = webOldBuildVersionCode.value
  setLastSeenWebVersion(webBuildVersion.value)
+ webOldBuildVersionCode.value = getLastSeenWebVersion()
```

效果：
- 首次：old ≠ new → 调 API → 弹窗。localStorage + ref 同步为 new。
- 再次回到首页：ref = localStorage = new，old == new → 不调 API → 不弹窗。
- 新版本部署、用户刷新：`__BUILD_DATE__` 变了 → old ≠ new → 再次弹窗。
- 天然复用了已有 `tran_sync_last_seen_version`，无需新 key。

### 改动二：APP/Electron 基座 → sessionStorage 去重

**新增文件改动：** `src/renderer/utils/version.ts`

```typescript
// sessionStorage：关进程即清，满足"每次打开应用弹一次"
const UPDATE_SHOWN_SESSION_KEY = 'tran_sync_update_shown_session'

export const isShellUpdatePlatform = (platform: string): boolean =>
  ['ios', 'android', 'windows', 'mac', 'capacitor'].includes(platform)

export const hasShownUpdateThisSession = (versionCode: number): boolean =>
  typeof sessionStorage !== 'undefined' &&
  sessionStorage.getItem(UPDATE_SHOWN_SESSION_KEY) === String(versionCode)

export const markUpdateShownThisSession = (versionCode: number): void => {
  if (typeof sessionStorage !== 'undefined') {
    sessionStorage.setItem(UPDATE_SHOWN_SESSION_KEY, String(versionCode))
  }
}
```

**修改：** `src/renderer/stores/versionManager.ts` — `checkUpdate()`

```diff
  const checkUpdate = async () => {
    const newestAppVersion = await getNewestVersion()
    if (!newestAppVersion) return

+   // 去重：强更不跳过
+   if (!newestAppVersion.isForceUpdate) {
+     if (isShellUpdatePlatform(newestAppVersion.platform)) {
+       if (hasShownUpdateThisSession(newestAppVersion.versionCode)) return
+       markUpdateShownThisSession(newestAppVersion.versionCode)
+     }
+     // web 端已在 getNewestVersion 中通过 localStorage 比较完成去重，无需额外处理
+   }

    // ... 原有弹窗逻辑不变
  }
```

Web 端不需要在 `checkUpdate()` 里加去重，因为改动一已经让 `getNewestVersion()` 返回 null（不调 API），自然不弹窗。

## 对比

| | 改前 | 改后 |
|------|------|------|
| APP 页面跳转 | 每次弹 | 仅首次弹 |
| APP 杀进程重开 | 弹 | 弹（sessionStorage 清空） |
| Electron 基座页面跳转 | 每次弹 | 仅首次弹 |
| Web 同版本导航 | 每次弹 | 不弹 |
| Web 新版本刷新 | 弹 | 弹（versionCode 变了） |
| 强更 | 弹 | 弹 |

## 涉及文件

| 文件 | 改动 | 行数 |
|------|------|------|
| `src/renderer/utils/version.ts` | 新增 3 个工具函数 | +15 |
| `src/renderer/stores/versionManager.ts` | 1 行修复 stale ref + import + checkUpdate 加 5 行 | +8 |

## 存储总览

| Key | 存储 | 生命周期 | 用途 |
|------|------|------|------|
| `tran_sync_last_seen_version` | localStorage | 永久 | Web：标记已看过版本号，存量逻辑，修复 ref 后直接生效 |
| `tran_sync_update_shown_session` | sessionStorage | 关进程清 | APP/基座：标记本次会话已弹过 |
