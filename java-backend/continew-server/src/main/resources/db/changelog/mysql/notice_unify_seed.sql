--liquibase formatted sql

--changeset continew:notice-unify-001
-- 公告统一到 sys_notice：写入初始公告，清理旧教学公告与站内消息种子
INSERT IGNORE INTO `sys_notice`
(`id`, `title`, `content`, `type`, `notice_scope`, `notice_users`, `notice_methods`, `is_timing`, `publish_time`, `is_top`, `status`, `create_user`, `create_time`, `deleted`)
VALUES
(1001, '教学辅助系统公告信息中心上线', '欢迎使用教学辅助系统。管理端发布的公告会同步展示在教师端工作台和学生端学情分析页面。', '1', 1, NULL, JSON_ARRAY(2), b'0', NOW(), b'1', 3, 1, NOW(), 0),
(1002, '关于课程资料上传规范的通知', '请教师按课程-章节-知识点目录上传资料，学生可在知识库按分类检索。', '2', 1, NULL, JSON_ARRAY(2), b'0', NOW(), b'0', 3, 1, NOW(), 0),
(1003, '智能组卷与学情报告使用说明', '智能组卷由后端 AI 接口提供；学情报告支持全部试卷或指定试卷分析。', '1', 1, NULL, JSON_ARRAY(2), b'0', NOW(), b'0', 3, 1, NOW(), 0);

DELETE FROM `edu_notice`;

DELETE FROM `sys_message_log` WHERE `message_id` IN (9001, 9002, 9003, 9004);
DELETE FROM `sys_message` WHERE `id` IN (9001, 9002, 9003, 9004);
