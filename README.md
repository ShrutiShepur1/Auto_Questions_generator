<<<<<<< HEAD
# Auto Question Generator

**Auto Question Generator** is a web-based study and assessment platform built with **Python Flask**, **MySQL 8.0**, **PyPDF**, and **NLP**.

## Database Setup (MySQL Workbench 8.0 CE)
- **Host:** `localhost`
- **Port:** `3306` (Local instance MySQL80)
<<<<<<< HEAD
- **Username:** `username`
- **Password:** `******`
=======
- **Username:** `UserName`
- **Password:** `****`
>>>>>>> 260d3d8 (Updated login and question bank pages)
- **Database:** `Auto_Question_generation_ai`

You can run `schema.sql` directly in MySQL Workbench 8.0 CE or simply start the app (`python app.py`), which automatically creates the database and all 8 tables (`users`, `documents`, `generation_history`, `questions`, `quiz_scores`, `feedback`, `activity_logs`, `site_settings`).

## Run Application
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## Default Admin Login
- **Username / Email:** `admin` (or `admin@autoquestiongen.com`)
- **Password:** `admin123`

## Run Tests
```bash
python test_project.py
```
=======
# Auto_question_generator
Smart AI-Powered Question Generation System
>>>>>>> bd8732a2aba0955b45c41acb74de0471f26f5b6f
