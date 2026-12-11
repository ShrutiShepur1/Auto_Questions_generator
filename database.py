import os
import json
import hashlib
from datetime import datetime, date
from decimal import Decimal
import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import generate_password_hash
from config import Config


def _connect(use_db=True):
    kwargs = dict(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        charset='utf8mb4',
        cursorclass=DictCursor,
        autocommit=False,
    )
    if use_db:
        kwargs['database'] = Config.MYSQL_DATABASE
    return pymysql.connect(**kwargs)


def get_db():
    return _connect(use_db=True)


def _normalize_value(val):
    if isinstance(val, (datetime, date)):
        return val.strftime('%Y-%m-%d %H:%M:%S') if isinstance(val, datetime) else val.strftime('%Y-%m-%d')
    if isinstance(val, Decimal):
        return float(val)
    return val


def _normalize_row(row):
    if not row:
        return None
    return {k: _normalize_value(v) for k, v in row.items()}


def _normalize_rows(rows):
    return [_normalize_row(r) for r in rows]


def normalize_question_hash(question_text):
    normalized = " ".join((question_text or "").strip().lower().split())
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def init_db():
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

    # 1. Ensure database exists
    root_conn = _connect(use_db=False)
    try:
        with root_conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{Config.MYSQL_DATABASE}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        root_conn.commit()
    finally:
        root_conn.close()

    # 2. Ensure all tables exist
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL,
                    email VARCHAR(190) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
                    college VARCHAR(200) DEFAULT '',
                    is_active TINYINT(1) NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    file_name VARCHAR(255) NULL,
                    file_type ENUM('pdf', 'txt', 'text') NOT NULL DEFAULT 'text',
                    original_text LONGTEXT NOT NULL,
                    summary_text LONGTEXT NOT NULL,
                    key_takeaways TEXT NULL,
                    word_count_original INT NOT NULL DEFAULT 0,
                    word_count_summary INT NOT NULL DEFAULT 0,
                    sentence_count INT NOT NULL DEFAULT 0,
                    estimated_questions INT NOT NULL DEFAULT 0,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_doc_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS generation_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    document_id INT NOT NULL,
                    user_id INT NOT NULL,
                    difficulty ENUM('easy', 'medium', 'hard', 'mixed') NOT NULL DEFAULT 'medium',
                    mcq_requested INT NOT NULL DEFAULT 0,
                    tf_requested INT NOT NULL DEFAULT 0,
                    short_requested INT NOT NULL DEFAULT 0,
                    total_generated INT NOT NULL DEFAULT 0,
                    summary_length VARCHAR(20) NOT NULL DEFAULT 'medium',
                    engine_used VARCHAR(50) NOT NULL DEFAULT 'local_nlp',
                    status VARCHAR(30) NOT NULL DEFAULT 'completed',
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_hist_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
                    CONSTRAINT fk_hist_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS questions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    document_id INT NOT NULL,
                    history_id INT NULL,
                    user_id INT NOT NULL,
                    question_type ENUM('mcq', 'true_false', 'short_answer') NOT NULL,
                    difficulty ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium',
                    question_text TEXT NOT NULL,
                    options_json TEXT NULL,
                    correct_answer TEXT NOT NULL,
                    explanation TEXT NULL,
                    question_hash CHAR(64) NOT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_q_doc (document_id),
                    INDEX idx_q_type (question_type),
                    INDEX idx_q_diff (difficulty),
                    INDEX idx_q_hash (question_hash),
                    CONSTRAINT fk_q_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
                    CONSTRAINT fk_q_hist FOREIGN KEY (history_id) REFERENCES generation_history(id) ON DELETE SET NULL,
                    CONSTRAINT fk_q_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS quiz_scores (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    document_id INT NOT NULL,
                    score INT NOT NULL,
                    total INT NOT NULL,
                    percentage DECIMAL(5,2) NOT NULL,
                    time_taken_sec INT NOT NULL DEFAULT 0,
                    details_json LONGTEXT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_quiz_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    CONSTRAINT fk_quiz_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS feedback (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    category ENUM('feedback', 'complaint', 'bug', 'feature') NOT NULL DEFAULT 'feedback',
                    subject VARCHAR(255) NOT NULL,
                    message TEXT NOT NULL,
                    rating TINYINT NOT NULL DEFAULT 5,
                    status ENUM('pending', 'reviewed', 'resolved') NOT NULL DEFAULT 'pending',
                    admin_reply TEXT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_fb_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NULL,
                    action VARCHAR(100) NOT NULL,
                    details VARCHAR(500) NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_act_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS site_settings (
                    setting_key VARCHAR(100) PRIMARY KEY,
                    setting_value TEXT NOT NULL,
                    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            ''')

            # Seed default site settings
            cursor.execute(
                "INSERT IGNORE INTO site_settings (setting_key, setting_value) VALUES ('website_name', %s)",
                (Config.APP_NAME,)
            )

            # Seed default admin account if missing
            cursor.execute(
                "SELECT id FROM users WHERE email IN ('admin@autoquestiongen.com', 'admin@studyassistant.com', 'admin') OR role = 'admin' LIMIT 1"
            )
            admin = cursor.fetchone()
            if not admin:
                admin_pass_hash = generate_password_hash("admin123")
                cursor.execute(
                    '''
                    INSERT INTO users (name, email, password_hash, role, college, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ''',
                    ('System Administrator', 'admin@autoquestiongen.com', admin_pass_hash, 'admin', 'Auto Question Generator Admin', 1)
                )
        conn.commit()
    finally:
        conn.close()


# ----------------- Site Settings & Activity Logs -----------------
def get_setting(key, default=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT setting_value FROM site_settings WHERE setting_key = %s", (key,))
            row = cursor.fetchone()
            return row['setting_value'] if row else default
    finally:
        conn.close()


def set_setting(key, value):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO site_settings (setting_key, setting_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                ''',
                (key, value)
            )
        conn.commit()
    finally:
        conn.close()


def log_activity(user_id, action, details=""):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO activity_logs (user_id, action, details) VALUES (%s, %s, %s)",
                (user_id, action[:100], (details or "")[:500])
            )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


def get_recent_activities(limit=12):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                SELECT a.*, u.name as user_name, u.role as user_role
                FROM activity_logs a
                LEFT JOIN users u ON a.user_id = u.id
                ORDER BY a.created_at DESC, a.id DESC
                LIMIT %s
                ''',
                (int(limit),)
            )
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


# ----------------- User Management -----------------
def create_user(name, email, password, role='student', college=''):
    conn = get_db()
    password_hash = generate_password_hash(password)
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO users (name, email, password_hash, role, college, is_active)
                VALUES (%s, %s, %s, %s, %s, 1)
                ''',
                (name.strip(), email.strip().lower(), password_hash, role, college.strip())
            )
            user_id = cursor.lastrowid
        conn.commit()
        log_activity(user_id, "Student Registered", f"{name.strip()} ({email.strip().lower()}) joined")
        return user_id, None
    except pymysql.IntegrityError:
        return None, "Email address already registered!"
    finally:
        conn.close()


def get_user_by_email_or_username(identifier):
    conn = get_db()
    try:
        ident = (identifier or "").strip().lower()
        with conn.cursor() as cursor:
            if ident == 'admin':
                cursor.execute(
                    "SELECT * FROM users WHERE role = 'admin' ORDER BY id ASC LIMIT 1"
                )
            else:
                cursor.execute("SELECT * FROM users WHERE LOWER(email) = %s LIMIT 1", (ident,))
            return _normalize_row(cursor.fetchone())
    finally:
        conn.close()


def get_user_by_id(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            return _normalize_row(cursor.fetchone())
    finally:
        conn.close()


def update_user_profile(user_id, name, email, college):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE users SET name = %s, email = %s, college = %s WHERE id = %s",
                (name.strip(), email.strip().lower(), college.strip(), user_id)
            )
        conn.commit()
        return True, None
    except pymysql.IntegrityError:
        return False, "That email address is already in use."
    finally:
        conn.close()


def update_user_password(user_id, new_password):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (generate_password_hash(new_password), user_id)
            )
        conn.commit()
        return True
    finally:
        conn.close()


def get_all_students(search=""):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            query = '''
                SELECT u.*,
                       COUNT(DISTINCT d.id) as total_documents,
                       COUNT(DISTINCT q.id) as total_questions,
                       COUNT(DISTINCT qs.id) as total_quizzes,
                       ROUND(AVG(qs.percentage), 1) as avg_score
                FROM users u
                LEFT JOIN documents d ON u.id = d.user_id
                LEFT JOIN questions q ON u.id = q.user_id
                LEFT JOIN quiz_scores qs ON u.id = qs.user_id
                WHERE u.role = 'student'
            '''
            params = []
            if search and search.strip():
                like = f"%{search.strip()}%"
                query += " AND (u.name LIKE %s OR u.email LIKE %s OR u.college LIKE %s)"
                params.extend([like, like, like])
            query += " GROUP BY u.id ORDER BY u.created_at DESC, u.id DESC"
            cursor.execute(query, params)
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def toggle_student_status(student_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT is_active, name FROM users WHERE id = %s AND role = 'student'", (student_id,))
            row = cursor.fetchone()
            if not row:
                return None
            new_status = 0 if row['is_active'] else 1
            cursor.execute("UPDATE users SET is_active = %s WHERE id = %s", (new_status, student_id))
        conn.commit()
        log_activity(None, "Student Status Changed", f"{row['name']} marked as {'Active' if new_status else 'Inactive'}")
        return new_status
    finally:
        conn.close()


def delete_user(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM users WHERE id = %s AND role != 'admin'", (user_id,))
            affected = cursor.rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# ----------------- Document Management -----------------
def save_document(user_id, title, original_text, summary_text, key_takeaways="", file_name=None,
                  file_type='text', sentence_count=0, estimated_questions=0):
    orig_words = len(original_text.split())
    summary_words = len(summary_text.split())
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO documents (
                    user_id, title, file_name, file_type, original_text, summary_text,
                    key_takeaways, word_count_original, word_count_summary,
                    sentence_count, estimated_questions
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''',
                (
                    user_id, title[:255], file_name, file_type, original_text, summary_text,
                    key_takeaways, orig_words, summary_words, sentence_count, estimated_questions
                )
            )
            doc_id = cursor.lastrowid
        conn.commit()
        log_activity(user_id, "Document Uploaded", f"Analyzed '{title[:80]}' ({file_type.upper()}, {orig_words} words)")
        return doc_id
    finally:
        conn.close()


def get_document_by_id(doc_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                SELECT d.*, u.name as author_name, u.email as author_email, u.college as author_college
                FROM documents d
                JOIN users u ON d.user_id = u.id
                WHERE d.id = %s
                ''',
                (doc_id,)
            )
            return _normalize_row(cursor.fetchone())
    finally:
        conn.close()


def get_documents_by_user(user_id, limit=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            query = '''
                SELECT d.*, COUNT(DISTINCT q.id) as total_questions
                FROM documents d
                LEFT JOIN questions q ON d.id = q.document_id
                WHERE d.user_id = %s
                GROUP BY d.id
                ORDER BY d.created_at DESC, d.id DESC
            '''
            params = [user_id]
            if limit:
                query += " LIMIT %s"
                params.append(int(limit))
            cursor.execute(query, params)
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def get_all_documents(search="", file_type=""):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            query = '''
                SELECT d.*, u.name as student_name, u.email as student_email,
                       COUNT(DISTINCT q.id) as total_questions
                FROM documents d
                JOIN users u ON d.user_id = u.id
                LEFT JOIN questions q ON d.id = q.document_id
                WHERE 1=1
            '''
            params = []
            if search and search.strip():
                like = f"%{search.strip()}%"
                query += " AND (d.title LIKE %s OR d.file_name LIKE %s OR u.name LIKE %s)"
                params.extend([like, like, like])
            if file_type and file_type in ('pdf', 'txt', 'text'):
                query += " AND d.file_type = %s"
                params.append(file_type)
            query += " GROUP BY d.id ORDER BY d.created_at DESC, d.id DESC"
            cursor.execute(query, params)
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def delete_document(doc_id, user_id=None, is_admin=False):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            if is_admin:
                cursor.execute("DELETE FROM documents WHERE id = %s", (doc_id,))
            else:
                cursor.execute("DELETE FROM documents WHERE id = %s AND user_id = %s", (doc_id, user_id))
            affected = cursor.rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# ----------------- Generation History & Questions -----------------
def save_generation_history(document_id, user_id, difficulty, mcq_req, tf_req, short_req,
                            total_generated, summary_length='medium', engine_used='local_nlp', status='completed'):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO generation_history (
                    document_id, user_id, difficulty, mcq_requested, tf_requested,
                    short_requested, total_generated, summary_length, engine_used, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''',
                (document_id, user_id, difficulty, mcq_req, tf_req, short_req,
                 total_generated, summary_length, engine_used, status)
            )
            hid = cursor.lastrowid
        conn.commit()
        log_activity(user_id, "Questions Generated", f"Generated {total_generated} questions ({difficulty})")
        return hid
    finally:
        conn.close()


def get_generation_history_by_user(user_id, limit=20):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                SELECT gh.*, d.title as document_title
                FROM generation_history gh
                JOIN documents d ON gh.document_id = d.id
                WHERE gh.user_id = %s
                ORDER BY gh.created_at DESC, gh.id DESC
                LIMIT %s
                ''',
                (user_id, int(limit))
            )
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def get_existing_question_hashes(document_id=None, user_id=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            if document_id:
                cursor.execute("SELECT question_hash FROM questions WHERE document_id = %s", (document_id,))
            elif user_id:
                cursor.execute("SELECT question_hash FROM questions WHERE user_id = %s", (user_id,))
            else:
                cursor.execute("SELECT question_hash FROM questions")
            return {r['question_hash'] for r in cursor.fetchall()}
    finally:
        conn.close()


def save_question(document_id, user_id, question_type, question_text, options_list, correct_answer,
                  explanation="", difficulty="medium", history_id=None, prevent_duplicate=True):
    q_hash = normalize_question_hash(question_text)
    options_json = json.dumps(options_list) if options_list else None
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            if prevent_duplicate:
                cursor.execute(
                    "SELECT id FROM questions WHERE document_id = %s AND question_hash = %s LIMIT 1",
                    (document_id, q_hash)
                )
                if cursor.fetchone():
                    return None
            cursor.execute(
                '''
                INSERT INTO questions (
                    document_id, history_id, user_id, question_type, difficulty,
                    question_text, options_json, correct_answer, explanation, question_hash
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''',
                (
                    document_id, history_id, user_id, question_type, difficulty,
                    question_text, options_json, correct_answer, explanation, q_hash
                )
            )
            qid = cursor.lastrowid
        conn.commit()
        return qid
    finally:
        conn.close()


def _attach_options(rows):
    questions = []
    for r in _normalize_rows(rows):
        if r.get('options_json'):
            try:
                r['options'] = json.loads(r['options_json'])
            except Exception:
                r['options'] = []
        else:
            r['options'] = []
        questions.append(r)
    return questions


def get_questions_by_document(document_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM questions WHERE document_id = %s ORDER BY id ASC",
                (document_id,)
            )
            return _attach_options(cursor.fetchall())
    finally:
        conn.close()


def get_questions_filtered(user_id=None, q_type="", difficulty="", search="", document_id=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            query = '''
                SELECT q.*, d.title as document_title, u.name as student_name, u.email as student_email
                FROM questions q
                JOIN documents d ON q.document_id = d.id
                JOIN users u ON q.user_id = u.id
                WHERE 1=1
            '''
            params = []
            if user_id:
                query += " AND q.user_id = %s"
                params.append(user_id)
            if document_id:
                query += " AND q.document_id = %s"
                params.append(int(document_id))
            if q_type and q_type in ('mcq', 'true_false', 'short_answer'):
                query += " AND q.question_type = %s"
                params.append(q_type)
            if difficulty and difficulty in ('easy', 'medium', 'hard'):
                query += " AND q.difficulty = %s"
                params.append(difficulty)
            if search and search.strip():
                like = f"%{search.strip()}%"
                query += " AND (q.question_text LIKE %s OR d.title LIKE %s OR q.correct_answer LIKE %s)"
                params.extend([like, like, like])
            query += " ORDER BY q.created_at DESC, q.id DESC"
            cursor.execute(query, params)
            rows = _attach_options(cursor.fetchall())

            # Flag duplicates across the result set by question_hash
            counts = {}
            for item in rows:
                h = item.get('question_hash', '')
                counts[h] = counts.get(h, 0) + 1
            for item in rows:
                item['is_duplicate'] = counts.get(item.get('question_hash', ''), 0) > 1
            return rows
    finally:
        conn.close()


def delete_question(question_id, user_id=None, is_admin=False):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            if is_admin:
                cursor.execute("DELETE FROM questions WHERE id = %s", (question_id,))
            else:
                cursor.execute("DELETE FROM questions WHERE id = %s AND user_id = %s", (question_id, user_id))
            affected = cursor.rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def delete_duplicate_questions():
    """Removes duplicate questions keeping the earliest ID for each question_hash."""
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                DELETE q1 FROM questions q1
                INNER JOIN questions q2
                ON q1.question_hash = q2.question_hash AND q1.id > q2.id
            ''')
            removed = cursor.rowcount
        conn.commit()
        return removed
    finally:
        conn.close()


# ----------------- Quiz Scores & Student Analytics -----------------
def save_quiz_score(user_id, document_id, score, total, time_taken_sec=0, details=None):
    percentage = round((score / total) * 100, 1) if total > 0 else 0.0
    details_json = json.dumps(details) if details else None
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO quiz_scores (user_id, document_id, score, total, percentage, time_taken_sec, details_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''',
                (user_id, document_id, score, total, percentage, int(time_taken_sec), details_json)
            )
            sid = cursor.lastrowid
        conn.commit()
        log_activity(user_id, "Quiz Completed", f"Scored {score}/{total} ({percentage}%)")
        return sid
    finally:
        conn.close()


def get_quiz_scores_by_user(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                SELECT qs.*, d.title as document_title
                FROM quiz_scores qs
                JOIN documents d ON qs.document_id = d.id
                WHERE qs.user_id = %s
                ORDER BY qs.created_at DESC, qs.id DESC
                ''',
                (user_id,)
            )
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def get_student_analytics(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                SELECT question_type, COUNT(*) as cnt
                FROM questions WHERE user_id = %s GROUP BY question_type
                ''',
                (user_id,)
            )
            type_counts = {r['question_type']: r['cnt'] for r in cursor.fetchall()}

            cursor.execute(
                '''
                SELECT difficulty, COUNT(*) as cnt
                FROM questions WHERE user_id = %s GROUP BY difficulty
                ''',
                (user_id,)
            )
            diff_counts = {r['difficulty']: r['cnt'] for r in cursor.fetchall()}

            cursor.execute(
                '''
                SELECT qs.percentage, qs.score, qs.total, qs.created_at, d.title as document_title
                FROM quiz_scores qs
                JOIN documents d ON qs.document_id = d.id
                WHERE qs.user_id = %s
                ORDER BY qs.created_at ASC, qs.id ASC
                LIMIT 12
                ''',
                (user_id,)
            )
            quiz_trend = _normalize_rows(cursor.fetchall())

            cursor.execute(
                "SELECT MAX(percentage) as best_score, AVG(percentage) as avg_score FROM quiz_scores WHERE user_id = %s",
                (user_id,)
            )
            score_agg = cursor.fetchone()
            return {
                'type_counts': type_counts,
                'diff_counts': diff_counts,
                'quiz_trend': quiz_trend,
                'best_score': float(score_agg['best_score'] or 0),
                'avg_score': round(float(score_agg['avg_score'] or 0), 1),
            }
    finally:
        conn.close()


# ----------------- Feedback & Complaints -----------------
def save_feedback(user_id, category, subject, message, rating=5):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                '''
                INSERT INTO feedback (user_id, category, subject, message, rating)
                VALUES (%s, %s, %s, %s, %s)
                ''',
                (user_id, category, subject.strip()[:255], message.strip(), int(rating))
            )
            fid = cursor.lastrowid
        conn.commit()
        log_activity(user_id, f"Submitted {category.title()}", subject.strip()[:120])
        return fid
    finally:
        conn.close()


def get_feedback_by_user(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM feedback WHERE user_id = %s ORDER BY created_at DESC, id DESC",
                (user_id,)
            )
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def get_all_feedback(category="", status=""):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            query = '''
                SELECT f.*, u.name as student_name, u.email as student_email
                FROM feedback f
                JOIN users u ON f.user_id = u.id
                WHERE 1=1
            '''
            params = []
            if category and category in ('feedback', 'complaint', 'bug', 'feature'):
                query += " AND f.category = %s"
                params.append(category)
            if status and status in ('pending', 'reviewed', 'resolved'):
                query += " AND f.status = %s"
                params.append(status)
            query += " ORDER BY f.created_at DESC, f.id DESC"
            cursor.execute(query, params)
            return _normalize_rows(cursor.fetchall())
    finally:
        conn.close()


def update_feedback_status(feedback_id, status, admin_reply=""):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE feedback SET status = %s, admin_reply = %s WHERE id = %s",
                (status, admin_reply.strip(), feedback_id)
            )
            affected = cursor.rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# ----------------- Dashboard Stats & Admin Reports -----------------
def get_stats(user_id=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            if user_id:
                cursor.execute("SELECT COUNT(*) as c FROM documents WHERE user_id = %s", (user_id,))
                total_docs = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM questions WHERE user_id = %s", (user_id,))
                total_questions = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM quiz_scores WHERE user_id = %s", (user_id,))
                total_quizzes = cursor.fetchone()['c']
                cursor.execute("SELECT AVG(percentage) as avg_p FROM quiz_scores WHERE user_id = %s", (user_id,))
                avg_score = cursor.fetchone()['avg_p']
                return {
                    'total_documents': total_docs,
                    'total_questions': total_questions,
                    'total_quizzes': total_quizzes,
                    'avg_score': round(float(avg_score), 1) if avg_score else 0.0
                }
            else:
                cursor.execute("SELECT COUNT(*) as c FROM users WHERE role = 'student'")
                total_students = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM documents")
                total_docs = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM questions")
                total_questions = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM documents WHERE file_type IN ('pdf', 'txt')")
                total_file_uploads = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM documents WHERE file_type = 'pdf'")
                total_pdfs = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM documents WHERE file_type = 'txt'")
                total_txts = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM quiz_scores")
                total_quizzes = cursor.fetchone()['c']
                cursor.execute("SELECT COUNT(*) as c FROM feedback WHERE status = 'pending'")
                pending_feedback = cursor.fetchone()['c']
                return {
                    'total_students': total_students,
                    'total_documents': total_docs,
                    'total_questions': total_questions,
                    'total_file_uploads': total_file_uploads,
                    'total_pdfs': total_pdfs,
                    'total_txts': total_txts,
                    'total_quizzes': total_quizzes,
                    'pending_feedback': pending_feedback,
                }
    finally:
        conn.close()


def get_admin_reports_data():
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            # Students who generated at least 1 question
            cursor.execute("SELECT COUNT(DISTINCT user_id) as c FROM questions")
            active_generators = cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) as c FROM users WHERE role = 'student'")
            total_students = cursor.fetchone()['c']

            # Question counts by type
            cursor.execute('''
                SELECT question_type, COUNT(*) as cnt
                FROM questions
                GROUP BY question_type
                ORDER BY cnt DESC
            ''')
            by_type = _normalize_rows(cursor.fetchall())

            # Question counts by difficulty
            cursor.execute('''
                SELECT difficulty, COUNT(*) as cnt
                FROM questions
                GROUP BY difficulty
                ORDER BY FIELD(difficulty, 'easy', 'medium', 'hard')
            ''')
            by_difficulty = _normalize_rows(cursor.fetchall())

            # Monthly Question Generation (last 12 months)
            cursor.execute('''
                SELECT DATE_FORMAT(created_at, '%%Y-%%m') as ym,
                       DATE_FORMAT(created_at, '%%b %%Y') as label,
                       COUNT(*) as cnt
                FROM questions
                GROUP BY ym, label
                ORDER BY ym ASC
                LIMIT 12
            ''')
            monthly = _normalize_rows(cursor.fetchall())

            # Daily Question Generation (last 14 days)
            cursor.execute('''
                SELECT DATE_FORMAT(created_at, '%%Y-%%m-%%d') as day,
                       COUNT(*) as cnt
                FROM questions
                WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 14 DAY)
                GROUP BY day
                ORDER BY day ASC
            ''')
            daily = _normalize_rows(cursor.fetchall())

            # Top students by questions created
            cursor.execute('''
                SELECT u.name, u.email, u.college,
                       COUNT(DISTINCT d.id) as docs_count,
                       COUNT(DISTINCT q.id) as questions_count
                FROM users u
                LEFT JOIN documents d ON u.id = d.user_id
                LEFT JOIN questions q ON u.id = q.user_id
                WHERE u.role = 'student'
                GROUP BY u.id
                ORDER BY questions_count DESC, docs_count DESC
                LIMIT 10
            ''')
            top_students = _normalize_rows(cursor.fetchall())

            return {
                'active_generators': active_generators,
                'total_students': total_students,
                'by_type': by_type,
                'by_difficulty': by_difficulty,
                'monthly': monthly,
                'daily': daily,
                'top_students': top_students,
            }
    finally:
        conn.close()
