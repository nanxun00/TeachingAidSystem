--liquibase formatted sql

--changeset continew:edu-demo-seed-001
-- validCheckSum: ANY
--comment 前端演示数据落库：班级/学生/知识库/题库/试卷/答题记录/公告
-- 说明：所有数据来自原前端 demoData.ts，使用 INSERT IGNORE 保证重复执行安全
-- 学生端测试账号：lihua@stu.edu.cn / Stu@123456（c1-s1 李华）；其余演示学生（c1-s2 等）密码均为 admin123

INSERT IGNORE INTO edu_class (id, name, description, class_desc, created_at, teacher_id, published) VALUES
('c1', '软件工程 2201 班', '大二 · 计算机学院', '大二 · 计算机学院', 1765000000000, '1000000000000000001', 1),
('c2', '数据科学 2202 班', '大二 · 数学学院', '大二 · 数学学院', 1765300000000, '1000000000000000001', 1),
('c3', '网络工程 2301 班', '大一 · 计算机学院', '大一 · 计算机学院', 1767200000000, '1000000000000000001', 1);

INSERT IGNORE INTO edu_student (id, class_id, name, no, email, password, published) VALUES
('c1-s1','c1','李华','2022c1001','lihua@stu.edu.cn','$2a$10$Z8wpFyrRiGdtRYxaaMReHujcUkJMcYjfCZ6HSZ8e1CYM14iS77ag2',1),
('c1-s2','c1','王强','2022c1002','stuc12@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s3','c1','孙丽','2022c1003','stuc13@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s4','c1','陈晨','2022c1004','stuc14@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s5','c1','刘洋','2022c1005','stuc15@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s6','c1','周杰','2022c1006','stuc16@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s7','c1','吴芳','2022c1007','stuc17@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c1-s8','c1','郑浩','2022c1008','stuc18@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s1','c2','李华','2022c2001','stuc21@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s2','c2','王强','2022c2002','stuc22@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s3','c2','孙丽','2022c2003','stuc23@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s4','c2','陈晨','2022c2004','stuc24@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s5','c2','刘洋','2022c2005','stuc25@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c2-s6','c2','周杰','2022c2006','stuc26@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s1','c3','李华','2022c3001','stuc31@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s2','c3','王强','2022c3002','stuc32@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s3','c3','孙丽','2022c3003','stuc33@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s4','c3','陈晨','2022c3004','stuc34@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s5','c3','刘洋','2022c3005','stuc35@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s6','c3','周杰','2022c3006','stuc36@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1),
('c3-s7','c3','吴芳','2022c3007','stuc37@edu.cn','$2a$10$7JB720yubVSZvUI0rEqK/.VqGOZTH.ulu33dHOiBE8ByOhJIrdAu2',1);

INSERT IGNORE INTO edu_course (id, class_id, name) VALUES
('k-c1','c1','数据结构'),('k-c2','c1','计算机网络'),('k-c3','c2','概率论与数理统计');

INSERT IGNORE INTO edu_chapter (id, class_id, course, name) VALUES
('k-ch1','c1','数据结构','第一章 绪论'),
('k-ch2','c1','数据结构','第二章 线性表'),
('k-ch3','c1','数据结构','第三章 栈与队列'),
('k-ch4','c1','计算机网络','第三章 传输层'),
('k-ch5','c2','概率论与数理统计','第二章 随机变量');

INSERT IGNORE INTO edu_point (id, class_id, chapter, name) VALUES
('k-cat1','c1','第一章 绪论','数据结构基本概念'),
('k-cat2','c1','第二章 线性表','顺序表与链表'),
('k-cat3','c1','第三章 栈与队列','栈的应用'),
('k-cat4','c1','第三章 传输层','TCP 与 UDP'),
('k-cat5','c2','第二章 随机变量','常见分布');

INSERT IGNORE INTO edu_material (id, class_id, cat, type, name, size, date, content, video, published) VALUES
('sm1','c1','数据结构基本概念','outline','数据结构教学大纲','320 KB',1765000000000,'本章介绍数据结构的基本概念、抽象数据类型与算法复杂度分析。',NULL,1),
('sm2','c1','数据结构基本概念','slides','第1章-绪论课件','2.4 MB',1767200000000,'数据结构绪论，包含数据元素、逻辑结构、存储结构等。',NULL,1),
('sm3','c1','顺序表与链表','video','链表的插入与删除演示','18.6 MB',1768900000000,'链表操作视频演示','/assets/demo-video.mp4',1),
('sm4','c1','栈的应用','exam','栈与队列习题集','640 KB',1770800000000,'栈与队列相关习题。',NULL,1),
('sm5','c1','TCP 与 UDP','slides','传输层协议详解','3.1 MB',1769900000000,'TCP 三次握手、四次挥手与拥塞控制。',NULL,1),
('sm6','c2','常见分布','outline','常见分布知识点梳理','410 KB',1769300000000,'二项分布、泊松分布、正态分布的性质与应用场景。',NULL,1);

INSERT IGNORE INTO edu_question (id, class_id, paper, type, point, difficulty, score, stem, options, answer, analysis, published) VALUES
('q1','c1','数据结构期中考试卷','单选题','数据结构基本概念','简单',5,'数据结构是一门研究什么内容的学科？','["数据元素之间的关系","计算机硬件","操作系统","编程语言"]','A','数据结构研究数据元素之间的逻辑关系与存储方式。',1),
('q2','c1','数据结构期中考试卷','单选题','顺序表与链表','中等',5,'在单链表中删除结点 p 的后继结点，需要修改的指针是？','["p->next","p->next->next","p","head"]','B','令 p->next = p->next->next 即可删除后继。',1),
('q3','c1','数据结构期中考试卷','简答题','栈的应用','中等',10,'简述栈在函数调用中的作用。','[]','保存返回地址与局部变量','函数调用栈用于保存现场。',1),
('q4','c1','数据结构期末考试卷','单选题','TCP 与 UDP','简单',5,'TCP 协议属于 OSI 模型的哪一层？','["网络层","传输层","应用层","数据链路层"]','B','TCP 是传输层协议。',1),
('q5','c1','数据结构期末考试卷','判断题','常见分布','简单',5,'正态分布是连续型随机变量分布。','["正确","错误"]','正确','正态分布为连续型分布。',1);

INSERT IGNORE INTO edu_paper (id, class_id, name, subject, date, ids, published) VALUES
('p1','c1','数据结构期中考试卷','数据结构',1771400000000,'["q1","q2","q3"]',1),
('p2','c1','数据结构期末考试卷','数据结构',1764800000000,'["q4","q5"]',1);

INSERT IGNORE INTO edu_record (id, student_id, student_name, class_id, paper_id, paper_name, ts, items, score, total, correct_count, obj_count, accuracy, duration) VALUES
('rec1','c1-s1','李华','c1','p1','数据结构期中考试卷',1774000000000,'[]',85,100,0,0,85,42),
('rec2','c1-s2','王强','c1','p1','数据结构期中考试卷',1773900000000,'[]',72,100,0,0,72,51),
('rec3','c1-s3','孙丽','c1','p1','数据结构期中考试卷',1773800000000,'[]',93,100,0,0,93,38),
('rec4','c1-s4','陈晨','c1','p1','数据结构期中考试卷',1773700000000,'[]',66,100,0,0,66,55),
('sr1','c1-s1','李华','c1','p1','数据结构期中考试卷',1774000000000,'[{"qid":"q1","type":"单选题","point":"数据结构基本概念","correct":true,"answer":"A","score":5},{"qid":"q2","type":"单选题","point":"顺序表与链表","correct":false,"answer":"A","score":0},{"qid":"q3","type":"简答题","point":"栈的应用","correct":true,"answer":"保存返回地址","score":10}]',85,100,0,0,85,42),
('sr2','c1-s1','李华','c1','p2','数据结构期末考试卷',1771400000000,'[{"qid":"q4","type":"单选题","point":"TCP 与 UDP","correct":true,"answer":"B","score":5},{"qid":"q5","type":"判断题","point":"常见分布","correct":false,"answer":"错误","score":0}]',72,100,0,0,72,50);

INSERT IGNORE INTO edu_notice (id, title, type, content, create_user_string, notice_scope, notice_methods, status, is_timing, publish_time) VALUES
('n1','2026 年春季学期教学系统上线通知','公告','各位师生：新的教学辅助系统已正式上线，支持知识库、题库、智能组卷与学情分析等功能，欢迎使用。','系统管理员','全部','["站内信","弹窗"]','3',0,1774000000000),
('n2','关于期中考试安排的通知','通知','期中考试将于第 10 周进行，请各位教师提前完成试卷命制与发布。','张明','教师','["站内信"]','3',0,1773100000000),
('n3','知识库资料规范要求','公告','上传资料请按课程-章节-知识点三级目录归类，视频时长建议控制在 20 分钟以内。','系统管理员','全部','["站内信"]','3',0,1771300000000),
('n4','系统维护公告（定时发布）','通知','本周日凌晨 2:00-4:00 系统进行维护升级，届时服务暂不可用。','系统管理员','全部','["站内信","弹窗"]','2',1,1780000000000),
('n5','学生账号注册开放通知','公告','学生账号注册功能已开放，请使用学校邮箱完成注册。','系统管理员','学生','["站内信"]','3',0,1768400000000);

--changeset continew:edu-demo-seed-002
--comment 管理端页面展示用日志与消息
INSERT IGNORE INTO sys_log (id, trace_id, description, module, request_url, request_method, status_code, time_taken, ip, address, browser, os, status, create_user, create_time) VALUES
(9001,'log-1','登录成功','登录','/auth/login','POST',200,86,'192.168.1.10','广东 深圳','Chrome 126','Windows 11',1,1,'2026-11-26 09:00:00'),
(9002,'log-2','登录成功','登录','/auth/login','POST',200,72,'192.168.1.23','广东 深圳','Edge 126','Windows 10',1,1,'2026-11-26 07:00:00'),
(9003,'log-3','密码错误','登录','/auth/login','POST',401,12,'10.0.15','北京 海淀','Chrome 125','Windows 11',2,1,'2026-11-25 08:00:00'),
(9004,'log-4','发布试卷','题库试卷','/edu/papers','POST',200,142,'192.168.1.23','广东 深圳','Edge 126','Windows 10',1,1,'2026-11-25 05:00:00'),
(9005,'log-5','上传资料','知识库','/edu/materials','POST',200,231,'192.168.1.31','广东 深圳','Chrome 125','Windows 11',1,1,'2026-11-23 04:00:00');

INSERT IGNORE INTO sys_message (id, title, content, type, path, scope, users, create_time, update_time, deleted) VALUES
(9001,'您有 3 条新的学生测试记录待查看','教师端已同步最新测试记录，请及时查看班级学情。',1,NULL,1,NULL,'2026-11-26 09:00:00',NULL,0),
(9002,'系统配置已更新','登录安全策略已更新，请留意。',1,NULL,1,NULL,'2026-11-25 08:00:00',NULL,0),
(9003,'新用户注册提醒','学生 孙丽 完成了账号注册。',1,NULL,1,NULL,'2026-11-24 06:00:00',NULL,0),
(9004,'每周数据报表已生成','本周活跃用户与访问统计报表已生成。',1,NULL,1,NULL,'2026-11-22 02:00:00',NULL,0);

INSERT IGNORE INTO sys_message_log (message_id, user_id, read_time) VALUES
(9002, 1, '2026-11-25 09:00:00'),
(9004, 1, '2026-11-23 08:00:00');
