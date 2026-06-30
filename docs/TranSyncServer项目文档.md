# TranSyncServer 项目技术文档

> **项目名称**: TransSyncAI  
> **版本**: 2.0.17  
> **代码仓库**: `D:/360Downloads/transync/TranSyncServer`  
> **生成日期**: 2026-06-12

---

## 一、项目概述

TranSyncServer（TransSyncAI）是一个**实时语音同声传译**服务端系统，提供实时语音识别（ASR）、机器翻译（MT）、语音合成（TTS）全链路服务。系统支持多区域部署（全球、中国、日本、美国、德国），面向个人用户和企业用户提供 SaaS 服务。

### 核心能力

| 能力 | 说明 |
|------|------|
| 实时语音识别（ASR） | 支持 Soniox、DashScope（Gummy）、FunASR、Qwen-ASR-Flash、ElevenLabs、Gladia 多通道 |
| 实时翻译（MT） | 基于 LLM（DashScope Qwen 系列）的实时翻译，支持热词翻译 |
| 语音合成（TTS） | 支持 MiniMax、Fish Audio、Lemonfox、Google TTS、Qwen3-TTS |
| 声音克隆 | 支持 Fish Audio 和 Qwen3 声音克隆 |
| 企业服务 | 多租户企业账号、成员管理、额度管控、发票、计费 |
| 多区域部署 | GLOBAL / CN / US / JA / DE，通过 Spring Profile 切换 |
| 后台管理 | 独立 Admin 系统，用户/企业/订单/日志管理、健康监控、发布验收 |

---

## 二、技术栈

| 层次 | 技术 | 版本/说明 |
|------|------|-----------|
| 语言 | Java | 1.8 |
| 框架 | Spring Boot | 2.5.4 |
| 构建 | Maven | 含 mvnw 封装 |
| 安全 | Spring Security + JWT | jjwt 0.11.5（用户+Admin双JWT体系） |
| ORM | MyBatis-Plus | 3.5.3.1 |
| 数据库 | MySQL | 通过 Druid 连接池（1.2.8） |
| 缓存 | Redis | Lettuce 连接池 + Redisson 3.17.0（分布式锁） |
| WebSocket | Spring WebSocket | Tomcat 内嵌，3个WebSocket端点 |
| 支付 | Alipay SDK/Stripe/Apple IAP/Google Play | 多渠道支付 |
| 云服务 | 阿里云（短信/OSS/日志SLS/百炼DashScope）、七牛云 |
| AI/ML | DashScope SDK、Azure OpenAI、MiniMax、Fish Audio | 多AI服务商 |
| 工具库 | Hutool 5.7.14、Lombok、Fastjson/Gson、OkHttp 3.14.9 |
| 日志 | Logback + 阿里云SLS Appender | |
| API文档 | Swagger/Springfox 3.0.0 | |

---

## 三、项目结构

```
TranSyncServer
├── src/main/java/com/boredream/springbootdemo/
│   ├── SpringBootDemoApplication.java  # 启动入口
│   ├── CodeGenerator.java              # MyBatis-Plus 代码生成器
│   │
│   ├── admin/                          # 【管理后台模块】独立认证体系
│   │   ├── annotation/                 # 权限注解（RequireAdminRoles、RequireSuperAdmin）
│   │   ├── auth/                       # AdminJwtUtil - Admin JWT工具
│   │   ├── config/                     # AdminSecurityConfig - Admin安全配置
│   │   ├── context/                    # AdminContext - 管理员上下文
│   │   ├── controller/                 # 15个后台管理Controller
│   │   ├── dto/                        # Admin DTOs（约50+个）
│   │   ├── entity/                     # Admin实体（AdminUser、OperationLog等）
│   │   ├── filter/                     # AdminJwtFilter - Admin JWT过滤器
│   │   ├── interceptor/                # AdminPermissionInterceptor
│   │   ├── mapper/                     # Admin Mapper层（约9个）
│   │   ├── service/                    # Admin Service层
│   │   └── task/                       # Admin定时任务（资源告警、支付交付告警、过期提醒）
│   │
│   ├── aspect/                         # AOP日志切面（LogAspect）
│   ├── auth/                           # 用户认证（JWT、AuthUser）
│   ├── config/                         # 【配置层】约25个配置类
│   ├── constants/consts/               # 常量定义
│   ├── controller/                     # 【业务Controller】约18个
│   ├── dto/                            # 业务DTO
│   │   ├── enterprise/                 # 企业相关DTO
│   │   ├── invoice/                    # 发票相关DTO
│   │   └── sms/                        # 短信相关DTO
│   ├── entity/                         # 【实体层】约40+个实体
│   │   └── dto/                        # 公共DTO（ResponseDTO、PageResultDTO等）
│   ├── exception/                      # 异常定义（BusinessException、RateLimitException等）
│   ├── filter/                         # AccountContextFilter - 企业上下文过滤器
│   ├── handler/                        # SmartGlobalExceptionHandler - 全局异常处理
│   ├── mapper/                         # 【数据访问层】约30+个Mapper
│   ├── realtime/                       # 【实时翻译路由】约15个类
│   ├── service/                        # 【服务层接口】约40+个接口
│   │   ├── impl/                       # 服务层实现（约60+个实现类）
│   │   └── voiceclone/                 # 声音克隆服务（Fish、Qwen3）
│   ├── task/                           # 【定时任务】约12个
│   ├── utils/                          # 工具类（约10个）
│   └── websocket/                      # 【WebSocket层】
│       ├── airesult/                   # AI结果推送WebSocket
│       ├── constant/                   # WsAction 动作常量
│       ├── coretrans/                  # 核心实时翻译WebSocket（约20个类）
│       └── dto/                        # WebSocket DTO
│
├── src/main/resources/
│   ├── application*.yml                # 多环境/多区域配置文件（约12个）
│   ├── conf/                           # 额外配置
│   ├── certs/                          # SSL证书（server.jks）
│   ├── mapper/                         # MyBatis XML映射文件
│   ├── sql/                            # 数据库初始化脚本 + 迁移脚本
│   │   └── migrations/                 # 版本化迁移脚本（V前缀）
│   ├── templates/                      # 邮件等模板
│   ├── messages*.properties            # i18n国际化资源（5种语言）
│   └── logback-spring.xml              # 日志配置
│
├── docs/codex/                         # 模块文档（14个.md）
├── docs/playbooks/                     # 运维playbook
├── docs/sops/                          # SOP文档
├── document/                           # 人工维护文档
├── scripts/                            # 运维脚本
└── pom.xml                             # Maven配置
```

---

## 四、核心模块详解

### 4.1 实时翻译链路（WebSocket + ASR + MT + TTS）

这是系统的**核心业务链路**，实时处理用户的语音并输出翻译结果。

```
  客户端
    ↓ (WebSocket /ws/asr)
  CoreTransWebSocket  ← 主协调器（start/stop/audio/resume）
    ├── CoreTransAsrService  ← ASR管理（启动/重连/音频分发）
    │     ├── SonioxRealtimeAsrService   (Soniox STT)
    │     ├── FunAsrRealtimeService      (FunASR)
    │     ├── QwenAsrFlashRealtimeService (阿里Qwen)
    │     ├── GladiaRealtimeAsrService   (Gladia)
    │     └── ElevenLabsRealtimeAsrService (ElevenLabs)
    ├── RealtimeTranslationService  ← 翻译服务
    │     └── DashScopeRealtimeTranslationService (Qwen LLM)
    ├── DirectionalTranslationQueueManager  ← 翻译队列管理
    ├── SessionTtsProcessor  ← TTS合成
    │     ├── MiniMaxTtsService
    │     ├── FishTtsService
    │     ├── LemonfoxTtsService
    │     ├── GoogleTtsService
    │     └── Qwen3TtsService
    └── CoreTransHealthMetricsCollector  ← 健康指标采集
```

**WebSocket 端点**:
| 路径 | 处理器 | 说明 |
|------|--------|------|
| `/ws/asr` | CoreTransWebSocket | 当前主用实时翻译路径 |
| `/ws/speech` | LegacySpeechRoutingWebSocket | 旧版 DashScope/Gummy 路径 |
| `/ws/gpt` | AiResultWebSocket | AI 结果流（摘要/会议纪要） |

**关键流程**:
1. 客户端通过 `/ws/asr` 建立 WebSocket 连接，携带 JWT token 和 `enterpriseAccountId`
2. 发送 `start` 消息（含语言对、模型偏好等），后端解析路由计划
3. 客户端持续发送音频二进制帧
4. ASR 服务实时识别文本 → 翻译服务实时翻译 → TTS 可选合成语音
5. 翻译结果逐句推送回客户端
6. 发送 `stop` 消息结束会话

### 4.2 实时翻译路由系统（Realtime）

`realtime/` 包实现了一套灵活的**模型路由和灰度发布**系统：

| 类 | 作用 |
|----|------|
| `RealtimeCatalogManager` | 实时目录管理器，支持 baseline/remote/cache 三级来源 |
| `RealtimeRoutingService` | 路由服务，根据启动消息解析最优模型 |
| `RealtimeModelResolver` | 模型解析器 |
| `RealtimeLaunchTokenService` | 启动令牌服务，控制客户端可用功能 |
| `RealtimeDefaultModelRolloutService` | 默认模型灰度发布服务 |
| `RealtimeCatalogController` | REST API，暴露目录和解析端点 |

### 4.3 用户与认证

```
SecurityConfig (Spring Security)
  └── JwtAuthFilter（用户JWT，注入 curUserId）
        └── AccountContextFilter（企业上下文，注入 enterpriseId / enterpriseAccountId）

AdminSecurityConfig（Admin独立安全配置）
  └── AdminJwtFilter（Admin JWT，注入管理员信息）
```

**认证流程**:
1. 用户注册/登录（支持手机验证码、微信、Google、Apple OAuth）
2. 签发 JWT token（有效期60天）
3. 后续请求在 `Authorization` header 携带 token
4. `JwtAuthFilter` 解析 token 并注入 `curUserId`
5. 企业用户通过 `X-Account-Context` header 指定当前企业身份

**核心实体**: `User`, `AuthUser`, `VerifyCode`, `UserAiConfig`

### 4.4 企业系统

企业版是系统的核心商业化模块：

| 模块 | 关键类 | 说明 |
|------|--------|------|
| 企业CRUD | `EnterpriseController`, `EnterpriseService` | 创建/更新/查询企业 |
| 成员管理 | `EnterpriseMemberController` | 邀请/移除/角色管理 |
| 额度管理 | `EnterpriseCreditController` | 消耗/统计/额度包 |
| 预充值 | `EnterprisePrepaidController` | 支付宝预充值 |
| 订单管理 | `EnterpriseOrderController` | 套餐订阅/续费 |
| AI配置 | `EnterpriseAiConfigController` | 企业级AI参数配置 |
| 发票 | `InvoiceController` | 发票申请/查询 |
| 计费 | `TierDiscountService` | 阶梯折扣 |

**企业实体**: `Enterprise`, `EnterpriseAccount`, `EnterpriseOrder`, `EnterpriseCreditUsage`, `EnterpriseInvitation`, `EnterpriseTimeCredit`, `EnterprisePrepaidTransaction`

### 4.5 支付系统

多支付渠道支持：

| 渠道 | 服务 | 说明 |
|------|------|------|
| 支付宝 | `AlipayServiceImpl` | 支付宝支付/订阅/对账 |
| Stripe | `StripeServiceImpl` | Stripe 信用卡支付/订阅 |
| Apple IAP | `AppleServiceImpl` | 苹果内购验证 |
| Google Play | `GooglePlayServiceImpl` | Google Play 订阅/支付 |

**定时对账任务**: `AlipayReconciliationTask`, `StripeReconciliationTask`, `AppleReconciliationTask`, `GoogleReconciliationTask`

### 4.6 定时任务

| 任务 | 说明 | 执行条件 |
|------|------|----------|
| `AutopayTask` | 自动续费扣款 | 定时任务节点 |
| `BillingCycleTask` | 账单周期结算 | 定时任务节点 |
| `TimeCreditTask` | 时长包到期处理 | 定时任务节点 |
| `AlipayReconciliationTask` | 支付宝对账 | 定时任务节点 |
| `StripeReconciliationTask` | Stripe对账 | 定时任务节点 |
| `AppleReconciliationTask` | Apple对账 | 定时任务节点 |
| `GoogleReconciliationTask` | Google Play对账 | 定时任务节点 |
| `OrderCleanupTask` | 逾期订单清理 | 定时任务节点 |
| `InvitationCleanupTask` | 过期邀请清理 | 定时任务节点 |
| `CoreTransHealthAlertTask` | 核心翻译健康告警 | 告警节点 |
| `TransTaskLifecycleCleanupTask` | 翻译任务生命周期清理 | 定时任务节点 |
| `TransTaskContentOssArchiveTask` | 翻译内容OSS归档 | 定时任务节点 |
| `AdminPaymentDeliveryAlertTask` | 支付交付健康告警 | 告警节点 |

**注意**: 定时任务通过 `app.enable-scheduled-task=yes` 控制，仅主节点执行。

### 4.7 管理后台（Admin）

独立的 Admin 系统，有自己的 JWT 认证体系（`AdminJwtFilter` + `AdminJwtUtil`）：

| Controller | 说明 |
|------------|------|
| `AdminAuthController` | Admin 登录 |
| `AdminDashboardController` | 仪表盘数据 |
| `AdminUserController` | 用户管理 |
| `AdminEnterpriseController` | 企业管理 |
| `AdminEnterpriseBusinessController` | 企业业务管理 |
| `AdminOrder/InvoiceController` | 订单/发票管理 |
| `AdminHealthController` | 健康监控面板 |
| `AdminInfraController` | 基础设施监控（云资源/RDS） |
| `AdminLogController` | 操作日志查询 |
| `AdminDynamicConfigController` | 动态配置管理 |
| `AdminExpiryReminderController` | 到期提醒管理 |
| `AdminReleaseAcceptanceController` | 发布验收管理 |

---

## 五、数据模型（核心表）

| 表名 | 说明 |
|------|------|
| `user` | 用户信息 |
| `user_ai_config` | 用户AI偏好配置 |
| `user_time_credit` | 用户时长额度 |
| `user_subscription` | 用户订阅 |
| `user_voice_clone` | 用户声音克隆 |
| `trans_task` | 翻译任务 |
| `trans_task_content` | 翻译内容（段落级） |
| `trans_task_folder` | 翻译任务文件夹 |
| `trans_task_analysis` | 翻译分析/摘要 |
| `trans_task_content_archive` | 翻译内容归档 |
| `trans_task_content_archive_file` | 翻译归档文件 |
| `enterprise` | 企业信息 |
| `enterprise_account` | 企业成员 |
| `enterprise_order` | 企业订单 |
| `enterprise_credit_usage` | 企业额度使用记录 |
| `enterprise_prepaid_transaction` | 企业预充值交易 |
| `enterprise_time_credit` | 企业时长套餐 |
| `enterprise_invitation` | 企业邀请 |
| `enterprise_ai_config` | 企业AI配置 |
| `enterprise_alert_config` | 企业告警配置 |
| `enterprise_base_rate_config` | 企业费率配置 |
| `enterprise_tier_discount_config` | 企业阶梯折扣配置 |
| `time_credit_order` | 时长套餐订单 |
| `time_credit_set` | 时长套餐定义 |
| `invoice_request` | 发票申请 |
| `invoice_title` | 发票抬头 |
| `app_notification` | 应用通知 |
| `app_version` | 应用版本 |
| `user_feedback` | 用户反馈 |
| `verify_code` | 验证码 |
| `sys_dynamic_config` | 系统动态配置 |
| `asr_hotword_vocabulary_cache` | ASR热词缓存 |
| `alipay_subscription_schedule` | 支付宝订阅调度 |
| `admin_user` | 管理员用户 |
| `admin_operation_log` | 管理员操作日志 |
| `expiry_reminder_item/contact/send_log` | 到期提醒 |
| `release_acceptance_case/run/result` | 发布验收 |

---

## 六、配置体系

### 6.1 Spring Profile 体系

```
application.yml                # 基础配置
├── application-dev-cn.yml          # 开发环境-中国
├── application-dev-cn-local.yml     # 本地开发
├── application-dev-global.yml      # 开发环境-全球
├── application-dev-admin-cn.yml     # 开发环境-中国Admin
├── application-test-cn.yml         # 测试环境-中国
├── application-admin-cn.yml        # 生产环境-中国Admin
├── application-admin-global.yml    # 生产环境-全球Admin
├── application-prod.yml            # 生产基础配置
├── application-prod-us.yml         # 生产-美国
├── application-prod-ja.yml         # 生产-日本
├── application-prod-de.yml         # 生产-德国
└── application-prod-cn.yml         # 生产-中国（推断存在）
```

### 6.2 核心配置项

| 配置键 | 说明 |
|--------|------|
| `app.region` | 当前部署区域（GLOBAL/CN/US/JA/DE） |
| `app.enable-scheduled-task` | 是否启用定时任务 |
| `app.api-base-url` | 对外API基础URL |
| `jwt.secret/expiration` | JWT密钥和有效期 |
| `spring.datasource.druid` | 数据库连接池（max-active=40） |
| `spring.redis.lettuce.pool` | Redis连接池（max-active=32） |
| `server.tomcat` | Tomcat配置（max-threads=300, max-connections=8192） |
| `realtime.catalog.*` | 实时目录配置 |
| `health.alert.*` | 健康告警阈值配置 |
| `asr.fun-asr.*` | FunASR详细参数 |
| `translation.*` | 翻译参数配置 |
| `soniox.*` | Soniox STT配置 |

---

## 七、国际化（i18n）

系统支持5种语言：

| 文件 | 语言 |
|------|------|
| `messages.properties` | 英文（默认） |
| `messages_zh.properties` | 简体中文 |
| `messages_zh_TW.properties` | 繁体中文 |
| `messages_ja.properties` | 日语 |
| `messages_ko.properties` | 韩语 |

通过 `I18nUtils` 和 `I18nConfig` 实现多语言支持，后端错误消息、通知内容等均支持国际化。

---

## 八、安全设计

### 8.1 认证体系

- **用户认证**: Spring Security + JWT（`JwtAuthFilter`）
- **Admin认证**: 独立 JWT 体系（`AdminJwtFilter` + `AdminJwtUtil`）
- **WebSocket认证**: `TokenValidHsInterceptor` 校验 URL query 参数 token

### 8.2 权限控制

- 用户权限：基于 `curUserId` 的属主校验
- 企业权限：基于 `enterpriseId` + `enterpriseAccountId` 的租户隔离
- Admin权限：基于角色的注解控制（`@RequireAdminRoles`、`@RequireSuperAdmin`）

### 8.3 数据保护（P0级别）

- 所有用户数据操作必须校验 `curUserId`
- 企业数据额外校验 `enterpriseId` / `enterpriseAccountId`
- 敏感数据（翻译内容、ASR原文、译文）默认私有
- OSS/Bucket/Redis 等存储层也需验证访问边界
- 默认 fail-closed 策略：访问控制失败时拒绝访问

### 8.4 API访问控制

Spring Security 配置了明确的匿名访问路径：
- 健康检查：`/health`, `/health/version`
- 认证相关：`/user/register`, `/user/login`, `/user/*login*`
- 支付回调：`/time_credit_order/*notify*`, `/enterprise/*notify*`
- WebSocket：`/ws/**`, `/websocket/status`
- Admin 路径：`/admin/**`（由 AdminJwtFilter 单独认证）

---

## 九、运维与部署

### 9.1 构建与运行

```bash
# 开发运行
./mvnw spring-boot:run

# 打包（跳过测试）
./mvnw package -DskipTests

# 打包产物
# target/ecs.jar
```

### 9.2 健康监控

系统内置完善的健康监控体系：

- **健康快照**: `CoreTransHealthMetricsCollector` + `SonioxHealthMonitor`
- **健康API**: Admin Dashboard 提供实时面板
- **告警**: 支持企业微信Webhook + 短信告警
- **指标**: 启动成功率、异常关闭率、ASR/TTS成功率、延迟等

### 9.3 日志

- 框架：Logback
- 输出：控制台 + 阿里云SLS（云日志服务）
- 级别策略：框架组件 WARN、业务代码 DEBUG
- 日志格式：`yyyy-MM-dd HH:mm:ss.SSS [线程名] 级别 类名 - 消息`

### 9.4 发布验收

- `AdminReleaseAcceptanceController` 提供发布验收用例管理
- 通过 `RELEASE_ID` 环境变量标识发布版本

---

## 十、数据库迁移

SQL 迁移脚本位于 `src/main/resources/sql/migrations/`，使用 Flyway 风格的版本命名：

| 迁移脚本 | 说明 |
|----------|------|
| `V20260202__enterprise_upgrade.sql` | 企业升级 |
| `V20260310__trans_task_content_archive.sql` | 翻译内容归档 |
| `V20260310__trans_task_folder.sql` | 翻译文件夹 |
| `V20260310__alipay_subscription_schedule.sql` | 支付宝订阅调度 |
| `V20260318__time_credit_order_pay_time_index.sql` | 订单支付时间索引 |
| `V20260323__admin_roles_split.sql` | Admin角色拆分 |
| `V20260421__release_acceptance.sql` | 发布验收表 |
| `V1.9.1~V2.0.3` | 后续迭代迁移 |

---

## 十一、关键类索引

### WebSocket层（核心链路）
| 类 | 文件路径 | 职责 |
|----|----------|------|
| `CoreTransWebSocket` | `websocket/coretrans/CoreTransWebSocket.java` | 实时翻译主协调器 |
| `CoreTransAsrService` | `service/impl/CoreTransAsrService.java` | ASR服务管理器 |
| `DirectionalTranslationQueueManager` | `websocket/coretrans/DirectionalTranslationQueueManager.java` | 翻译队列管理 |
| `SessionTtsProcessor` | `websocket/coretrans/SessionTtsProcessor.java` | 会话级TTS处理 |

### 路由层
| 类 | 文件路径 | 职责 |
|----|----------|------|
| `RealtimeRoutingService` | `realtime/RealtimeRoutingService.java` | 实时路由服务 |
| `RealtimeCatalogManager` | `realtime/RealtimeCatalogManager.java` | 目录管理器 |

### 认证层
| 类 | 文件路径 | 职责 |
|----|----------|------|
| `JwtAuthFilter` | `auth/JwtAuthFilter.java` | 用户JWT过滤器 |
| `AccountContextFilter` | `filter/AccountContextFilter.java` | 企业上下文过滤器 |
| `AdminJwtFilter` | `admin/filter/AdminJwtFilter.java` | Admin JWT过滤器 |
| `SecurityConfig` | `config/SecurityConfig.java` | Spring Security配置 |

### 企业层
| 类 | 文件路径 | 职责 |
|----|----------|------|
| `EnterpriseCreditServiceImpl` | `service/impl/EnterpriseCreditServiceImpl.java` | 企业额度服务 |
| `EnterpriseOrderServiceImpl` | `service/impl/EnterpriseOrderServiceImpl.java` | 企业订单服务 |
| `EnterprisePrepaidServiceImpl` | `service/impl/EnterprisePrepaidServiceImpl.java` | 企业预充值服务 |
| `EnterpriseInvitationServiceImpl` | `service/impl/EnterpriseInvitationServiceImpl.java` | 企业邀请服务 |

---

## 十二、开发指南

### 关键约定
1. **外部REST API** 统一在 `/api` 上下文路径下
2. **curUserId** 由 `JwtAuthFilter` 自动注入
3. **enterpriseId/enterpriseAccountId** 由 `AccountContextFilter` 从 `X-Account-Context` 注入
4. **Admin包** 禁止被非Admin业务模块依赖
5. **定时任务** 只在 `app.enable-scheduled-task=yes` 的节点执行
6. **支付/鉴权/ASR核心链路** 改动需要风险评估
7. **用户数据** 变更默认按 P0 数据泄露风险审查
8. **代码注释和文档** 使用简体中文

### 核心技术文档
- 实时翻译系统: `docs/codex/realtime-translation.md`
- Admin系统: `docs/codex/admin-system.md`
- 企业系统: `docs/codex/enterprise.md`
- 支付系统: `docs/codex/payment.md`
- 用户认证: `docs/codex/user-auth.md`
- TTS系统: `docs/codex/tts.md`
- 国际化: `docs/codex/i18n-backend.md`

> 当Codex文档与代码不一致时，以代码为准并同步更新文档。

---

*文档由代码分析自动生成，基于分支 `dev_joker` (fork from `main`)*
