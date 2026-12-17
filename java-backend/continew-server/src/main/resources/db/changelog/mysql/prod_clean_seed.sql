--liquibase formatted sql

-- =============================================================================
-- 高风险 SQL 审计说明（执行前必读）
-- 业务用途：上线前清理演示/测试数据，仅保留少量测试账号、班级、试卷与公告。
-- 适用环境：仅限本地/测试/预发环境，禁止在生产环境执行。
-- 是否首次初始化：否（属于上线前的一次性清理）。
-- 是否演示数据清理：是。
-- 是否删除已有业务数据：是。会批量 DELETE 系统用户/角色、教师、学生、答题记录、
--                       班级、试卷、公告、站内消息与日志。
-- 是否允许生产环境执行：禁止。生产执行将不可逆地删除真实用户与教学数据。
-- 数据恢复方案：执行前必须对目标库做完整逻辑备份（mysqldump）；本脚本无回滚段，
--               执行后只能依赖备份恢复。
-- 注意：本文件仅由 db.changelog-cleanup.yaml 引入，默认不随应用启动执行。
-- =============================================================================

--changeset continew:prod-clean-001 context:@legacy-cleanup
-- 上线前清理：只保留三个测试账号（管理员、教师、学生）、一个班级、一名测试学生、
-- 测试题库/试卷与知识库内容；其余演示账号、班级、学生、记录、日志和多余公告全部清除。

-- 1) 系统账号与角色：只保留管理员、教师、学生三类
DELETE FROM `sys_user_role` WHERE `user_id` NOT IN (1, 9001, 9002);
DELETE FROM `sys_user` WHERE `id` NOT IN (1, 9001, 9002);
DELETE FROM `sys_role_menu` WHERE `role_id` NOT IN (1, 10, 11);
DELETE FROM `sys_role_dept` WHERE `role_id` NOT IN (1, 10, 11);
DELETE FROM `sys_role` WHERE `id` NOT IN (1, 10, 11);

UPDATE `sys_user` SET `username` = 'teacher', `nickname` = '测试教师', `description` = '教师端测试账号' WHERE `id` = 9001;
UPDATE `sys_user` SET `username` = 'lihua@stu.edu.cn', `nickname` = '李华', `description` = '学生端测试账号' WHERE `id` = 9002;

-- 2) 教学账号：教师只保留 teacher，学生只保留 李华（c1-s1）
DELETE FROM `edu_teacher` WHERE `username` <> 'teacher';
DELETE FROM `edu_record`;
DELETE FROM `edu_student` WHERE `id` <> 'c1-s1';

-- 3) 班级：只保留一个测试班级
DELETE FROM `edu_class` WHERE `id` <> 'c1';

-- 4) 试卷：只保留测试试卷 p1/p2，清掉运行过程中生成的临时试卷
DELETE FROM `edu_paper` WHERE `id` NOT IN ('p1', 'p2');

-- 5) 公告与日志：只保留上线公告，清除历史日志和消息
DELETE FROM `sys_notice_log`;
DELETE FROM `sys_notice` WHERE `id` <> 1001;
DELETE FROM `edu_notice`;
DELETE FROM `sys_message_log`;
DELETE FROM `sys_message`;
DELETE FROM `sys_log`;
