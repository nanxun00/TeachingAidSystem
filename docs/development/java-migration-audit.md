# Java MySQL 迁移审计

> 状态：待 Java 组与 DBA 审核 ｜ 更新：2026-12-14 ｜ 基线：b8b2325966006bba06c87379e4b847d6f0b13d84

[主清单](../../java-backend/continew-server/src/main/resources/db/changelog/db.changelog-master.yaml) 启用 19 个 MySQL 文件，下表相对其 `mysql/` 目录，按 include 顺序列出全部 44 项。PostgreSQL 未启用。`edu_table_detail.sql`、`edu_table_display.sql`、`edu_demo_detail_seed.sql` 仅留注释，无活动变更。

类别 1 基础结构，2 系统初始化，3 教学结构，4 演示，5 测试，6 破坏性清理，7 删表或重建，8 其他不可逆变更。待执行表示历史表尚无该路径、作者及 ID 的记录且无额外前置条件。列或索引计数取自元数据，条件不满足按 MARK_RAN 记账，查询异常仍可中止。删除栏含覆盖业务值。回滚栏仅指显式 Liquibase rollback。兼容、空库需要程度、存量升级处置均为审计建议，条件兼容仍需用旧版本回归。所有项均需 Java 组确认。

|文件及行|作者:ID|执行条件|影响表|类别|删除|回滚|向后兼容|空库需要|存量升级|Java 确认|
|---|---|---|---|---|---|---|---|---|---|---|
|main_table.sql:3|charles7c:1|待执行|sys_client、sys_dept、sys_dict、sys_dict_item、sys_file、sys_log、sys_menu、sys_message、sys_message_log、sys_notice、sys_notice_log、sys_option、sys_role、sys_role_dept、sys_role_menu、sys_sms_config、sys_sms_log、sys_storage、sys_user、sys_user_password_history、sys_user_role、sys_user_social|1|否|无|条件|是|核对现有结构|是|
|main_table.sql:410|luoqiz:refresh-token-timeout-client-field-mysql|refresh_token_timeout 计数=0|sys_client|1|否|无|条件|是|核对现有结构|是|
|main_table.sql:418|luoqiz:refresh-token-mode-client-field-mysql|refresh_token_mode 计数=0|sys_client|1|否|无|条件|是|核对现有结构|是|
|main_table.sql:426|luoqiz:refresh-token-mode-by-client-type-mysql|refresh_token_mode 计数=1|sys_client|8|覆盖|无|未知|按客户端|核对认证模式|是|
|main_table.sql:434|luoqiz:refresh-token-idle-timeout-client-field-mysql|refresh_token_idle_timeout 计数=0|sys_client|1|否|无|条件|是|核对现有结构|是|
|main_table.sql:442|luoqiz:file-path-index-mysql|idx_file_path 计数=0|sys_file|1|否|无|条件|是|核对现有结构|是|
|main_table.sql:448|luoqiz:file-thumbnail-index-mysql|idx_storage_thumbnail 计数=0|sys_file|1|否|无|条件|是|核对现有结构|是|
|main_data.sql:3|charles7c:1|待执行|sys_client、sys_dept、sys_dict、sys_dict_item、sys_menu、sys_option、sys_role、sys_role_dept、sys_role_menu、sys_storage、sys_user、sys_user_role|2/5|否|无|未知|拆分|禁止原样执行|是|
|main_data.sql:287|luoqiz:2|待执行|sys_role_menu|6|是|无|否|否|禁止|是|
|main_data.sql:292|continew:remove-role-menu-001|待执行|sys_menu、sys_role_menu|6|是|无|否|否|禁止|是|
|plugin/plugin_open.sql:3|chengzi:1|待执行|sys_app、sys_menu|1/2|否|无|条件|按插件|检查菜单冲突|是|
|plugin/plugin_tenant.sql:3|小熊:1|待执行|sys_app、sys_dept、sys_file、sys_log、sys_menu、sys_message、sys_message_log、sys_notice、sys_notice_log、sys_role、sys_role_dept、sys_role_menu、sys_user、sys_user_password_history、sys_user_role、sys_user_social、tenant、tenant_package、tenant_package_menu|1/2/8|否|无|否|按租户|重建唯一索引|是|
|plugin/plugin_tenant.sql:146|luoqiz:2|待执行|sys_role_dept、sys_role_menu、sys_user_role|8|否|无|否|按租户|重建主键及唯一索引|是|
|plugin/plugin_schedule.sql:3|kai:1|待执行|sys_menu|2|否|无|条件|按调度|检查菜单冲突|是|
|plugin/plugin_generator.sql:3|charles7c:1|待执行|gen_config、gen_field_config、sys_menu|1/2|否|无|条件|按生成器|检查菜单冲突|是|
|edu_table.sql:3|continew:edu-table-001|待执行|edu_chapter、edu_class、edu_course、edu_material、edu_notice、edu_paper、edu_point、edu_question、edu_record、edu_student、edu_teacher|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:3|continew:edu-table-002|class_desc 计数=0|edu_class|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:8|continew:edu-table-003|subject 计数=0|edu_paper|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:13|continew:edu-table-004|student_name 计数=0|edu_record|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:18|continew:edu-table-005|file_id 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:23|continew:edu-table-006|file_url 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:28|continew:edu-table-007|mime_type 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:33|continew:edu-table-008|file_size 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:38|continew:edu-table-009|cover_url 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:43|continew:edu-table-010|duration_sec 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:48|continew:edu-table-011|sort_no 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:53|continew:edu-table-012|images 计数=0|edu_question|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:58|continew:edu-table-013|attachments 计数=0|edu_question|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:63|continew:edu-table-014|attachments 计数=0|edu_notice|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:68|continew:edu-table-015|file_id 计数=0|edu_paper|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:73|continew:edu-table-016|file_type 计数=0|edu_material|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:78|continew:edu-table-017|file_id、idx_edu_material_file 计数=0|edu_material|3|否|无|未知|待修复|阻断|是|
|edu_table_patch.sql:83|continew:edu-table-018|待执行|edu_material_file|3|否|无|条件|是|验证字段与锁表|是|
|edu_table_patch.sql:94|continew:edu-table-019|待执行|edu_material|6/8|覆盖|无|否|否|禁止|是|
|edu_data.sql:3|continew:edu-data-001|待执行|edu_teacher|5|否|无|未知|否|禁止|是|
|edu_demo_seed.sql:3|continew:edu-demo-seed-001|待执行|edu_chapter、edu_class、edu_course、edu_material、edu_notice、edu_paper、edu_point、edu_question、edu_record、edu_student|4|否|无|未知|否|禁止|是|
|edu_demo_seed.sql:86|continew:edu-demo-seed-002|待执行|sys_log、sys_message、sys_message_log|4|否|无|未知|否|禁止|是|
|edu_category_seed.sql:3|continew:edu-category-001|待执行|sys_role、sys_user、sys_user_role|2/4|否|无|未知|拆分|禁止原样执行|是|
|notice_unify_seed.sql:3|continew:notice-unify-001|待执行|edu_notice、sys_message、sys_message_log、sys_notice|4/6|是|无|否|否|禁止|是|
|edu_profile_gender_and_cleanup.sql:3|continew:edu-profile-gender-001|待执行|edu_student、edu_teacher、sys_role、sys_user、sys_user_role|3/6|是|无|否|仅字段|禁止原样执行|是|
|dashboard_geo_seed.sql:3|continew:dashboard-geo-001|待执行|sys_dashboard_geo_sample|1/4|否|无|未知|仅表待定|禁止原样执行|是|
|prod_clean_seed.sql:3|continew:prod-clean-001|待执行|edu_class、edu_notice、edu_paper、edu_record、edu_student、edu_teacher、sys_log、sys_message、sys_message_log、sys_notice、sys_notice_log、sys_role、sys_role_dept、sys_role_menu、sys_user、sys_user_role|5/6|是|无|否|否|禁止|是|
|edu_drop_unused_tables.sql:3|continew:edu-drop-unused-001|待执行|edu_material_file、edu_notice_attachment、edu_notice_read、edu_paper_question、edu_question_attachment、edu_question_option、edu_record_item、edu_student_mastery、edu_user_profile|7|是|无|否|否|禁止|是|
|edu_drop_unused_tables.sql:15|continew:edu-drop-unused-002|待执行|edu_material、edu_material_file|3/7/8|覆盖|无|否|仅表|禁止原样执行|是|

## 阻断项与决策

- 隔离 MySQL 8.4.13 空库重放在 `edu-table-017` 中止。查询使用 COLUMNS.INDEX_NAME，且缺少当前库限定。请 Java 组评审基于 STATISTICS 的库、表、列和索引校验，以及历史已登记环境的校验和策略。后续条目仅静态审计，未执行清理。
- `main_data.sql` 首项已有 validCheckSum ANY，需独立比对文件哈希。系统角色、客户端、字典等与预设用户混合。禁用默认账户，独立引导管理员，重新核对租户约束、菜单授权和存储。禁止直接导入示例账号。
- `edu-table-019` 与 `edu-drop-unused-002` 会将匹配演示路径的资料字段置空。`edu-drop-unused-001` 删除九表，含 018 已建的资料二进制表。002 空表重建无法找回文件。需核对历史附件、答题明细及 JSON 数据，不能凭注释认定为空。
- 公告统一会清空教学公告，性别补列与删除用户角色混合，prod-clean 会清空答题记录、日志和消息并按样例筛除账号、班级及试卷。禁止将这些文件作为生产基线。教学教师种子、演示账号、地理样例均需与必需表及授权分离。

## 独立迁移流程建议

1. prod 禁止启动迁移，运行账号不授 DDL 和迁移表写权。空库另审结构及最小种子清单，存量库先只读导出 DATABASECHANGELOG、锁状态、结构及行数，按路径、作者、ID、哈希匹配。出现漂移或未知历史即停止。
2. Java 组与 DBA 单独批准版本化增量清单。独立迁移账号、一次性任务和互斥锁，先 validate、生成预览 SQL，拒绝未批准清理、侧向授权和不可逆 DDL。保留历史，不清校验和，不用标记已执行绕过失败。
3. 备份数据库、文件卷和密钥版本并在隔离副本恢复演练。先扩展兼容字段，再迁数据、校验记录数与附件、分别测试新旧应用，待回滚窗口结束再审批收缩。生产执行需另行授权。
4. MySQL DDL 可能部分生效。失败立即停止发布、隔离写入并保存迁移日志，核对锁所属任务与实际结构，由 DBA 选择受审修复或恢复至独立库并校验后切换。仅在旧应用兼容且数据完整时允许镜像回退。
