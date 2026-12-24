--liquibase formatted sql

--changeset continew:edu-record-item-001
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_record_item'
CREATE TABLE IF NOT EXISTS edu_record_item (
    id VARCHAR(32) NOT NULL COMMENT '作答明细ID',
    record_id VARCHAR(32) DEFAULT NULL COMMENT '所属测试记录ID（edu_record.id）',
    student_id VARCHAR(32) DEFAULT NULL COMMENT '学生ID',
    paper_id VARCHAR(32) DEFAULT NULL COMMENT '试卷ID（考试ID）',
    course_id VARCHAR(32) DEFAULT NULL COMMENT '课程ID',
    point_id VARCHAR(32) DEFAULT NULL COMMENT '知识点ID',
    question_id VARCHAR(32) DEFAULT NULL COMMENT '题目ID',
    point_name VARCHAR(128) DEFAULT NULL COMMENT '知识点名称（冗余展示）',
    question_type VARCHAR(32) DEFAULT NULL COMMENT '题型',
    full_score INT DEFAULT 0 COMMENT '题目满分',
    got_score INT DEFAULT 0 COMMENT '学生实际得分',
    correct TINYINT DEFAULT 0 COMMENT '是否正确（1/0）',
    time_seconds INT DEFAULT 0 COMMENT '本题作答耗时（秒）',
    student_answer VARCHAR(512) DEFAULT NULL COMMENT '学生答案',
    correct_answer VARCHAR(512) DEFAULT NULL COMMENT '正确答案',
    ts BIGINT DEFAULT NULL COMMENT '交卷时间戳',
    PRIMARY KEY (id),
    KEY idx_item_record (record_id),
    KEY idx_item_student (student_id),
    KEY idx_item_paper (paper_id),
    KEY idx_item_question (question_id),
    KEY idx_item_point (point_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='答题明细（每题一行）';

-- 历史数据回填由应用启动时 EduRecordItemBackfillRunner 完成（Java 解析 JSON，
-- 不依赖 JSON_TABLE，兼容各 MySQL 版本）；此处仅负责建表。
