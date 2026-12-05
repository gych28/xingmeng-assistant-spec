-- ============================================================
-- 星梦智能助手 · 数据库初始化脚本
-- 依据：开发文档/数据库设计.md（v1.0）第三章
-- 数据库：MySQL 8.0+ / InnoDB / utf8mb4 / utf8mb4_0900_ai_ci
--
-- 执行：
--   mysql -u root -p < backend/migrations/init.sql
--
-- 说明：
--   1. 本脚本可重复执行：建库建表均带 IF NOT EXISTS，不删表、不清数据。
--   2. 建表顺序按外键依赖：users → sessions / analysis_records / daily_usage
--      / generation_state / filter_hits。
--   3. 外键统一 ON DELETE RESTRICT / ON UPDATE RESTRICT（设计文档 1.2 节）。
--   4. 时间字段一律由应用层按 UTC+8 写入，禁止使用 NOW() / CURRENT_TIMESTAMP。
-- ============================================================

CREATE DATABASE IF NOT EXISTS `star_dream`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE `star_dream`;

-- ------------------------------------------------------------
-- 1. 用户表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `users` (
  `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username`           VARCHAR(20)     NOT NULL                COMMENT '用户名，3-20个字符，仅字母数字下划线',
  `email`              VARCHAR(254)    NOT NULL                COMMENT '邮箱，统一小写存储',
  `password_hash`      VARCHAR(255)    NOT NULL                COMMENT '密码哈希（bcrypt/argon2id）',
  `agreed_at`          DATETIME        NOT NULL                COMMENT '用户协议同意时间',
  `policy_version`     VARCHAR(20)     NOT NULL                COMMENT '同意的协议版本号',
  `failed_login_count` TINYINT UNSIGNED NOT NULL DEFAULT 0     COMMENT '连续密码错误次数',
  `locked_until`       DATETIME        NULL     DEFAULT NULL  COMMENT '锁定截止时间，NULL为未锁定',
  `created_at`         DATETIME        NOT NULL                COMMENT '注册时间',
  `updated_at`         DATETIME        NOT NULL                COMMENT '最后更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`),
  UNIQUE KEY `uk_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户表';

-- ------------------------------------------------------------
-- 2. 登录会话表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sessions` (
  `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会话ID',
  `user_id`    BIGINT UNSIGNED NOT NULL                COMMENT '所属用户ID',
  `token_hash` CHAR(64) CHARACTER SET ascii NOT NULL   COMMENT '会话令牌SHA-256十六进制',
  `expires_at` DATETIME        NOT NULL                COMMENT '过期时间',
  `created_at` DATETIME        NOT NULL                COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_token_hash` (`token_hash`),
  KEY `idx_user` (`user_id`),
  KEY `idx_expires` (`expires_at`),
  CONSTRAINT `fk_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='登录会话表';

-- ------------------------------------------------------------
-- 3. 分析记录表（星座 + 解梦合并，type 区分）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `analysis_records` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '记录ID',
  `user_id`        BIGINT UNSIGNED NOT NULL                COMMENT '所属用户ID',
  `type`           VARCHAR(20)     NOT NULL                COMMENT '类型：constellation/dream',
  `input_cipher`   BLOB            NOT NULL                COMMENT '表单原始输入JSON的密文',
  `summary_cipher` BLOB            NOT NULL                COMMENT '列表摘要密文',
  `result_cipher`  MEDIUMBLOB      NOT NULL                COMMENT 'AI完整报告密文',
  `created_at`     DATETIME        NOT NULL                COMMENT '分析时间',
  PRIMARY KEY (`id`),
  KEY `idx_user_time` (`user_id`, `created_at` DESC),
  KEY `idx_user_type_time` (`user_id`, `type`, `created_at` DESC),
  CONSTRAINT `fk_analysis_records_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='分析记录表';

-- ------------------------------------------------------------
-- 4. 每日次数表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `daily_usage` (
  `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键',
  `user_id`    BIGINT UNSIGNED NOT NULL                COMMENT '所属用户ID',
  `usage_date` DATE            NOT NULL                COMMENT 'UTC+8日期，按此归日',
  `used_count` INT UNSIGNED    NOT NULL DEFAULT 0      COMMENT '当日已成功生成次数（星座+解梦合计）',
  `created_at` DATETIME        NOT NULL                COMMENT '首次写入时间',
  `updated_at` DATETIME        NOT NULL                COMMENT '最后更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_date` (`user_id`, `usage_date`),
  CONSTRAINT `fk_daily_usage_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日生成次数表';

-- ------------------------------------------------------------
-- 5. 生成状态表（并发锁 + 成功后冷却）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `generation_state` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键',
  `user_id`         BIGINT UNSIGNED NOT NULL                COMMENT '所属用户ID',
  `type`            VARCHAR(20)     NOT NULL                COMMENT '类型：constellation/dream',
  `locked_until`    DATETIME        NULL     DEFAULT NULL  COMMENT '生成锁到期时间，NULL为空闲',
  `last_success_at` DATETIME        NULL     DEFAULT NULL  COMMENT '该类型最近成功生成时间，用于60秒冷却',
  `updated_at`      DATETIME        NOT NULL                COMMENT '最后更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_type` (`user_id`, `type`),
  CONSTRAINT `fk_generation_state_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='生成状态表';

-- ------------------------------------------------------------
-- 6. 敏感命中日志表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `filter_hits` (
  `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键',
  `user_id`    BIGINT UNSIGNED NOT NULL                COMMENT '触发用户ID',
  `hit_type`   VARCHAR(20)     NOT NULL                COMMENT '命中类型：forbidden/self_harm/output',
  `scene`      VARCHAR(20)     NOT NULL                COMMENT '场景：constellation/dream',
  `created_at` DATETIME        NOT NULL                COMMENT '命中时间',
  PRIMARY KEY (`id`),
  KEY `idx_user_time` (`user_id`, `created_at`),
  KEY `idx_created` (`created_at`),
  CONSTRAINT `fk_filter_hits_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='敏感命中日志表';
