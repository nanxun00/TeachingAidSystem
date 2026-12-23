--liquibase formatted sql

-- =============================================================================
-- 高风险 SQL 审计说明（执行前必读）
-- 业务用途：删除从未被业务代码引用的孤儿表，并清理演示视频路径。
-- 适用环境：仅限已完成结构评估的测试/预发环境，生产环境需专项审批。
-- 是否首次初始化：否。
-- 是否演示数据清理：部分（演示视频路径清理）。
-- 是否删除已有业务数据：是。DROP TABLE 会删除目标表内全部数据。
-- 是否允许生产环境执行：默认禁止，需人工审批并确认目标表确实无业务引用。
-- 数据恢复方案：执行前完整备份；DROP TABLE 不可自动回滚，只能依赖备份恢复。
-- 特别说明：edu_material_file 已从孤儿表改为资料字节内容表，自本修复起不再
--           列入 DROP 清单，避免重建空表导致原有教学资料文件内容丢失。
-- 注意：本文件仅由 db.changelog-cleanup.yaml 引入，默认不随应用启动执行。
-- =============================================================================

--changeset continew:edu-drop-unused-001 context:@legacy-cleanup
-- 删除从未被业务代码使用的孤儿表（数据均存于主表 JSON 列或实时计算）
-- 注意：edu_material_file 已不再属于孤儿表，禁止在此 DROP，否则会连同
--       教学资料二进制内容一并删除，且后续重建为空表无法恢复内容。
DROP TABLE IF EXISTS edu_question_option;
DROP TABLE IF EXISTS edu_question_attachment;
DROP TABLE IF EXISTS edu_paper_question;
DROP TABLE IF EXISTS edu_record_item;
DROP TABLE IF EXISTS edu_student_mastery;
DROP TABLE IF EXISTS edu_notice_attachment;
DROP TABLE IF EXISTS edu_notice_read;
DROP TABLE IF EXISTS edu_user_profile;

--changeset continew:edu-drop-unused-002 context:@legacy-cleanup
-- edu_material_file 已由 master changelog 的 continew:edu-table-018 创建，
-- 此处保留 CREATE TABLE IF NOT EXISTS 仅为兼容既有执行记录，不会覆盖或清空已有数据。
CREATE TABLE IF NOT EXISTS edu_material_file (
    material_id VARCHAR(32) NOT NULL COMMENT '资料ID',
    file_name VARCHAR(255) DEFAULT NULL COMMENT '原始文件名',
    mime_type VARCHAR(128) DEFAULT NULL COMMENT 'MIME 类型',
    file_size BIGINT DEFAULT 0 COMMENT '文件字节数',
    content LONGBLOB NOT NULL COMMENT '文件二进制内容',
    created_at BIGINT DEFAULT NULL COMMENT '上传时间戳',
    PRIMARY KEY (material_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学资料文件内容（MySQL 存储）';

-- seed 自动写入的演示视频路径不再使用，统一改由数据库资料接口读取
UPDATE edu_material SET video = NULL, file_url = NULL
WHERE video LIKE '/assets/demo-video.%' OR file_url LIKE '/assets/demo-video.%';
