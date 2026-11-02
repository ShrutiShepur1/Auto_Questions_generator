import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'college_project_secret_key_2026_secure')
    DATABASE_PATH = os.path.join(BASE_DIR, 'study_assistant.db')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'txt'}
    
    # Optional Hugging Face API Key (if user wants to use cloud models)
    HUGGINGFACE_API_KEY = os.environ.get('HUGGINGFACE_API_KEY', '')
