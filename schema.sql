-- Auto Question Generator - MySQL 8.0 Schema
-- Connection: localhost:3306 (MySQL80) | User: root | Database: Auto_Question_generation_ai

CREATE DATABASE IF NOT EXISTS `Auto_Question_generation_ai`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `Auto_Question_generation_ai`;

-- 1. Users Table (Students & Administrators)
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(150) NOT NULL,
    `email` VARCHAR(190) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    `college` VARCHAR(200) DEFAULT '',
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Documents Table (Uploaded PDF/TXT/Text + Content Analysis & Summary)
CREATE TABLE IF NOT EXISTS `documents` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `file_name` VARCHAR(255) NULL,
    `file_type` ENUM('pdf', 'txt', 'text') NOT NULL DEFAULT 'text',
    `original_text` LONGTEXT NOT NULL,
    `summary_text` LONGTEXT NOT NULL,
    `key_takeaways` TEXT NULL,
    `word_count_original` INT NOT NULL DEFAULT 0,
    `word_count_summary` INT NOT NULL DEFAULT 0,
    `sentence_count` INT NOT NULL DEFAULT 0,
    `estimated_questions` INT NOT NULL DEFAULT 0,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_doc_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Generation History Table (Tracks each AI generation run)
CREATE TABLE IF NOT EXISTS `generation_history` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `document_id` INT NOT NULL,
    `user_id` INT NOT NULL,
    `difficulty` ENUM('easy', 'medium', 'hard', 'mixed') NOT NULL DEFAULT 'medium',
    `mcq_requested` INT NOT NULL DEFAULT 0,
    `tf_requested` INT NOT NULL DEFAULT 0,
    `short_requested` INT NOT NULL DEFAULT 0,
    `total_generated` INT NOT NULL DEFAULT 0,
    `summary_length` VARCHAR(20) NOT NULL DEFAULT 'medium',
    `engine_used` VARCHAR(50) NOT NULL DEFAULT 'local_nlp',
    `status` VARCHAR(30) NOT NULL DEFAULT 'completed',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_hist_doc` FOREIGN KEY (`document_id`) REFERENCES `documents`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_hist_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Questions Table (MCQ, True/False, Short Answer)
CREATE TABLE IF NOT EXISTS `questions` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `document_id` INT NOT NULL,
    `history_id` INT NULL,
    `user_id` INT NOT NULL,
    `question_type` ENUM('mcq', 'true_false', 'short_answer') NOT NULL,
    `difficulty` ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium',
    `question_text` TEXT NOT NULL,
    `options_json` TEXT NULL,
    `correct_answer` TEXT NOT NULL,
    `explanation` TEXT NULL,
    `question_hash` CHAR(64) NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_q_doc` (`document_id`),
    INDEX `idx_q_type` (`question_type`),
    INDEX `idx_q_diff` (`difficulty`),
    INDEX `idx_q_hash` (`question_hash`),
    CONSTRAINT `fk_q_doc` FOREIGN KEY (`document_id`) REFERENCES `documents`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_q_hist` FOREIGN KEY (`history_id`) REFERENCES `generation_history`(`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_q_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Quiz Scores Table
CREATE TABLE IF NOT EXISTS `quiz_scores` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `document_id` INT NOT NULL,
    `score` INT NOT NULL,
    `total` INT NOT NULL,
    `percentage` DECIMAL(5,2) NOT NULL,
    `time_taken_sec` INT NOT NULL DEFAULT 0,
    `details_json` LONGTEXT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_quiz_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_quiz_doc` FOREIGN KEY (`document_id`) REFERENCES `documents`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Feedback & Complaints Table
CREATE TABLE IF NOT EXISTS `feedback` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `category` ENUM('feedback', 'complaint', 'bug', 'feature') NOT NULL DEFAULT 'feedback',
    `subject` VARCHAR(255) NOT NULL,
    `message` TEXT NOT NULL,
    `rating` TINYINT NOT NULL DEFAULT 5,
    `status` ENUM('pending', 'reviewed', 'resolved') NOT NULL DEFAULT 'pending',
    `admin_reply` TEXT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_fb_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Recent Activity Logs Table
CREATE TABLE IF NOT EXISTS `activity_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NULL,
    `action` VARCHAR(100) NOT NULL,
    `details` VARCHAR(500) NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_act_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Site Settings Table
CREATE TABLE IF NOT EXISTS `site_settings` (
    `setting_key` VARCHAR(100) PRIMARY KEY,
    `setting_value` TEXT NOT NULL,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
