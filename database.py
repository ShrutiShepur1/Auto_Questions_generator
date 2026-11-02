import sqlite3
import os
import json
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

def get_db():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    conn = get_db()
    cursor = conn.cursor()

    # Users Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'student',
            college TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Notes Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            original_text TEXT NOT NULL,
            summary_text TEXT NOT NULL,
            key_takeaways TEXT,
            file_name TEXT,
            word_count_original INTEGER DEFAULT 0,
            word_count_summary INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')

    # Questions Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            note_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            question_type TEXT NOT NULL, -- 'mcq' or 'qa'
            question_text TEXT NOT NULL,
            options_json TEXT,          -- JSON string of options for MCQs
            correct_answer TEXT NOT NULL,
            explanation TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (note_id) REFERENCES notes (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')

    # Quiz Scores Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quiz_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            note_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            percentage REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (note_id) REFERENCES notes (id) ON DELETE CASCADE
        )
    ''')

    # Seed Default Admin Account if not exists
    cursor.execute("SELECT id FROM users WHERE email = 'admin@studyassistant.com' OR email = 'admin'")
    admin = cursor.fetchone()
    if not admin:
        admin_pass_hash = generate_password_hash("admin123")
        cursor.execute('''
            INSERT INTO users (name, email, password_hash, role, college)
            VALUES (?, ?, ?, ?, ?)
        ''', ('College Administrator', 'admin@studyassistant.com', admin_pass_hash, 'admin', 'Engineering College'))
        print("[DATABASE] Default Admin created: admin@studyassistant.com / admin123")

    conn.commit()
    conn.close()

# User Management Helpers
def create_user(name, email, password, role='student', college=''):
    conn = get_db()
    cursor = conn.cursor()
    password_hash = generate_password_hash(password)
    try:
        cursor.execute('''
            INSERT INTO users (name, email, password_hash, role, college)
            VALUES (?, ?, ?, ?, ?)
        ''', (name, email.strip().lower(), password_hash, role, college))
        conn.commit()
        user_id = cursor.lastrowid
        return user_id, None
    except sqlite3.IntegrityError:
        return None, "Email address already registered!"
    finally:
        conn.close()

def get_user_by_email_or_username(identifier):
    conn = get_db()
    cursor = conn.cursor()
    identifier = identifier.strip().lower()
    # Check email or admin shortcut
    if identifier == 'admin':
        cursor.execute("SELECT * FROM users WHERE email = 'admin@studyassistant.com' OR email = 'admin'")
    else:
        cursor.execute("SELECT * FROM users WHERE LOWER(email) = ?", (identifier,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_all_students():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT u.*, 
               COUNT(DISTINCT n.id) as total_notes,
               COUNT(DISTINCT q.id) as total_questions
        FROM users u
        LEFT JOIN notes n ON u.id = n.user_id
        LEFT JOIN questions q ON u.id = q.user_id
        WHERE u.role = 'student'
        GROUP BY u.id
        ORDER BY u.created_at DESC
    ''')
    students = cursor.fetchall()
    conn.close()
    return students

def delete_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ? AND role != 'admin'", (user_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0

# Note Management Helpers
def save_note(user_id, title, original_text, summary_text, key_takeaways="", file_name=None):
    orig_words = len(original_text.split())
    summary_words = len(summary_text.split())
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO notes (user_id, title, original_text, summary_text, key_takeaways, file_name, word_count_original, word_count_summary)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, title, original_text, summary_text, key_takeaways, file_name, orig_words, summary_words))
    conn.commit()
    note_id = cursor.lastrowid
    conn.close()
    return note_id

def get_note_by_id(note_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT n.*, u.name as author_name, u.email as author_email, u.college as author_college
        FROM notes n
        JOIN users u ON n.user_id = u.id
        WHERE n.id = ?
    ''', (note_id,))
    note = cursor.fetchone()
    conn.close()
    return note

def get_notes_by_user(user_id, limit=None):
    conn = get_db()
    cursor = conn.cursor()
    query = '''
        SELECT n.*, 
               COUNT(DISTINCT q.id) as total_questions
        FROM notes n
        LEFT JOIN questions q ON n.id = q.note_id
        WHERE n.user_id = ?
        GROUP BY n.id
        ORDER BY n.created_at DESC
    '''
    if limit:
        query += f" LIMIT {int(limit)}"
    cursor.execute(query, (user_id,))
    notes = cursor.fetchall()
    conn.close()
    return notes

def get_all_notes():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT n.*, u.name as student_name, u.email as student_email,
               COUNT(DISTINCT q.id) as total_questions
        FROM notes n
        JOIN users u ON n.user_id = u.id
        LEFT JOIN questions q ON n.id = q.note_id
        GROUP BY n.id
        ORDER BY n.created_at DESC
    ''')
    notes = cursor.fetchall()
    conn.close()
    return notes

def delete_note(note_id, user_id=None, is_admin=False):
    conn = get_db()
    cursor = conn.cursor()
    if is_admin:
        cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    else:
        cursor.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0

# Question Management Helpers
def save_question(note_id, user_id, question_type, question_text, options_list, correct_answer, explanation=""):
    options_json = json.dumps(options_list) if options_list else None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO questions (note_id, user_id, question_type, question_text, options_json, correct_answer, explanation)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (note_id, user_id, question_type, question_text, options_json, correct_answer, explanation))
    conn.commit()
    qid = cursor.lastrowid
    conn.close()
    return qid

def get_questions_by_note(note_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM questions WHERE note_id = ? ORDER BY id ASC
    ''', (note_id,))
    rows = cursor.fetchall()
    conn.close()
    
    questions = []
    for r in rows:
        item = dict(r)
        if item['options_json']:
            try:
                item['options'] = json.loads(item['options_json'])
            except Exception:
                item['options'] = []
        else:
            item['options'] = []
        questions.append(item)
    return questions

def get_all_questions():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT q.*, n.title as note_title, u.name as student_name, u.email as student_email
        FROM questions q
        JOIN notes n ON q.note_id = n.id
        JOIN users u ON q.user_id = u.id
        ORDER BY q.created_at DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    
    questions = []
    for r in rows:
        item = dict(r)
        if item['options_json']:
            try:
                item['options'] = json.loads(item['options_json'])
            except Exception:
                item['options'] = []
        else:
            item['options'] = []
        questions.append(item)
    return questions

# Quiz Score Helpers
def save_quiz_score(user_id, note_id, score, total):
    percentage = round((score / total) * 100, 1) if total > 0 else 0
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO quiz_scores (user_id, note_id, score, total, percentage)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, note_id, score, total, percentage))
    conn.commit()
    score_id = cursor.lastrowid
    conn.close()
    return score_id

def get_quiz_scores_by_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT qs.*, n.title as note_title
        FROM quiz_scores qs
        JOIN notes n ON qs.note_id = n.id
        WHERE qs.user_id = ?
        ORDER BY qs.created_at DESC
    ''', (user_id,))
    scores = cursor.fetchall()
    conn.close()
    return scores

# Stats Helper
def get_stats(user_id=None):
    conn = get_db()
    cursor = conn.cursor()
    if user_id:
        cursor.execute("SELECT COUNT(*) FROM notes WHERE user_id = ?", (user_id,))
        total_notes = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM questions WHERE user_id = ?", (user_id,))
        total_questions = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM quiz_scores WHERE user_id = ?", (user_id,))
        total_quizzes = cursor.fetchone()[0]
        cursor.execute("SELECT AVG(percentage) FROM quiz_scores WHERE user_id = ?", (user_id,))
        avg_score = cursor.fetchone()[0]
        conn.close()
        return {
            'total_notes': total_notes,
            'total_questions': total_questions,
            'total_quizzes': total_quizzes,
            'avg_score': round(avg_score, 1) if avg_score else 0
        }
    else:
        cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'student'")
        total_students = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM notes")
        total_notes = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM questions")
        total_questions = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM quiz_scores")
        total_quizzes = cursor.fetchone()[0]
        conn.close()
        return {
            'total_students': total_students,
            'total_notes': total_notes,
            'total_questions': total_questions,
            'total_quizzes': total_quizzes
        }
