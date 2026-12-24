--liquibase formatted sql

-- =============================================================================
-- 高风险 SQL 审计说明（执行前必读）
-- 业务用途：为师生资料新增性别字段，并删除已废弃的访客账号/角色。
-- 适用环境：所有环境（本文件已列入默认 db.changelog-master.yaml）。
-- 是否首次初始化：否（属于增量变更）。
-- 是否演示数据清理：是（删除访客分类数据 user_id=9003 / role_id=12）。
-- 是否删除已有业务数据：是。无条件 DELETE 指定用户、用户角色关联及角色。
-- 是否允许生产环境执行：允许，但执行前需确认 9003/12 在生产并无真实业务数据。
-- 数据恢复方案：DELETE 无自动回滚；执行前备份 sys_user/sys_user_role/sys_role，
--               必要时从备份恢复。
-- =============================================================================

--changeset continew:edu-profile-gender-001 context:@legacy-cleanup
-- 师生个人资料支持性别；注册用户默认学生，删除访客分类数据
ALTER TABLE `edu_student` ADD COLUMN `gender` TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';
ALTER TABLE `edu_teacher` ADD COLUMN `gender` TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';

DELETE FROM `sys_user_role` WHERE `user_id` = 9003;
DELETE FROM `sys_user` WHERE `id` = 9003;
DELETE FROM `sys_role` WHERE `id` = 12;
