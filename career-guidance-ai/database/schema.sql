CREATE DATABASE IF NOT EXISTS career_guidance_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE career_guidance_ai;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'student') NOT NULL DEFAULT 'student',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email),
    INDEX idx_users_role (role)
);

CREATE TABLE IF NOT EXISTS student_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    education VARCHAR(150) NOT NULL,
    branch VARCHAR(120) NOT NULL,
    skills TEXT NOT NULL,
    interests TEXT NULL,
    experience_level VARCHAR(50) NOT NULL DEFAULT 'beginner',
    preferred_role VARCHAR(120) NULL,
    preferred_location VARCHAR(120) NULL,
    preferred_work_mode VARCHAR(30) NULL,
    preferred_company_type VARCHAR(50) NULL,
    preferred_min_salary DECIMAL(12, 2) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_student_profiles_user_id
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS jobs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    job_title VARCHAR(150) NOT NULL,
    required_skills TEXT NOT NULL,
    min_salary DECIMAL(12, 2) NOT NULL,
    max_salary DECIMAL(12, 2) NOT NULL,
    experience_level VARCHAR(50) NOT NULL DEFAULT 'beginner',
    location VARCHAR(120) NULL,
    work_mode VARCHAR(30) NULL,
    company_type VARCHAR(50) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_jobs_title (job_title)
);

CREATE TABLE IF NOT EXISTS job_applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    job_id INT NOT NULL,
    student_id INT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'applied',
    admin_notes TEXT NULL,
    interview_at DATETIME NULL,
    rejected_reason TEXT NULL,
    applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_job_applications_job_id
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    CONSTRAINT fk_job_applications_student_id
        FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT uq_job_applications_job_student UNIQUE (job_id, student_id),
    INDEX idx_job_applications_job_id (job_id),
    INDEX idx_job_applications_student_id (student_id),
    INDEX idx_job_applications_status (status),
    INDEX idx_job_applications_applied_at (applied_at),
    INDEX idx_job_applications_interview_at (interview_at)
);

CREATE TABLE IF NOT EXISTS application_timeline_events (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    from_status VARCHAR(30) NULL,
    to_status VARCHAR(30) NULL,
    note TEXT NULL,
    actor_user_id INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_application_timeline_application_id
        FOREIGN KEY (application_id) REFERENCES job_applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_application_timeline_actor_user_id
        FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_application_timeline_application_id (application_id),
    INDEX idx_application_timeline_event_type (event_type),
    INDEX idx_application_timeline_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_password_reset_tokens_user_id
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_password_reset_tokens_user_id (user_id),
    INDEX idx_password_reset_tokens_expires_at (expires_at)
);

CREATE TABLE IF NOT EXISTS email_queue (
    id INT AUTO_INCREMENT PRIMARY KEY,
    to_email VARCHAR(255) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    body TEXT NOT NULL,
    payload_json TEXT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    attempts INT NOT NULL DEFAULT 0,
    last_error TEXT NULL,
    dead_letter_reason VARCHAR(120) NULL,
    next_attempt_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at DATETIME NULL,
    INDEX idx_email_queue_status (status),
    INDEX idx_email_queue_next_attempt_at (next_attempt_at),
    INDEX idx_email_queue_created_at (created_at),
    INDEX idx_email_queue_to_email (to_email)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    actor_user_id INT NULL,
    actor_role VARCHAR(30) NULL,
    action VARCHAR(120) NOT NULL,
    entity_type VARCHAR(80) NULL,
    entity_id VARCHAR(80) NULL,
    metadata_json TEXT NULL,
    ip_address VARCHAR(64) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_logs_actor_user_id
        FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_audit_logs_actor_user_id (actor_user_id),
    INDEX idx_audit_logs_action (action),
    INDEX idx_audit_logs_entity_type (entity_type),
    INDEX idx_audit_logs_entity_id (entity_id),
    INDEX idx_audit_logs_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS login_security_states (
    id INT AUTO_INCREMENT PRIMARY KEY,
    key_type VARCHAR(20) NOT NULL,
    key_value VARCHAR(255) NOT NULL,
    rate_window_started_at DATETIME NULL,
    rate_window_count INT NOT NULL DEFAULT 0,
    failed_window_started_at DATETIME NULL,
    failed_count INT NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_login_security_key UNIQUE (key_type, key_value),
    INDEX idx_login_security_type_value (key_type, key_value),
    INDEX idx_login_security_locked_until (locked_until)
);

CREATE TABLE IF NOT EXISTS learning_path_progress (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    target_role VARCHAR(150) NOT NULL,
    week_number INT NOT NULL,
    skill VARCHAR(120) NOT NULL,
    activity_text TEXT NOT NULL,
    activity_hash VARCHAR(64) NOT NULL,
    is_completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_learning_path_progress_user_id
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT uq_learning_progress_entry UNIQUE (user_id, target_role, week_number, skill, activity_hash),
    INDEX idx_learning_path_progress_user_id (user_id),
    INDEX idx_learning_path_progress_role (target_role),
    INDEX idx_learning_path_progress_completed (is_completed)
);

CREATE TABLE IF NOT EXISTS interview_prep_attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    target_role VARCHAR(150) NOT NULL,
    total_questions INT NOT NULL,
    correct_answers INT NOT NULL,
    score_percent DECIMAL(5, 2) NOT NULL,
    weak_skills_json TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_interview_prep_attempts_user_id
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_interview_prep_attempts_user_id (user_id),
    INDEX idx_interview_prep_attempts_role (target_role),
    INDEX idx_interview_prep_attempts_created_at (created_at)
);
