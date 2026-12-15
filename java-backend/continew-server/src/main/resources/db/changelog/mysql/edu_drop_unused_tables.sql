--liquibase formatted sql

--changeset continew:edu-drop-unused-001
-- 删除从未被业务代码使用的孤儿表（数据均存于主表 JSON 列或实时计算）
DROP TABLE IF EXISTS edu_question_option;
DROP TABLE IF EXISTS edu_question_attachment;
DROP TABLE IF EXISTS edu_paper_question;
DROP TABLE IF EXISTS edu_record_item;
DROP TABLE IF EXISTS edu_student_mastery;
DROP TABLE IF EXISTS edu_material_file;
DROP TABLE IF EXISTS edu_notice_attachment;
DROP TABLE IF EXISTS edu_notice_read;
DROP TABLE IF EXISTS edu_user_profile;

--changeset continew:edu-drop-unused-002
-- edu_material_file 已从废弃明细表改为资料文件字节表，需在旧清理动作之后恢复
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
