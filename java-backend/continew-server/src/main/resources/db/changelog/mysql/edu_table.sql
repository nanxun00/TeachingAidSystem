--liquibase formatted sql

--changeset continew:edu-table-001
CREATE TABLE IF NOT EXISTS edu_teacher (
    id VARCHAR(32) NOT NULL COMMENT '教师账号ID',
    username VARCHAR(64) NOT NULL COMMENT '账号',
    password VARCHAR(128) NOT NULL COMMENT '密码(BCrypt)',
    name VARCHAR(64) DEFAULT NULL COMMENT '姓名',
    PRIMARY KEY (id),
    UNIQUE KEY uk_edu_teacher_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教师账号';

CREATE TABLE IF NOT EXISTS edu_class (
    id VARCHAR(32) NOT NULL,
    name VARCHAR(128) NOT NULL COMMENT '班级名称',
    description VARCHAR(512) DEFAULT NULL COMMENT '描述',
    class_desc VARCHAR(512) DEFAULT NULL COMMENT '班级描述（前端 desc 字段）',
    created_at BIGINT DEFAULT NULL COMMENT '创建时间戳',
    teacher_id VARCHAR(32) DEFAULT NULL COMMENT '归属教师',
    published INT DEFAULT 0 COMMENT '是否发布',
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班级';

CREATE TABLE IF NOT EXISTS edu_student (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL COMMENT '班级ID',
    name VARCHAR(64) DEFAULT NULL COMMENT '姓名',
    no VARCHAR(64) DEFAULT NULL COMMENT '学号',
    email VARCHAR(128) DEFAULT NULL COMMENT '邮箱',
    password VARCHAR(128) DEFAULT NULL COMMENT '密码(BCrypt)',
    published INT DEFAULT 0 COMMENT '是否发布',
    PRIMARY KEY (id),
    UNIQUE KEY uk_edu_student_email (email),
    KEY idx_edu_student_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生';

CREATE TABLE IF NOT EXISTS edu_course (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    name VARCHAR(128) DEFAULT NULL COMMENT '课程名称',
    PRIMARY KEY (id),
    KEY idx_edu_course_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程';

CREATE TABLE IF NOT EXISTS edu_chapter (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    course VARCHAR(128) DEFAULT NULL COMMENT '所属课程(ID或名称)',
    name VARCHAR(128) DEFAULT NULL COMMENT '章节名称',
    PRIMARY KEY (id),
    KEY idx_edu_chapter_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章节';

CREATE TABLE IF NOT EXISTS edu_point (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    chapter VARCHAR(128) DEFAULT NULL COMMENT '所属章节(ID或名称)',
    name VARCHAR(128) DEFAULT NULL COMMENT '知识点名称',
    PRIMARY KEY (id),
    KEY idx_edu_point_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识点';

CREATE TABLE IF NOT EXISTS edu_material (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    cat VARCHAR(128) DEFAULT NULL COMMENT '知识点ID',
    type VARCHAR(32) DEFAULT NULL COMMENT 'outline/slides/video/exam',
    name VARCHAR(255) DEFAULT NULL,
    size VARCHAR(64) DEFAULT NULL,
    date VARCHAR(64) DEFAULT NULL,
    content TEXT,
    video VARCHAR(512) DEFAULT NULL,
    dur VARCHAR(64) DEFAULT NULL,
    file_id BIGINT DEFAULT NULL COMMENT 'sys_file.id，上传文件',
    file_url VARCHAR(512) DEFAULT NULL COMMENT '文件访问地址',
    mime_type VARCHAR(128) DEFAULT NULL COMMENT 'MIME 类型',
    file_type VARCHAR(32) DEFAULT NULL COMMENT 'video/pdf/slides/audio/other',
    file_size BIGINT DEFAULT 0 COMMENT '文件字节数',
    cover_url VARCHAR(512) DEFAULT NULL COMMENT '视频封面地址',
    duration_sec INT DEFAULT 0 COMMENT '视频时长（秒）',
    sort_no INT DEFAULT 0 COMMENT '排序号',
    published INT DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_edu_material_class (class_id),
    KEY idx_edu_material_file (file_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学资料';

CREATE TABLE IF NOT EXISTS edu_question (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    paper VARCHAR(128) DEFAULT NULL COMMENT '所属试卷(ID或名称)',
    type VARCHAR(32) DEFAULT NULL COMMENT 'single/multi/blank/judge',
    point VARCHAR(128) DEFAULT NULL COMMENT '知识点',
    difficulty VARCHAR(32) DEFAULT NULL COMMENT 'easy/medium/hard',
    score INT DEFAULT 0,
    stem TEXT,
    options TEXT COMMENT '选项JSON',
    answer VARCHAR(512) DEFAULT NULL,
    analysis TEXT,
    images TEXT COMMENT '题面图片JSON',
    attachments TEXT COMMENT '题目附件JSON',
    published INT DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_edu_question_class (class_id),
    KEY idx_edu_question_paper (paper)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题目';

CREATE TABLE IF NOT EXISTS edu_paper (
    id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) DEFAULT NULL,
    name VARCHAR(128) DEFAULT NULL,
    subject VARCHAR(128) DEFAULT NULL COMMENT '学科',
    date VARCHAR(64) DEFAULT NULL,
    ids TEXT COMMENT '题目ID列表JSON',
    file_id BIGINT DEFAULT NULL COMMENT '试卷导出文件 sys_file.id',
    owner_id VARCHAR(32) DEFAULT NULL COMMENT '归属学生ID',
    published INT DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_edu_paper_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='试卷';

CREATE TABLE IF NOT EXISTS edu_record (
    id VARCHAR(32) NOT NULL,
    student_id VARCHAR(32) DEFAULT NULL,
    student_name VARCHAR(64) DEFAULT NULL COMMENT '学生姓名',
    class_id VARCHAR(32) DEFAULT NULL,
    paper_id VARCHAR(32) DEFAULT NULL,
    paper_name VARCHAR(128) DEFAULT NULL,
    ts BIGINT DEFAULT NULL COMMENT '交卷时间戳',
    items TEXT COMMENT '答题明细JSON',
    score INT DEFAULT 0,
    total INT DEFAULT 0,
    correct_count INT DEFAULT 0,
    obj_count INT DEFAULT 0,
    accuracy INT DEFAULT 0,
    duration INT DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_edu_record_student (student_id),
    KEY idx_edu_record_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试记录';

CREATE TABLE IF NOT EXISTS edu_notice (
    id VARCHAR(32) NOT NULL,
    title VARCHAR(255) DEFAULT NULL,
    type VARCHAR(32) DEFAULT NULL,
    content TEXT,
    attachments TEXT COMMENT '公告附件JSON',
    create_user_string VARCHAR(64) DEFAULT NULL,
    notice_scope VARCHAR(32) DEFAULT NULL,
    notice_methods VARCHAR(64) DEFAULT NULL,
    status VARCHAR(8) DEFAULT '1',
    is_timing INT DEFAULT 0,
    publish_time BIGINT DEFAULT NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学公告';
