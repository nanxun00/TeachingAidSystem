--liquibase formatted sql

-- 说明：本文件原有的 5 张明细表（edu_paper_question、edu_question_option、edu_record_item、
-- edu_question_attachment、edu_notice_attachment）从未被业务代码使用，
-- 相关数据均存储在主表 JSON 列（edu_paper.ids / edu_question.options / edu_record.items 等）。
-- 这些表已删除（见 edu_drop_unused_tables.sql），保留空文件以维持 Liquibase include 结构。
