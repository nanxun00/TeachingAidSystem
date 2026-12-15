--liquibase formatted sql

--changeset continew:edu-data-001
-- 默认教师账号，密码 123456（BCrypt）
INSERT INTO edu_teacher (id, username, password, name)
SELECT '1000000000000000001', 'teacher', '$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2', '教学管理员'
WHERE NOT EXISTS (SELECT 1 FROM edu_teacher WHERE username = 'teacher');
