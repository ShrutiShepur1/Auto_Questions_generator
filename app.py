import os
import json
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, jsonify, send_file, abort
)
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash

from config import Config
import database as db
import ai_engine

app = Flask(__name__)
app.config.from_object(Config)

# Initialize database and tables on startup
db.init_db()

# Decorators for Access Control
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('user_role') != 'admin':
            flash("Administrator access required for this action.", "danger")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.context_processor
def inject_user():
    return {
        'current_user': {
            'id': session.get('user_id'),
            'name': session.get('user_name'),
            'email': session.get('user_email'),
            'role': session.get('user_role')
        } if 'user_id' in session else None
    }

# ----------------- Public Routes -----------------
@app.route('/')
def index():
    if 'user_id' in session:
        if session.get('user_role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('student_dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        college = request.form.get('college', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return render_template('register.html')

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template('register.html')

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template('register.html')

        user_id, err = db.create_user(name, email, password, role='student', college=college)
        if err:
            flash(err, "danger")
            return render_template('register.html')

        flash("Registration successful! Please log in to your account.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email_or_user = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        expected_role = request.form.get('role', 'student')

        user = db.get_user_by_email_or_username(email_or_user)
        if not user or not check_password_hash(user['password_hash'], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template('login.html', prefilled_role=expected_role)

        # Set session
        session['user_id'] = user['id']
        session['user_name'] = user['name']
        session['user_email'] = user['email']
        session['user_role'] = user['role']

        flash(f"Welcome back, {user['name']}!", "success")

        if user['role'] == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('student_dashboard'))

    role_param = request.args.get('role', 'student')
    return render_template('login.html', prefilled_role=role_param)

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for('login'))

# ----------------- Student Panel Routes -----------------
@app.route('/dashboard')
@login_required
def student_dashboard():
    user_id = session['user_id']
    stats = db.get_stats(user_id)
    recent_notes = db.get_notes_by_user(user_id, limit=5)
    recent_scores = db.get_quiz_scores_by_user(user_id)[:5]
    return render_template('dashboard.html', stats=stats, recent_notes=recent_notes, recent_scores=recent_scores)

@app.route('/notes/new', methods=['GET', 'POST'])
@login_required
def new_note():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        summary_length = request.form.get('summary_length', 'medium')
        input_type = request.form.get('input_type', 'text')
        text_content = request.form.get('notes_text', '').strip()
        num_mcqs = int(request.form.get('num_mcqs', 5))
        num_qa = int(request.form.get('num_qa', 3))

        uploaded_file = request.files.get('pdf_file')
        saved_filename = None

        if input_type == 'file' and uploaded_file and uploaded_file.filename != '':
            filename = secure_filename(uploaded_file.filename)
            ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if ext not in Config.ALLOWED_EXTENSIONS:
                flash("Only PDF or TXT files are supported.", "danger")
                return render_template('new_note.html')

            save_path = os.path.join(Config.UPLOAD_FOLDER, filename)
            uploaded_file.save(save_path)
            saved_filename = filename

            if ext == 'pdf':
                extracted_text = ai_engine.extract_text_from_pdf(save_path)
            else:
                extracted_text = ai_engine.extract_text_from_txt(save_path)

            if not extracted_text:
                flash("Could not extract readable text from the file. Please upload a clear PDF or paste the text.", "danger")
                return render_template('new_note.html')
            text_content = extracted_text

            if not title:
                title = filename.rsplit('.', 1)[0].replace('_', ' ').title()

        if not text_content:
            flash("Please enter notes text or upload a PDF/TXT file.", "danger")
            return render_template('new_note.html')

        if not title:
            first_words = " ".join(text_content.split()[:5])
            title = f"Note: {first_words}..."

        # 1. AI Summarization
        summary_text, takeaways = ai_engine.generate_notes_summary(text_content, summary_length=summary_length)
        key_takeaways_json = json.dumps(takeaways)

        # 2. Save note to Database
        note_id = db.save_note(
            user_id=session['user_id'],
            title=title,
            original_text=text_content,
            summary_text=summary_text,
            key_takeaways=key_takeaways_json,
            file_name=saved_filename
        )

        # 3. AI Question Generation (MCQs + Q&A)
        generated_questions = ai_engine.generate_all_questions(
            text=text_content,
            summary_text=summary_text,
            num_mcqs=num_mcqs,
            num_qa=num_qa
        )

        # 4. Save generated questions to Database
        for q in generated_questions:
            db.save_question(
                note_id=note_id,
                user_id=session['user_id'],
                question_type=q['question_type'],
                question_text=q['question_text'],
                options_list=q.get('options', []),
                correct_answer=q['correct_answer'],
                explanation=q.get('explanation', '')
            )

        flash("AI summary and study questions generated successfully!", "success")
        return redirect(url_for('note_detail', note_id=note_id))

    return render_template('new_note.html')

@app.route('/notes/<int:note_id>')
@login_required
def note_detail(note_id):
    note = db.get_note_by_id(note_id)
    if not note:
        flash("Note not found.", "danger")
        return redirect(url_for('student_dashboard'))

    # Security check: student can only view their own note (admin can view any)
    if session.get('user_role') != 'admin' and note['user_id'] != session['user_id']:
        abort(403)

    questions = db.get_questions_by_note(note_id)
    mcqs = [q for q in questions if q['question_type'] == 'mcq']
    qas = [q for q in questions if q['question_type'] == 'qa']

    takeaways = []
    if note['key_takeaways']:
        try:
            takeaways = json.loads(note['key_takeaways'])
        except Exception:
            takeaways = []

    # Calculate reduction percentage
    orig_words = note['word_count_original']
    summary_words = note['word_count_summary']
    reduction_pct = 0
    if orig_words > 0:
        reduction_pct = round(((orig_words - summary_words) / orig_words) * 100)

    return render_template(
        'note_detail.html',
        note=note,
        mcqs=mcqs,
        qas=qas,
        takeaways=takeaways,
        reduction_pct=reduction_pct
    )

@app.route('/notes/<int:note_id>/quiz')
@login_required
def take_quiz(note_id):
    note = db.get_note_by_id(note_id)
    if not note:
        flash("Note not found.", "danger")
        return redirect(url_for('student_dashboard'))

    questions = db.get_questions_by_note(note_id)
    mcqs = [q for q in questions if q['question_type'] == 'mcq']

    if not mcqs:
        flash("No MCQs found for this note.", "warning")
        return redirect(url_for('note_detail', note_id=note_id))

    return render_template('quiz.html', note=note, mcqs=mcqs)

@app.route('/notes/<int:note_id>/submit-quiz', methods=['POST'])
@login_required
def submit_quiz(note_id):
    note = db.get_note_by_id(note_id)
    if not note:
        return jsonify({'error': 'Note not found'}), 404

    questions = db.get_questions_by_note(note_id)
    mcqs = [q for q in questions if q['question_type'] == 'mcq']

    user_answers = request.get_json() or {}
    score = 0
    total = len(mcqs)
    results = []

    for q in mcqs:
        qid_str = str(q['id'])
        chosen = user_answers.get(qid_str, '').strip().upper()
        correct = q['correct_answer'].strip().upper()

        is_correct = (chosen == correct)
        if is_correct:
            score += 1

        results.append({
            'question_id': q['id'],
            'chosen': chosen,
            'correct': correct,
            'is_correct': is_correct,
            'explanation': q['explanation']
        })

    # Save to database
    db.save_quiz_score(session['user_id'], note_id, score, total)

    return jsonify({
        'score': score,
        'total': total,
        'percentage': round((score / total) * 100, 1) if total > 0 else 0,
        'results': results
    })

@app.route('/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_note(note_id):
    is_admin = (session.get('user_role') == 'admin')
    user_id = session.get('user_id')
    success = db.delete_note(note_id, user_id=user_id, is_admin=is_admin)

    if success:
        flash("Note deleted successfully.", "success")
    else:
        flash("Could not delete note or permission denied.", "danger")

    if is_admin:
        return redirect(url_for('admin_notes'))
    return redirect(url_for('student_history'))

@app.route('/history')
@login_required
def student_history():
    user_id = session['user_id']
    notes = db.get_notes_by_user(user_id)
    quiz_scores = db.get_quiz_scores_by_user(user_id)
    return render_template('history.html', notes=notes, quiz_scores=quiz_scores)

# ----------------- Admin Panel Routes -----------------
@app.route('/admin')
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    stats = db.get_stats()
    students = db.get_all_students()[:5]
    recent_notes = db.get_all_notes()[:5]
    return render_template('admin_dashboard.html', stats=stats, students=students, recent_notes=recent_notes)

@app.route('/admin/students')
@admin_required
def admin_students():
    students = db.get_all_students()
    return render_template('admin_students.html', students=students)

@app.route('/admin/students/<int:student_id>/delete', methods=['POST'])
@admin_required
def admin_delete_student(student_id):
    success = db.delete_user(student_id)
    if success:
        flash("Student account and associated notes removed successfully.", "success")
    else:
        flash("Could not delete student.", "danger")
    return redirect(url_for('admin_students'))

@app.route('/admin/notes')
@admin_required
def admin_notes():
    notes = db.get_all_notes()
    return render_template('admin_notes.html', notes=notes)

@app.route('/admin/questions')
@admin_required
def admin_questions():
    questions = db.get_all_questions()
    return render_template('admin_questions.html', questions=questions)

# ----------------- Error Handlers -----------------
@app.errorhandler(404)
def page_not_found(e):
    return render_template('base.html', custom_body='<div class="container py-5 text-center"><h2>404 - Page Not Found</h2><p class="text-muted">The requested page does not exist.</p><a href="/" class="btn btn-primary mt-3">Return to Home</a></div>'), 404

@app.errorhandler(403)
def forbidden(e):
    return render_template('base.html', custom_body='<div class="container py-5 text-center"><h2>403 - Access Forbidden</h2><p class="text-muted">You do not have permission to view this resource.</p><a href="/" class="btn btn-primary mt-3">Return to Home</a></div>'), 403

if __name__ == '__main__':
    print("=" * 60)
    print("AI Study Assistant - Notes Summarizer & Question Generator")
    print("Default Admin Login: admin@studyassistant.com / admin123 (or 'admin')")
    print("Server running at: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='127.0.0.1', port=5000)
