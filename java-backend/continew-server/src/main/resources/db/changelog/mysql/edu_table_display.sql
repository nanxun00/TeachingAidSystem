--liquibase formatted sql

-- 说明：本文件原有的表 edu_user_profile、edu_student_mastery、edu_notice_read 从未被业务代码
-- 使用（姓名/性别存于 edu_student、edu_teacher 列；掌握度由 AI 接口实时计算；公告已读未实现）。
-- 这些表已删除（见 edu_drop_unused_tables.sql），保留空文件以维持 Liquibase include 结构。
