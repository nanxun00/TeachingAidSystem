--liquibase formatted sql

--changeset continew:dashboard-geo-001
-- 地理位置 Top7 演示基线数据：访问日志无地域信息时仍可展示后端统计
CREATE TABLE IF NOT EXISTS `sys_dashboard_geo_sample` (
    `name`  varchar(32) NOT NULL COMMENT '省份名称',
    `value` bigint NOT NULL DEFAULT 0 COMMENT '访问次数',
    PRIMARY KEY (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='仪表盘地域统计基线';

INSERT IGNORE INTO `sys_dashboard_geo_sample` (`name`, `value`) VALUES
('北京市', 186),
('广东省', 152),
('江苏省', 128),
('浙江省', 106),
('山东省', 94),
('四川省', 81),
('湖北省', 73),
('上海市', 68),
('河南省', 61),
('福建省', 55);
