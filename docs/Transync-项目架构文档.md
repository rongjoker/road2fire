# Transync AI（同言翻译）项目架构文档

> **版本:** 2.0.x  
> **公司:** 上海同言全译科技有限公司  
> **仓库路径:** `D:\360Downloads\transync\`

---

## 1. 项目概述

Transync AI 是一个**实时语音翻译与 AI 会议纪要**应用，支持多平台、多语言、多区域的全球化部署。整个项目由两套代码组成，覆盖全部前后端功能。

| 仓库 | 职责 | 技术栈 |
|------|------|--------|
| `TranSyncWeb` | 全平台前端 | Vue 3 + Vite + TypeScript + Capacitor + Electron |
| `TranSyncServer` | 后端服务 | Spring Boot 2.5 + Java + MyBatis-Plus + MySQL + Redis |

---

## 2. 整体架构图

```text
┌──────────────────────────────────────────────────────────────┐
│                    TranSyncWeb（前端）                         │
│                  Vue 3 + Vite + TypeScript                   │
│                                                              │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Web SPA  │  │   Android    │  │     iOS      │          │
│  │ (浏览器)  │  │  (APK/商店)   │  │  (IPA/商店)   │          │
│  │          │  │  Capacitor 7 │  │  Capacitor 7 │          │
│  └──────────┘  └──────────────┘  └──────────────┘          │
│  ┌────────────────────────────────────────────┐             │
│  │               Desktop (Electron)           │             │
│  │         macOS DMG + Windows NSIS           │             │
│  └────────────────────────────────────────────┘             │
│                                                              │
│  一套代码 → Capacitor 打包移动端 → Electron 打包桌面端         │
└────────────────────┬─────────────────────────────────────────┘
                     │  REST API (/api) + WebSocket
                     ▼
┌──────────────────────────────────────────────────────────────┐
│                   TranSyncServer（后端）                       │
│                  Spring Boot 2.5.4（单体）                     │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐     │
│  │  REST API (/api)                                     │     │
│  │  ├─ 用户认证 (JWT + Google/Apple/微信 OAuth)          │     │
│  │  ├─ 实时翻译管道 (ASR → 翻译 → TTS)                   │     │
│  │  ├─ 支付体系 (支付宝 / Stripe / Apple IAP / Google)   │     │
│  │  ├─ 企业版 (多成员管理 / 计费 / 折扣)                  │     │
│  │  ├─ 语音克隆 (Qwen / Fish Audio)                     │     │
│  │  └─ 内容管理 (OSS 归档 / AI 分析)                     │     │
│  ├─────────────────────────────────────────────────────┤     │
│  │  WebSocket (/ws/speech, /ws/asr, /ws/gpt)            │     │
│  ├─────────────────────────────────────────────────────┤     │
│  │  Admin API (/adminapi) — 后台管理 + 运维监控           │     │
│  ├─────────────────────────────────────────────────────┤     │
│  │  定时任务 (账单 / 清理 / 对账 / 归档 / 过期提醒)       │     │
│  └─────────────────────────────────────────────────────┘     │
│                                                              │
│  单一 ecs.jar → 多区域部署 (CN / US / JP / DE)                │
└────────────────────┬─────────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────────┐
│                    基础设施（阿里云为主）                        │
│                                                              │
│  ┌─────────┐  ┌────────────┐  ┌───────┐  ┌────────────┐    │
│  │  MySQL  │  │   Redis    │  │  OSS  │  │ 短信/监控   │    │
│  │ (RDS)   │  │ (各区域)    │  │ (存储) │  │ (SLS/ARMS) │    │
│  └─────────┘  └────────────┘  └───────┘  └────────────┘    │
│  部署到 ECS 虚拟机（无 Docker / K8s）                          │
└──────────────────────────────────────────────────────────────┘
```

---

## 3. TranSyncWeb — 前端详情

### 3.1 技术栈

| 类别 | 技术 |
|------|------|
| 核心框架 | **Vue 3** (Composition API) |
| 构建工具 | **Vite 6** |
| 语言 | **TypeScript** (vue-tsc 类型检查) |
| 状态管理 | **Pinia** + persistedstate 持久化 |
| 路由 | **Vue Router 4** |
| UI 组件库 | **Element Plus** + **Ionic Vue** |
| CSS 方案 | **Tailwind CSS** + SCSS/SASS |
| 国际化 | **vue-i18n** (中/英/日/韩/繁) |
| 代码规范 | ESLint + Prettier |
| E2E 测试 | Playwright + pixelmatch |
| 分析统计 | PostHog + Google Analytics + ARMS |

### 3.2 多平台分发

| 平台 | 技术方案 | 产出物 |
|------|----------|--------|
| **Web** | Vite SPA 直出 | 静态文件部署到 CDN |
| **Android** | Capacitor 7 (`@capacitor/android`) | APK / Google Play |
| **iOS** | Capacitor 7 (`@capacitor/ios`) | IPA / App Store |
| **macOS** | Electron (`electron-builder`) | DMG 安装包 |
| **Windows** | Electron (`electron-builder`) | NSIS 安装包 |

**Capacitor 配置:** `capacitor.config.ts`
- App ID: `com.transyncai.app`
- Web 产物目录: `dist/`（Vite 构建输出）

### 3.3 原生能力（移动端）

| 功能 | Android 实现 | iOS 实现 |
|------|-------------|----------|
| 支付宝支付 | `AlipayPlugin.java` | — |
| Google Play 内购 | `GooglePlayIapPlugin.java` | — |
| Apple IAP | — | StoreKit |
| 音频设备路由 | `AudioDevicePlugin.java` | `AudioDevicePlugin.swift` |
| 画中画 (PiP) | `MainActivity.java` | `TranSyncPipManager.swift` |
| 权限管理 | `PermissionPlugin.java` | Info.plist |
| 社交登录 | Google / Apple Sign-In (Capacitor 插件) | 同左 |
| OTA 热更新 | Capgo (`@capgo/capacitor-updater`) | 同左 |

### 3.4 原生能力（桌面端）

| 功能 | 描述 |
|------|------|
| 虚拟麦克风服务 | macOS 虚拟音频设备 |
| PiP 窗口 | 独立画中画窗口 |
| 自动更新 | `electron-updater` |
| 本地存储 | `electron-store` |
| 系统信息 | 自定义 Shell 版本检测 |

### 3.5 目录结构

```text
TranSyncWeb/
├── src/
│   ├── renderer/      — Vue 应用主体 (views, components, stores, router, i18n...)
│   ├── main/          — Electron 主进程
│   ├── preload/       — Electron 预加载脚本
│   ├── shared/        — 主进程/渲染进程共享类型
│   └── mp-pay/        — 微信小程序支付页
├── android/           — Android 原生工程 (Gradle, Java)
├── ios/               — iOS 原生工程 (Xcode, Swift, CocoaPods)
├── electron-build/    — Electron 打包资源 (图标, 授权文件, DMG 背景)
├── public/            — Web 静态资源
├── scripts/           — 构建/签名/公证脚本
├── docs/codex/        — 项目文档
└── capacitor.config.ts
```

---

## 4. TranSyncServer — 后端详情

### 4.1 技术栈

| 类别 | 技术 |
|------|------|
| 语言 | **Java 8+**（CI 使用 JDK 17 构建） |
| 框架 | **Spring Boot 2.5.4** |
| 构建 | **Maven** (Wrapper) |
| 数据库 | **MySQL 8.x**（阿里云 RDS，多区域） |
| 缓存 | **Redis**（阿里云 Redis，Lettuce + Redisson） |
| ORM | **MyBatis-Plus 3.5.3.1** |
| 连接池 | **Druid 1.2.8** |
| 认证 | **JWT**（用户端 + 管理端双体系） |
| API 文档 | Swagger (Knife4j) |
| 部署 | 阿里云 ECS 虚拟机，GitHub Actions CI/CD |

### 4.2 核心功能模块

#### 实时翻译管道（核心业务）

```
音频输入 → ASR 语音识别 → 翻译 → TTS 语音合成 → 输出
```

| 环节 | 供应商 |
|------|--------|
| **ASR** (语音识别) | Soniox、FunASR (DashScope)、Qwen ASR Flash、Gladia、ElevenLabs |
| **翻译** | DashScope Qwen 模型 (qwen3.6-flash / qwen3.5-flash) |
| **TTS** (语音合成) | MiniMax、Google WaveNet、Lemonfox、Qwen3 TTS、Fish Audio |
| **语音克隆** | Qwen Voice Clone、Fish Audio |

#### 用户系统
- 注册/登录：邮箱/手机 + 密码、验证码、Google OAuth、Apple OAuth、微信登录
- JWT 双 token（access + refresh）
- 企业上下文切换（`X-Account-Context` header）
- 账号注销（反欺诈 hash 追踪）

#### 支付体系

| 渠道 | 场景 |
|------|------|
| **支付宝** | 国内支付 + 周期扣款（订阅） |
| **Stripe** | 国际信用卡 |
| **Apple IAP** | iOS 内购 |
| **Google Play Billing** | Android 内购 |
| 自动对账 | 各渠道定期账单核对 |

#### 企业版
- 多成员管理（Owner / Admin / Member）
- 按计费周期的使用量限制
- 预付费余额 + 自动充值
- 阶梯折扣体系
- 企业级 AI 配置（自定义模型、热词等）

#### 管理后台
- 用户/订单/企业管理
- 退款操作（各渠道）
- 动态配置管理
- 操作日志
- 发票管理
- 过期提醒

#### 健康监控
- 实时看板：ASR/TTS 成功率、异常断连率、节点数
- Webhook 告警（企业微信）
- SMS 严重告警
- 阿里云基础设施监控（ECS / RDS 指标）
- 发布验收流程

### 4.3 WebSocket 端点

| 端点 | 用途 | 处理器 |
|------|------|--------|
| `/ws/speech` | 旧版 DashScope/Gummy 实时语音 | `LegacySpeechRoutingWebSocket` |
| `/ws/asr` | 当前 Soniox/CoreTrans 实时翻译 | `CoreTransWebSocket` |
| `/ws/gpt` | AI 结果流式推送 | `AiResultWebSocket` |

### 4.4 多区域部署

| 区域 | Spring Profile | 数据库 | Redis |
|------|---------------|--------|-------|
| **中国 (CN)** | `prod` | 上海 RDS | 上海 Redis |
| **美国 (US)** | `prod-us` | 美东 RDS | 美东 Redis |
| **日本 (JP)** | `prod-ja` | 共享美国 RDS | 日本 Redis |
| **德国 (DE)** | `prod-de` | 共享美国 RDS | 德国 Redis |

所有区域运行**同一个 `ecs.jar`**，仅通过环境变量和 Spring Profile 区分。

### 4.5 目录结构

```text
TranSyncServer/
├── src/main/java/com/boredream/springbootdemo/
│   ├── SpringBootDemoApplication.java   — 应用入口
│   ├── controller/                       — REST API 控制器
│   ├── websocket/                        — WebSocket 处理
│   ├── service/                          — 业务逻辑层
│   ├── task/                             — 定时任务
│   ├── admin/                            — 管理后台（与业务层隔离）
│   ├── config/                           — Spring 配置
│   ├── interceptor/                      — 拦截器 (JWT 验证等)
│   ├── entity/ / mapper/                 — MyBatis-Plus 数据层
│   └── utils/                            — 工具类
├── src/main/resources/
│   ├── application.yml                   — 基础配置
│   ├── application-prod*.yml             — 各区域环境配置
│   └── sql/migrations/                   — 数据库迁移脚本
├── .github/workflows/                    — CI/CD (GitHub Actions)
└── pom.xml
```

---

## 5. 数据流概览

```text
用户客户端 (Web/Android/iOS/Desktop)
       │
       ├── HTTP REST (/api/*)
       │   ├── 认证登录
       │   ├── CRUD 操作 (任务/订单/设置...)
       │   └── 支付回调
       │
       └── WebSocket
           ├── /ws/asr    → 实时语音流 → ASR → 翻译 → TTS → 回传
           └── /ws/gpt    → AI 结果流式推送
                     │
                     ▼
            Spring Boot 单体服务
                     │
            ┌────────┼────────┐
            ▼        ▼        ▼
          MySQL    Redis    OSS
          (RDS)   (缓存)   (存储)
```

---

## 6. CI/CD 流程

```text
Git Push (develop 分支 / 对应 tag)
       │
       ▼
GitHub Actions
       │
       ├── TranSyncServer: mvn package → ecs.jar → SCP 上传 → SSH 部署到 ECS
       │
       └── TranSyncWeb:
           ├── Android: assembleRelease → 签名 APK → 上传蒲公英
           └── Web: vite build → dist/ → CDN 部署
```

---

## 7. 关键设计决策

| 决策 | 说明 |
|------|------|
| **后端单体架构** | 不拆分微服务，降低运维复杂度；通过多区域部署实现就近服务 |
| **前端一套代码多端** | Capacitor + Electron 实现 Web/Android/iOS/Desktop 复用，避免多套原生开发 |
| **无容器化** | 直接部署到 ECS 虚拟机，无 Docker/K8s，适合小团队快速迭代 |
| **手动 SQL 迁移** | 不使用 Flyway/Liquibase 自动迁移，SQL 文件手动执行 |
| **多 ASR/TTS 供应商** | 不绑定单一供应商，根据区域和场景切换最优方案 |
| **JWT 双体系** | 用户端和管理端独立 JWT secret，安全隔离 |

---

## 8. 总结

**TranSyncWeb + TranSyncServer 构成一个完整的商业级全栈应用**，覆盖：

- ✅ 5 个客户端平台（Web、Android、iOS、macOS、Windows）
- ✅ 完整的用户认证体系（邮箱/手机/OAuth/微信）
- ✅ 实时 AI 翻译管道（ASR → 翻译 → TTS）
- ✅ 多渠道支付（支付宝/Stripe/Apple/Google Play）
- ✅ 企业版 B2B 功能
- ✅ 管理后台 + 运维监控
- ✅ 全球化多区域部署（CN/US/JP/DE）
- ✅ 无第三方依赖缺口
