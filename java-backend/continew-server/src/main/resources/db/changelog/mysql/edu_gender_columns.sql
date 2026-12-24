--liquibase formatted sql
--changeset continew:edu_student-gender-002
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_student' AND COLUMN_NAME = 'gender'
ALTER TABLE edu_student ADD COLUMN gender TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';

--changeset continew:edu_teacher-gender-002
--preconditions onFail:MARK_RAN
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'edu_teacher' AND COLUMN_NAME = 'gender'
ALTER TABLE edu_teacher ADD COLUMN gender TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';
