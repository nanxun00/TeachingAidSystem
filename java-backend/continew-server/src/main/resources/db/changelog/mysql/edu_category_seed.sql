--liquibase formatted sql

--changeset continew:edu-category-001
-- 补充管理端账号分类所需角色与演示账号，供用户管理、文件管理按分类筛选
INSERT IGNORE INTO `sys_role`
(`id`, `name`, `code`, `data_scope`, `description`, `sort`, `is_system`, `create_user`, `create_time`, `tenant_id`)
VALUES
(10, '教师', 'teacher', 4, '教学端教师账号分类', 10, b'0', 1, NOW(), 0),
(11, '学生', 'student', 4, '教学端学生账号分类', 11, b'0', 1, NOW(), 0),
(12, '访客', 'visitor', 4, '教学端访客账号分类', 12, b'0', 1, NOW(), 0);

INSERT IGNORE INTO `sys_user`
(`id`, `username`, `nickname`, `password`, `gender`, `email`, `phone`, `description`, `status`, `is_system`, `dept_id`, `create_user`, `create_time`, `deleted`, `tenant_id`)
VALUES
(9001, 'teacher_sys', '教师账号', '{bcrypt}$2a$10$xAsoeMJ.jc/kSxhviLAg7.j2iFrhi6yYAdniNdjLiIUWU/BRZl2Ti', 1, 'teacher_sys@edu.cn', '13800009001', '教师分类演示账号', 1, b'0', 1, 1, NOW(), 0, 0),
(9002, 'student_sys', '学生账号', '{bcrypt}$2a$10$xAsoeMJ.jc/kSxhviLAg7.j2iFrhi6yYAdniNdjLiIUWU/BRZl2Ti', 2, 'student_sys@edu.cn', '13800009002', '学生分类演示账号', 1, b'0', 1, 1, NOW(), 0, 0),
(9003, 'visitor_sys', '访客账号', '{bcrypt}$2a$10$xAsoeMJ.jc/kSxhviLAg7.j2iFrhi6yYAdniNdjLiIUWU/BRZl2Ti', 1, 'visitor_sys@edu.cn', '13800009003', '访客分类演示账号', 1, b'0', 1, 1, NOW(), 0, 0);

INSERT IGNORE INTO `sys_user_role`
(`id`, `user_id`, `role_id`, `tenant_id`)
VALUES
(19001, 9001, 10, 0),
(19002, 9002, 11, 0),
(19003, 9003, 12, 0);

