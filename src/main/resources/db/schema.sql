-- Stage 23A - User authentication database schema
-- Database: bmi_health_profiler (SQLite)
-- This script is idempotent: it only creates the table when it is missing.

CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER      PRIMARY KEY AUTOINCREMENT,
    username      VARCHAR(50)  NOT NULL UNIQUE CHECK (length(trim(username)) > 0),
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
