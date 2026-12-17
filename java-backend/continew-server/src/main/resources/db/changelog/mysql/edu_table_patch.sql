--liquibase formatted sql

--changeset continew:edu-table-002
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_class' AND COLUMN_NAME = 'class_desc'
ALTER TABLE edu_class ADD COLUMN class_desc VARCHAR(512) DEFAULT NULL COMMENT '班级描述（前端 desc 字段）' AFTER description;

--changeset continew:edu-table-003
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_paper' AND COLUMN_NAME = 'subject'
ALTER TABLE edu_paper ADD COLUMN subject VARCHAR(128) DEFAULT NULL COMMENT '学科' AFTER name;

--changeset continew:edu-table-004
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_record' AND COLUMN_NAME = 'student_name'
ALTER TABLE edu_record ADD COLUMN student_name VARCHAR(64) DEFAULT NULL COMMENT '学生姓名' AFTER student_id;

--changeset continew:edu-table-005
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'file_id'
ALTER TABLE edu_material ADD COLUMN file_id BIGINT DEFAULT NULL COMMENT 'sys_file.id，上传文件' AFTER dur;

--changeset continew:edu-table-006
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'file_url'
ALTER TABLE edu_material ADD COLUMN file_url VARCHAR(512) DEFAULT NULL COMMENT '文件访问地址（视频/PDF/课件）' AFTER file_id;

--changeset continew:edu-table-007
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'mime_type'
ALTER TABLE edu_material ADD COLUMN mime_type VARCHAR(128) DEFAULT NULL COMMENT 'MIME 类型（video/mp4、application/pdf 等）' AFTER file_url;

--changeset continew:edu-table-008
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'file_size'
ALTER TABLE edu_material ADD COLUMN file_size BIGINT DEFAULT 0 COMMENT '文件字节数' AFTER mime_type;

--changeset continew:edu-table-009
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'cover_url'
ALTER TABLE edu_material ADD COLUMN cover_url VARCHAR(512) DEFAULT NULL COMMENT '视频封面地址' AFTER file_size;

--changeset continew:edu-table-010
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'duration_sec'
ALTER TABLE edu_material ADD COLUMN duration_sec INT DEFAULT 0 COMMENT '视频时长（秒）' AFTER cover_url;

--changeset continew:edu-table-011
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'sort_no'
ALTER TABLE edu_material ADD COLUMN sort_no INT DEFAULT 0 COMMENT '排序号' AFTER duration_sec;

--changeset continew:edu-table-012
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_question' AND COLUMN_NAME = 'images'
ALTER TABLE edu_question ADD COLUMN images TEXT COMMENT '题面图片 JSON 数组' AFTER analysis;

--changeset continew:edu-table-013
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_question' AND COLUMN_NAME = 'attachments'
ALTER TABLE edu_question ADD COLUMN attachments TEXT COMMENT '题目附件 JSON 数组（PDF/视频等）' AFTER images;

--changeset continew:edu-table-014
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_notice' AND COLUMN_NAME = 'attachments'
ALTER TABLE edu_notice ADD COLUMN attachments TEXT COMMENT '公告附件 JSON 数组' AFTER content;

--changeset continew:edu-table-015
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_paper' AND COLUMN_NAME = 'file_id'
ALTER TABLE edu_paper ADD COLUMN file_id BIGINT DEFAULT NULL COMMENT '试卷导出文件 sys_file.id' AFTER subject;

--changeset continew:edu-table-016
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'file_type'
ALTER TABLE edu_material ADD COLUMN file_type VARCHAR(32) DEFAULT NULL COMMENT '文件分类：video/pdf/slides/audio/other' AFTER mime_type;

-- 修复：索引元数据应查询 information_schema.STATISTICS，而不是 COLUMNS；
-- 同时补充 TABLE_SCHEMA = DATABASE()，与同文件其他 changeset 保持一致，避免跨库同名索引误判。
--changeset continew:edu-table-017
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_material' AND COLUMN_NAME = 'file_id' AND INDEX_NAME = 'idx_edu_material_file'
CREATE INDEX idx_edu_material_file ON edu_material (file_id);

--changeset continew:edu-table-018
CREATE TABLE IF NOT EXISTS edu_material_file (
    material_id VARCHAR(32) NOT NULL COMMENT '资料ID',
    file_name VARCHAR(255) DEFAULT NULL COMMENT '原始文件名',
    mime_type VARCHAR(128) DEFAULT NULL COMMENT 'MIME 类型',
    file_size BIGINT DEFAULT 0 COMMENT '文件字节数',
    content LONGBLOB NOT NULL COMMENT '文件二进制内容',
    created_at BIGINT DEFAULT NULL COMMENT '上传时间戳',
    PRIMARY KEY (material_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学资料文件内容（MySQL 存储）';

--changeset continew:edu-table-019 context:@legacy-cleanup
UPDATE edu_material SET video = NULL, file_url = NULL
WHERE video LIKE '/assets/demo-video.%' OR file_url LIKE '/assets/demo-video.%';
