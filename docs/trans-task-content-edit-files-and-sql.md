这次开发涉及的新增/修改文件如下，我按后端、前端、SQL 分开列一下。

**后端**

新增：
- [TransTaskContentParagraph.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTaskContentParagraph.java)
  - 新增段落表实体，对应 `trans_task_content_paragraph`
- [TransTaskContentParagraphMapper.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/mapper/TransTaskContentParagraphMapper.java)
  - 段落表的数据访问
- [ITransTaskContentParagraphService.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/ITransTaskContentParagraphService.java)
  - 段落表 service 接口
- [TransTaskContentParagraphServiceImpl.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentParagraphServiceImpl.java)
  - 段落表 service 实现
- [TransTaskParagraphEditDTO.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/dto/TransTaskParagraphEditDTO.java)
  - 单条段落编辑请求 DTO
- [TransTaskParagraphConfirmRequestDTO.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/dto/TransTaskParagraphConfirmRequestDTO.java)
  - 批量确认编辑请求 DTO

修改：
- [TransTaskController.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/controller/TransTaskController.java)
  - 新增段落正文批量确认接口
- [TransTask.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTask.java)
  - 新增 `storage_source=PARAGRAPH`
- [TransTaskContentArchiveFile.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/TransTaskContentArchiveFile.java)
  - 增加 paragraph 归档来源表常量
- [TransTaskParagraphDTO.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/entity/dto/TransTaskParagraphDTO.java)
  - 段落返回结构补充 `paragraphOrder`、`sourceEdited` 等字段
- [TransTaskMapper.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/mapper/TransTaskMapper.java)
  - 归档候选查询兼容 `PARAGRAPH`
- [ITransTaskContentService.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/ITransTaskContentService.java)
  - 增加 paragraph 物料化、确认编辑接口定义
- [ITransTaskService.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/ITransTaskService.java)
  - 增加确认正文编辑接口定义
- [TransTaskContentOssArchiveCodec.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveCodec.java)
  - 归档编解码支持 paragraph payload
- [TransTaskContentServiceImpl.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentServiceImpl.java)
  - 核心逻辑：旧数据转 paragraph、按段读取、按段编辑校验、保存
- [TransTaskServiceImpl.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskServiceImpl.java)
  - 任务完成时物料化 paragraph，提供确认编辑入口，删除任务时级联删 paragraph
- [TransTaskContentOssArchiveServiceImpl.java](D:/360Downloads/transync/TranSyncServer/src/main/java/com/boredream/springbootdemo/service/impl/TransTaskContentOssArchiveServiceImpl.java)
  - 归档时优先从 paragraph 读取；归档完成后清理 paragraph 和 archive 热数据

测试新增/修改：
- [TransTaskContentParagraphServiceTest.java](D:/360Downloads/transync/TranSyncServer/src/test/java/com/boredream/springbootdemo/service/impl/TransTaskContentParagraphServiceTest.java)
  - 新增段落读取/编辑校验测试
- [TransTaskControllerTest.java](D:/360Downloads/transync/TranSyncServer/src/test/java/com/boredream/springbootdemo/controller/TransTaskControllerTest.java)
  - 增加确认编辑接口测试
- [TransTaskContentOssArchiveCodecTest.java](D:/360Downloads/transync/TranSyncServer/src/test/java/com/boredream/springbootdemo/service/TransTaskContentOssArchiveCodecTest.java)
  - 增加 paragraph 归档编解码测试
- [TransTaskServiceImplExtTest.java](D:/360Downloads/transync/TranSyncServer/src/test/java/com/boredream/springbootdemo/service/impl/TransTaskServiceImplExtTest.java)
  - 补充删除任务时 paragraph 级联删除断言

**前端**

修改：
- [transTask.ts](D:/360Downloads/transync/TranSyncWeb/src/renderer/api/transTask.ts)
  - 增加段落编辑接口定义和请求方法
- [TaskDetailView.vue](D:/360Downloads/transync/TranSyncWeb/src/renderer/views/trans-task/TaskDetailView.vue)
  - 增加编辑态、按段修改、撤销、批量 confirm
- [zh-CN.json](D:/360Downloads/transync/TranSyncWeb/src/renderer/i18n/locales/zh-CN.json)
  - 增加正文编辑相关中文文案
- [en-US.json](D:/360Downloads/transync/TranSyncWeb/src/renderer/i18n/locales/en-US.json)
  - 增加正文编辑相关英文文案

**需要执行的 SQL**

执行这个迁移脚本：
- [V2.0.11_20260618_trans_task_content_paragraph.sql](D:/360Downloads/transync/TranSyncServer/src/main/resources/sql/migrations/V2.0.11_20260618_trans_task_content_paragraph.sql)

如果你想先直接看 SQL 内容，核心就是新建 `trans_task_content_paragraph` 表，包含：
- `trans_task_id`
- `paragraph_order`
- `source_lang`
- `target_lang`
- `source_text`
- `target_text`
- `start_time`
- `end_time`
- `source_edited`
- `source_edit_time`
- 通用主键/时间字段

并建立唯一约束，确保：
- `uniq_trans_task_paragraph (trans_task_id, paragraph_order)`

如果你需要，我下一条可以直接把这份 SQL 原文贴出来，并顺手给你一份“上线执行顺序”。
