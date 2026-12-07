--liquibase formatted sql

--changeset continew:edu-profile-gender-001
-- 师生个人资料支持性别；注册用户默认学生，删除访客分类数据
ALTER TABLE `edu_student` ADD COLUMN `gender` TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';
ALTER TABLE `edu_teacher` ADD COLUMN `gender` TINYINT NOT NULL DEFAULT 1 COMMENT '性别：1男 2女';

DELETE FROM `sys_user_role` WHERE `user_id` = 9003;
DELETE FROM `sys_user` WHERE `id` = 9003;
DELETE FROM `sys_role` WHERE `id` = 12;
