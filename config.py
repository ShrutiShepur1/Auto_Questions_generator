import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    APP_NAME = os.environ.get('APP_NAME', 'Auto Question Generator')
    SECRET_KEY = os.environ.get('SECRET_KEY', 'auto_question_generator_2026_secure_key')

    # MySQL Workbench 8.0 CE (Local instance MySQL80)
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'root')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'Auto_Question_generation_ai')

    # File upload settings
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'txt'}

    # Question generation safety limits
    MIN_QUESTIONS_PER_TYPE = 0
    MAX_QUESTIONS_PER_TYPE = 20
    MAX_TOTAL_QUESTIONS = 45

    # Optional Hugging Face API Key (gracefully falls back to local NLP engine if empty/unavailable)
    HUGGINGFACE_API_KEY = os.environ.get('HUGGINGFACE_API_KEY', '')
