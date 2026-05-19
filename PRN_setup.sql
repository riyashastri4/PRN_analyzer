
DROP DATABASE IF EXISTS spa_db;
CREATE DATABASE spa_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_general_ci;  

USE spa_db;

CREATE TABLE users (
    id            INT           AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)   NOT NULL UNIQUE
                  COLLATE utf8mb4_general_ci,     
    password_hash VARCHAR(64)   NOT NULL,         
    role          ENUM('admin','faculty','student') NOT NULL,
    is_active     TINYINT(1)    NOT NULL DEFAULT 1
                  CHECK (is_active IN (0, 1)),
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE students (
    id            INT           AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100)  NOT NULL,
    department    VARCHAR(100)  NOT NULL,
    marks         DECIMAL(5,2)  NOT NULL
                  CHECK (marks >= 0 AND marks <= 100),
    user_id       INT           NULL,             
    enrolled_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

]CREATE TABLE audit_log (
    id          INT          AUTO_INCREMENT PRIMARY KEY,
    user_id     INT          NULL,
    action      VARCHAR(50)  NOT NULL,
    details     TEXT,
    timestamp   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

CREATE VIEW student_grades AS
SELECT
    id,
    name,
    department,
    marks,
    CASE
        WHEN marks >= 90              THEN 'A'
        WHEN marks >= 75 AND marks < 90 THEN 'B'
        WHEN marks >= 60 AND marks < 75 THEN 'C'
        WHEN marks >= 40 AND marks < 60 THEN 'D'
        ELSE                               'F'
    END AS grade
FROM students;

CREATE VIEW dept_leaderboard AS
SELECT
    department,
    COUNT(*)            AS total_students,
    ROUND(AVG(marks),2) AS avg_marks,
    MAX(marks)          AS highest,
    MIN(marks)          AS lowest
FROM students
GROUP BY department
ORDER BY avg_marks DESC;

INSERT INTO users (username, password_hash, role) VALUES
('admin',
 'f4fd6f44652fcbf93f90d4be11879b24e4f90e8a08d78b8a78e8f7fed9e5c2c6', 
 'admin');

-- faculty123
INSERT INTO users (username, password_hash, role) VALUES
('faculty1',
 '6af44f0a26694e3c11a5e01ad52cd69b13eb4be9c35d1b25ea4ae6e6b7b2acbe', -- faculty123
 'faculty');

-- student123
INSERT INTO users (username, password_hash, role) VALUES
('alice',
 'f4fd6f44652fcbf93f90d4be11879b24e4f90e8a08d78b8a78e8f7fed9e5c2c6', 
 'student');

UPDATE students (name, department, marks, user_id) VALUES
('Riya Shastri',    'Computer Science',  88.5, 3),
('Meenakshi Vedala',        'Electronics',       72.0, NULL),
('Song Mingi',   'Computer Science',  95.0, NULL),
('Hasini Kurikala',      'Mechanical',        55.5, NULL),
('Da Vinci',     'Electronics',       91.0, NULL),
('Di Caprio',        'Computer Science',  42.0, NULL),
('Miranda Priestly',        'Mechanical',        78.5, NULL),
('Elle Woods',     'Electronics',       63.0, NULL),
('Cru Ella',      'Computer Science',  85.0, NULL),
('Nick Wilde',      'Computer Science',  92.0, NULL),
('Ash Ketchum',   'Mechanical',        38.0, NULL);


CREATE USER IF NOT EXISTS 'spa_admin'@'localhost'   IDENTIFIED BY 'AdminPass@123';
CREATE USER IF NOT EXISTS 'spa_faculty'@'localhost' IDENTIFIED BY 'FacultyPass@123';
CREATE USER IF NOT EXISTS 'spa_student'@'localhost' IDENTIFIED BY 'StudentPass@123';

GRANT ALL PRIVILEGES ON spa_db.* TO 'spa_admin'@'localhost';

GRANT SELECT, INSERT, UPDATE ON spa_db.students  TO 'spa_faculty'@'localhost';
GRANT SELECT                 ON spa_db.users     TO 'spa_faculty'@'localhost';
GRANT SELECT, INSERT         ON spa_db.audit_log TO 'spa_faculty'@'localhost';

GRANT SELECT ON spa_db.students  TO 'spa_student'@'localhost';
GRANT SELECT ON spa_db.users     TO 'spa_student'@'localhost';
GRANT INSERT ON spa_db.audit_log TO 'spa_student'@'localhost';

FLUSH PRIVILEGES;

