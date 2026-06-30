# 正文归档到 OSS 逻辑梳理

## 1. 背景与核心对象

当前会议正文的长期存储链路分成三层：

1. `trans_task_content`：早期主表正文。
2. `trans_task_content_archive`：当前归档态任务的 RDS 热副本正文。
3. `OSS json.gz`：长期正文归档文件，由 `trans_task_content_archive_file` 记录元数据。

任务本身通过 `trans_task.storage_source` 标识正文当前在哪一层：

- `NULL`：正文在 `trans_task_content`
- `ARCHIVED`：正文在 `trans_task_content_archive`
- `OSS`：正文主读取位置切到 OSS

对应代码：

- 任务存储位置字段：[TransTask.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTask.java:83)
- OSS 归档元数据实体：[TransTaskContentArchiveFile.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTaskContentArchiveFile.java:12)
- 表结构迁移：
  - [V20260310__trans_task_content_archive.sql](/D:/360Downloads/transync/TranSyncServer/src/main/resources/sql/migrations/deployed/V20260310__trans_task_content_archive.sql:5)
  - [V2.0.2_20260524_trans_task_content_oss_archive.sql](/D:/360Downloads/transync/TranSyncServer/src/main/resources/sql/migrations/V2.0.2_20260524_trans_task_content_oss_archive.sql:3)

## 2. 总体流程

从代码看，正文归档到 OSS 不是“写完立刻删库”，而是一个两阶段流程：

```text
实时写入正文
  -> trans_task.storage_source=ARCHIVED 的任务持续写 trans_task_content_archive

定时归档阶段
  -> 选出冷任务候选
  -> 锁任务
  -> 读取 archive 表正文
  -> 序列化为 JSON
  -> gzip 压缩
  -> 上传 OSS
  -> 回读 OSS 校验 sha256 / length
  -> 再校验 RDS row count 没漂移
  -> 记录 trans_task_content_archive_file = VERIFIED

RDS purge 阶段
  -> 选出 VERIFIED / RDS_PURGING 的候选
  -> 分批删除 trans_task_content_archive 正文
  -> 全删完后把 trans_task.storage_source 切到 OSS
  -> trans_task_content_archive_file = RDS_PURGED

读取阶段
  -> storage_source=OSS 时优先读 OSS
  -> 失败时按规则回退 RDS
```

归档主入口：

- 归档服务实现：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:93)
- 定时任务入口：[TransTaskContentOssArchiveTask.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/task/TransTaskContentOssArchiveTask.java:39)

## 3. 实时写入阶段：正文先落 archive 表

当前代码里，`storage_source=ARCHIVED` 的任务，实时正文不是写主表，而是直接写 `trans_task_content_archive`。

读写分流逻辑：

- 读取统一入口：[TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:61)
- ASR 保存分流：[TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:206)
- 翻译结果保存分流：[TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:515)

这意味着 OSS 归档流程的主输入源，当前实际是 `trans_task_content_archive`，不是旧的 `trans_task_content`。

## 4. 候选任务是怎么筛出来的

归档任务开始时，会先解析一份“运行时策略”，策略来源分两层：

1. `application.yml` / profile 中的默认配置
2. `sys_dynamic_config` 里的动态 JSON 策略

对应代码：

- 静态配置对象：[TransTaskContentOssArchiveProperties.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/config/TransTaskContentOssArchiveProperties.java:12)
- 动态配置解析：[TransTaskContentOssArchiveRuntimePolicyResolver.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveRuntimePolicyResolver.java:35)
- 运行时策略对象：[TransTaskContentOssArchiveRuntimePolicy.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveRuntimePolicy.java:12)

候选筛选条件在 SQL 里比较明确：

- 只选 `trans_task.storage_source = 'ARCHIVED'`
- `update_time < candidateBefore`
- 没有“不可重试”的归档记录
- 如果配置了 canary allowlist，只处理白名单任务/用户

对应 SQL：

- [TransTaskMapper.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/mapper/TransTaskMapper.java:28)

这里的 `NOT EXISTS` 条件比较关键：  
只要 `trans_task_content_archive_file` 里已经有终态记录，或者失败次数超过上限，就不会继续重复归档。

## 5. 单任务归档的具体步骤

单个任务归档逻辑在 `archiveTask(...)` 里，顺序基本如下：

1. 重新查任务，确认还是 `ARCHIVED`
2. 查当前任务的归档元数据 `trans_task_content_archive_file`
3. 如果元数据已是终态，直接跳过
4. 统计正文行数
5. 空任务标记 `SKIPPED_EMPTY`
6. 生成 object key
7. 元数据先置为 `UPLOADING`
8. 如果历史任务状态没闭合，先修复 `status/end_time`
9. 读取正文列表
10. 构造 `ArchivePayload`
11. 转 JSON -> gzip -> sha256
12. 上传 OSS
13. 立刻回读 OSS 做完整性校验
14. 再次校验 RDS 行数没变化
15. 元数据置为 `VERIFIED`

核心代码：

- 入口与状态判断：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:179)
- object key 生成：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:596)
- 上传前元数据置 `UPLOADING`：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:623)
- 校验成功置 `VERIFIED`：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:642)
- 失败置 `FAILED`：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:654)

### 5.1 object key 规则

默认 key 形如：

```text
trans-task-content/{region}/yyyy/MM/dd/task-{taskId}.v1.json.gz
```

如果运行时策略里有 `objectKeyPrefix`，会优先使用，再把 `${app.region}` 替换成当前区域。

代码见：

- [TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:596)

### 5.2 上传对象内容格式

OSS 里存的不是一行行正文，而是一整个任务的 `ArchivePayload` JSON，再做 gzip。

Payload 里包含：

- task 维度信息：`taskId/userId/enterpriseAccountId/langPairs/model/start/end/sourceTable`
- contents 列表：逐条正文行的 `source/target/start/end/asr ids/create/update`

编码解码代码：

- [TransTaskContentOssArchiveCodec.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveCodec.java:20)

### 5.3 为什么上传后还要回读

这里不是只信本地 gzip 结果，而是上传后立刻：

1. `getObjectBytes`
2. 重新算 sha256
3. `getObjectLength`
4. 对比上传前长度

然后还会再查一次 RDS 当前 row count，确认上传期间正文没有变化。

代码见：

- [TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:225)

这一步是整个流程里最重要的“防半成功”保护。

## 6. purge RDS 热副本的逻辑

OSS 上传成功并不代表立刻删 RDS。删库是单独阶段，由 `purgeRdsEnabled` 控制。

purge 候选条件：

- `archive_status in (VERIFIED, RDS_PURGING)`
- `storage_type = OSS`
- `oss_bucket = 当前配置 bucket`
- `source_table = trans_task_content_archive`
- `archive_time <= purgeBefore`
- canary / purge canary 命中

代码见：

- [TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:253)

单任务 purge 过程：

1. 校验 record 确实属于当前 bucket
2. 校验 source table 只支持 `trans_task_content_archive`
3. 校验任务当前还是 `storage_source=ARCHIVED`
4. 统计 purge 前 RDS 行数
5. 行数超过 row budget 直接报错
6. 元数据置为 `RDS_PURGING`
7. 按 `purgeBatchSize` 分批删除 archive 表内容
8. 删除完成后再次统计剩余行数
9. 为 0 时把 `trans_task.storage_source` 从 `ARCHIVED` 切到 `OSS`
10. 元数据置为 `RDS_PURGED`

代码见：

- purge 主逻辑：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:350)
- 分批删除实现：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:400)
- 切换 storage_source 到 OSS：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:667)

这里的一个关键设计是：

**只有 RDS 真删干净后，任务的 `storage_source` 才会切成 `OSS`。**

也就是说，在 `VERIFIED` 到 `RDS_PURGED` 之间，任务仍然被视作 archive 表任务，只是元数据已经知道 OSS 可读。

## 7. 读取正文时，如何在 RDS / OSS 间切换

统一读取入口是：

- [TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:61)

读取规则：

1. `storage_source = OSS`
   - 直接走 `getOssBackedContent(task)`
2. `storage_source = ARCHIVED`
   - 先看元数据是否处于 `RDS_PURGING / RDS_PURGED`
   - 如果是，也会优先尝试读 OSS
   - 否则直接读 `trans_task_content_archive`
3. 其他情况
   - 读 `trans_task_content`

### 7.1 什么时候允许读 OSS

只有元数据满足以下条件才尝试读 OSS：

- `storageType = OSS`
- `ossKey` 非空
- `archiveStatus in (VERIFIED, RDS_PURGING, RDS_PURGED)`
- `ossBucket == 当前配置 bucket`

代码见：

- [TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:123)

### 7.2 OSS 读取失败后的回退

如果 OSS 读取失败，会尝试按 `sourceTable` 回退：

- `source_table = trans_task_content_archive` -> 读 archive 表
- `source_table = trans_task_content` -> 读主表
- 元数据不明确时，优先 archive，再退主表

代码见：

- [TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:170)

### 7.3 为什么 purge 中还要求 fallback 行数完整

如果元数据已经是 `RDS_PURGING/RDS_PURGED`，但 OSS 又读失败，系统不会盲目返回“还能读到的一部分 RDS 数据”。

它会检查：

- fallback 实际行数 `< metadata.row_count`

一旦不完整，直接抛错，不返回残缺正文。

代码见：

- [TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:185)

这块设计很重要，它避免了“接口成功，但正文被静默截断”的问题。

## 8. 定时任务与并发控制

定时任务每 5 分钟跑一次，但实际做了两层防重：

1. `claimScheduleWindow()`
   - 用 `RAtomicLong last_run_at` 做时间窗抢占
2. `RUN_LOCK_PREFIX + region`
   - 用分布式锁保证同一区域只有一个节点跑批
3. 单任务级别又加了 `LOCK_PREFIX + taskId`
   - 防止同一任务被重复处理

代码见：

- 区域级时间窗防抖：[TransTaskContentOssArchiveTask.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/task/TransTaskContentOssArchiveTask.java:88)
- 区域级运行锁：[TransTaskContentOssArchiveTask.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/task/TransTaskContentOssArchiveTask.java:54)
- 任务级锁：[TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:136)

## 9. 安全边界

归档 OSS 客户端不是复用企业 Logo 那套公共资源 bucket，而是专门的私有 bucket 客户端。

安全约束包括：

1. 归档 bucket 不能是公共资源 bucket
2. 非生产只能用测试 bucket
3. CN 正式环境只能用 CN 私有 bucket
4. Global 正式环境只能用 global 私有 bucket
5. 上传后显式把对象 ACL 设为 `Private`

代码见：

- 边界校验：[TransTaskContentArchiveOssClient.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentArchiveOssClient.java:56)
- 上传并设私有 ACL：[TransTaskContentArchiveOssClient.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentArchiveOssClient.java:85)

## 10. 删除任务时，归档文件怎么清理

任务删除时，不只是删数据库元数据，还会尝试删 OSS 对象：

1. 先查询归档文件记录
2. 校验记录 bucket 必须等于当前归档 bucket
3. 事务内删除 `trans_task_content_archive_file`
4. 事务提交后 best-effort 删除 OSS 对象

代码见：

- [TransTaskContentArchiveFileServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentArchiveFileServiceImpl.java:40)

这里也是一个有意的设计：

- 先删 DB 元数据，再 afterCommit 删 OSS
- 避免数据库事务失败时，用户正文对象却被提前删掉

## 11. 状态机总结

`trans_task_content_archive_file.archive_status` 的状态机大致是：

```text
无记录
  -> UPLOADING
  -> VERIFIED
  -> RDS_PURGING
  -> RDS_PURGED

异常分支：
UPLOADING -> FAILED
空正文   -> SKIPPED_EMPTY
删除任务 -> DELETED / DELETE_FAILED（当前代码里主要体现在实体常量和删除链路预留）
```

对应状态常量：

- [TransTaskContentArchiveFile.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTaskContentArchiveFile.java:18)

## 12. 结合“当前会议内容在 trans_task_content_archive”时的结论

如果你关注的是“现在会议内容已经在 `trans_task_content_archive`，那 OSS 归档到底怎么发生”，可以简化成一句话：

> 当前任务结束后的正文先留在 `trans_task_content_archive` 作为 RDS 热副本；定时任务挑出冷任务，把整任务正文打包成一个 `json.gz` 上传到专用私有 OSS，校验通过后把元数据记为 `VERIFIED`；如果打开 purge，再分批删掉 `trans_task_content_archive` 里的热副本，最后把 `trans_task.storage_source` 改成 `OSS`，后续读取就优先从 OSS 走。

## 13. 风险点与关注点

从实现看，后续如果要改这块，最值得注意的是：

1. **`storage_source` 切换时机**
   - 现在是“删完 RDS 才切 OSS”，这保证了切换语义比较稳。

2. **读取回退不能返回残缺数据**
   - `RDS_PURGING/RDS_PURGED` 期间，fallback 行数不足会直接报错，这个约束不要轻易放松。

3. **bucket 绑定是硬约束**
   - 读取和删除都要求 `record.ossBucket == 当前配置 bucket`，跨 bucket 迁移时要同步更新元数据。

4. **单任务是整包归档，不是分片归档**
   - 一个任务正文就是一个 `task-xxx.v1.json.gz`，后续如果正文很大，可能要关注单对象大小和回读成本。

5. **目前 purge 只支持 archive 表**
   - `purgeRdsHotCopy(...)` 明确只支持 `source_table = trans_task_content_archive`，不支持主表 purge。

## 14. 关键代码索引

- 归档主服务  
  [TransTaskContentOssArchiveServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java:48)

- 定时任务  
  [TransTaskContentOssArchiveTask.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/task/TransTaskContentOssArchiveTask.java:19)

- 读取路由  
  [TransTaskContentServiceImpl.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java:61)

- 运行时策略  
  [TransTaskContentOssArchiveRuntimePolicyResolver.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveRuntimePolicyResolver.java:35)

- 对象编码/解码  
  [TransTaskContentOssArchiveCodec.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveCodec.java:26)

- 专用 OSS 客户端与安全边界  
  [TransTaskContentArchiveOssClient.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentArchiveOssClient.java:27)

- 候选 SQL  
  [TransTaskMapper.java](/D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/mapper/TransTaskMapper.java:28)
