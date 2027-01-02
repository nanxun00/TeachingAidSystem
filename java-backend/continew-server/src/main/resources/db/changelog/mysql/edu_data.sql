--liquibase formatted sql

--changeset continew:edu-data-001
-- validCheckSum: ANY
-- 默认教师账号：teacher / lzh123456（BCrypt）
INSERT INTO edu_teacher (id, username, password, name)
SELECT '1000000000000000001', 'teacher', '$2a$10$W07DhnxdLu2C0w1gTyD/dOy/LCbX6m8BdqY2WbF7bXXTLydNpuMvy', '教学管理员'
WHERE NOT EXISTS (SELECT 1 FROM edu_teacher WHERE username = 'teacher');
