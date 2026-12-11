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
import export_utils

app = Flask(__name__)
app.config.from_object(Config)

# Ensure MySQL database & tables exist on startup
db.init_db()


# ----------------- Decorators -----------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('login'))
        user = db.get_user_by_id(session['user_id'])
        if not user or not user.get('is_active', 1):
            session.clear()
            flash("Your account is inactive or unavailable.", "danger")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('user_role') != 'admin':
            flash("Administrator access required for this page.", "danger")
            return redirect(url_for('login', role='admin'))
        return f(*args, **kwargs)
    return decorated_function


@app.context_processor
def inject_globals():
    website_name = db.get_setting('website_name', Config.APP_NAME) or Config.APP_NAME
    return {
        'website_name': website_name,
        'current_user': {
            'id': session.get('user_id'),
            'name': session.get('user_name'),
            'email': session.get('user_email'),
            'role': session.get('user_role')
        } if 'user_id' in session else None
    }


def _safe_int(value, default=0, min_v=0, max_v=20):
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = default
    return max(min_v, min(max_v, v))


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

        _, err = db.create_user(name, email, password, role='student', college=college)
        if err:
            flash(err, "danger")
            return render_template('register.html')

        flash("Registration successful! Please sign in.", "success")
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

        if not user.get('is_active', 1):
            flash("Your student account has been deactivated by the Administrator.", "danger")
            return render_template('login.html', prefilled_role=expected_role)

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
    recent_docs = db.get_documents_by_user(user_id, limit=5)
    recent_scores = db.get_quiz_scores_by_user(user_id)[:5]
    return render_template(
        'dashboard.html',
        stats=stats,
        recent_notes=recent_docs,
        recent_scores=recent_scores
    )


@app.route('/api/analyze', methods=['POST'])
@login_required
def api_analyze_content():
    """AJAX endpoint for Phase 2 Smart Content Analysis (text, PDF, or TXT)."""
    text_content = request.form.get('notes_text', '').strip()
    uploaded_file = request.files.get('pdf_file')
    source_name = "Direct Text"

    if uploaded_file and uploaded_file.filename:
        filename = secure_filename(uploaded_file.filename)
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if ext not in Config.ALLOWED_EXTENSIONS:
            return jsonify({'error': 'Only .pdf and .txt files are supported.'}), 400

        temp_path = os.path.join(Config.UPLOAD_FOLDER, f"temp_{session['user_id']}_{filename}")
        uploaded_file.save(temp_path)
        try:
            if ext == 'pdf':
                extracted = ai_engine.extract_text_from_pdf(temp_path)
            else:
                extracted = ai_engine.extract_text_from_txt(temp_path)
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

        if not extracted:
            return jsonify({'error': 'The uploaded file appears empty or contains no readable text.'}), 400
        text_content = extracted
        source_name = filename

    analysis = ai_engine.analyze_content(text_content)
    if not analysis['is_valid']:
        return jsonify({
            'error': 'Please provide at least 15 words and 1 full sentence for smart content analysis.',
            'analysis': analysis
        }), 400

    return jsonify({
        'source_name': source_name,
        'analysis': analysis,
        'preview_text': text_content[:600] + ('...' if len(text_content) > 600 else '')
    })


@app.route('/upload', methods=['GET', 'POST'])
@app.route('/notes/new', methods=['GET', 'POST'])
@login_required
def new_note():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        summary_length = request.form.get('summary_length', 'medium')
        input_type = request.form.get('input_type', 'text')
        text_content = request.form.get('notes_text', '').strip()
        difficulty = request.form.get('difficulty', 'medium').lower()
        if difficulty not in ('easy', 'medium', 'hard', 'mixed'):
            difficulty = 'medium'

        num_mcqs = _safe_int(request.form.get('num_mcqs', 5), default=5, min_v=0, max_v=Config.MAX_QUESTIONS_PER_TYPE)
        num_tf = _safe_int(request.form.get('num_tf', 3), default=3, min_v=0, max_v=Config.MAX_QUESTIONS_PER_TYPE)
        num_short = _safe_int(
            request.form.get('num_short', request.form.get('num_qa', 3)),
            default=3, min_v=0, max_v=Config.MAX_QUESTIONS_PER_TYPE
        )

        if num_mcqs + num_tf + num_short == 0:
            flash("Please select at least 1 question to generate.", "warning")
            return render_template('new_note.html')

        uploaded_file = request.files.get('pdf_file')
        saved_filename = None
        file_type = 'text'

        if input_type == 'file' and uploaded_file and uploaded_file.filename:
            filename = secure_filename(uploaded_file.filename)
            ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if ext not in Config.ALLOWED_EXTENSIONS:
                flash("Only PDF or TXT files are supported.", "danger")
                return render_template('new_note.html')

            save_path = os.path.join(Config.UPLOAD_FOLDER, f"{session['user_id']}_{filename}")
            uploaded_file.save(save_path)
            saved_filename = filename
            file_type = ext

            if ext == 'pdf':
                extracted_text = ai_engine.extract_text_from_pdf(save_path)
            else:
                extracted_text = ai_engine.extract_text_from_txt(save_path)

            if not extracted_text:
                flash("Could not extract readable text from the uploaded file (it may be empty or scanned).", "danger")
                return render_template('new_note.html')
            text_content = extracted_text

            if not title:
                title = filename.rsplit('.', 1)[0].replace('_', ' ').title()
        elif input_type == 'file' and not text_content:
            flash("Please choose a PDF or TXT file to upload.", "danger")
            return render_template('new_note.html')

        if not text_content:
            flash("Please enter study notes text or upload a PDF/TXT file.", "danger")
            return render_template('new_note.html')

        analysis = ai_engine.analyze_content(text_content)
        if not analysis['is_valid']:
            flash("Content is too short. Please provide at least 15 words and complete sentences.", "warning")
            return render_template('new_note.html')

        if not title:
            title = f"Study Set: {' '.join(text_content.split()[:5])}..."

        # 1. Summarize
        summary_text, takeaways, engine_used = ai_engine.generate_notes_summary(text_content, summary_length=summary_length)

        # 2. Save document & analysis to MySQL
        doc_id = db.save_document(
            user_id=session['user_id'],
            title=title,
            original_text=text_content,
            summary_text=summary_text,
            key_takeaways=json.dumps(takeaways),
            file_name=saved_filename,
            file_type=file_type,
            sentence_count=analysis['sentence_count'],
            estimated_questions=analysis['estimated_questions'],
        )

        # 3. Generate Questions (MCQ, True/False, Short Answer) with Duplicate Prevention
        generated = ai_engine.generate_all_questions(
            text=text_content,
            summary_text=summary_text,
            num_mcqs=num_mcqs,
            num_tf=num_tf,
            num_short=num_short,
            difficulty=difficulty,
        )

        # 4. Save Generation History
        history_id = db.save_generation_history(
            document_id=doc_id,
            user_id=session['user_id'],
            difficulty=difficulty,
            mcq_req=num_mcqs,
            tf_req=num_tf,
            short_req=num_short,
            total_generated=len(generated),
            summary_length=summary_length,
            engine_used=engine_used,
            status='completed' if generated else 'no_questions_extracted'
        )

        # 5. Save Questions to MySQL
        saved_count = 0
        for q in generated:
            qid = db.save_question(
                document_id=doc_id,
                user_id=session['user_id'],
                question_type=q['question_type'],
                question_text=q['question_text'],
                options_list=q.get('options', []),
                correct_answer=q['correct_answer'],
                explanation=q.get('explanation', ''),
                difficulty=q.get('difficulty', 'medium'),
                history_id=history_id,
                prevent_duplicate=True
            )
            if qid:
                saved_count += 1

        flash(f"Analysis complete! Generated {saved_count} unique questions.", "success")
        return redirect(url_for('note_detail', note_id=doc_id))

    return render_template('new_note.html')


@app.route('/documents/<int:note_id>')
@app.route('/notes/<int:note_id>')
@login_required
def note_detail(note_id):
    doc = db.get_document_by_id(note_id)
    if not doc:
        flash("Document not found.", "danger")
        return redirect(url_for('student_dashboard'))

    if session.get('user_role') != 'admin' and doc['user_id'] != session['user_id']:
        abort(403)

    questions = db.get_questions_by_document(note_id)
    mcqs = [q for q in questions if q['question_type'] == 'mcq']
    tfs = [q for q in questions if q['question_type'] == 'true_false']
    shorts = [q for q in questions if q['question_type'] == 'short_answer']

    takeaways = []
    if doc.get('key_takeaways'):
        try:
            takeaways = json.loads(doc['key_takeaways'])
        except Exception:
            takeaways = []

    orig_words = doc['word_count_original']
    summary_words = doc['word_count_summary']
    reduction_pct = round(((orig_words - summary_words) / orig_words) * 100) if orig_words > 0 else 0

    return render_template(
        'note_detail.html',
        note=doc,
        mcqs=mcqs,
        tfs=tfs,
        qas=shorts,
        takeaways=takeaways,
        reduction_pct=reduction_pct
    )


@app.route('/documents/<int:doc_id>/generate-more', methods=['POST'])
@login_required
def generate_more_questions(doc_id):
    doc = db.get_document_by_id(doc_id)
    if not doc or (session.get('user_role') != 'admin' and doc['user_id'] != session['user_id']):
        abort(403)

    difficulty = request.form.get('difficulty', 'medium')
    if difficulty not in ('easy', 'medium', 'hard', 'mixed'):
        difficulty = 'medium'
    num_mcqs = _safe_int(request.form.get('num_mcqs', 3), default=3, min_v=0, max_v=10)
    num_tf = _safe_int(request.form.get('num_tf', 2), default=2, min_v=0, max_v=10)
    num_short = _safe_int(request.form.get('num_short', 2), default=2, min_v=0, max_v=10)

    existing_hashes = db.get_existing_question_hashes(document_id=doc_id)
    generated = ai_engine.generate_all_questions(
        text=doc['original_text'],
        summary_text=doc['summary_text'],
        num_mcqs=num_mcqs,
        num_tf=num_tf,
        num_short=num_short,
        difficulty=difficulty,
        existing_hashes=existing_hashes
    )

    history_id = db.save_generation_history(
        document_id=doc_id,
        user_id=doc['user_id'],
        difficulty=difficulty,
        mcq_req=num_mcqs,
        tf_req=num_tf,
        short_req=num_short,
        total_generated=len(generated),
        summary_length='existing',
        engine_used='local_nlp'
    )

    added = 0
    for q in generated:
        if db.save_question(
            document_id=doc_id,
            user_id=doc['user_id'],
            question_type=q['question_type'],
            question_text=q['question_text'],
            options_list=q.get('options', []),
            correct_answer=q['correct_answer'],
            explanation=q.get('explanation', ''),
            difficulty=q.get('difficulty', 'medium'),
            history_id=history_id,
            prevent_duplicate=True
        ):
            added += 1

    if added > 0:
        flash(f"Added {added} new non-duplicate questions!", "success")
    else:
        flash("No additional unique questions could be extracted without duplicating existing ones.", "info")
    return redirect(url_for('note_detail', note_id=doc_id))


@app.route('/documents/<int:doc_id>/export/<fmt>')
@login_required
def export_document_questions(doc_id, fmt):
    doc = db.get_document_by_id(doc_id)
    if not doc:
        abort(404)
    if session.get('user_role') != 'admin' and doc['user_id'] != session['user_id']:
        abort(403)

    questions = db.get_questions_by_document(doc_id)
    website_name = db.get_setting('website_name', Config.APP_NAME)
    safe_name = secure_filename(doc['title']) or f"document_{doc_id}"

    if fmt == 'pdf':
        buf = export_utils.generate_questions_pdf(
            title=doc['title'],
            questions=questions,
            summary_text=doc['summary_text'],
            website_name=website_name
        )
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name=f"{safe_name}_questions.pdf")
    elif fmt == 'docx':
        buf = export_utils.generate_questions_docx(
            title=doc['title'],
            questions=questions,
            summary_text=doc['summary_text'],
            website_name=website_name
        )
        return send_file(
            buf,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            as_attachment=True,
            download_name=f"{safe_name}_questions.docx"
        )
    abort(400)


@app.route('/documents/<int:note_id>/quiz')
@app.route('/notes/<int:note_id>/quiz')
@login_required
def take_quiz(note_id):
    doc = db.get_document_by_id(note_id)
    if not doc:
        flash("Document not found.", "danger")
        return redirect(url_for('student_dashboard'))

    if session.get('user_role') != 'admin' and doc['user_id'] != session['user_id']:
        abort(403)

    questions = db.get_questions_by_document(note_id)
    quiz_questions = [q for q in questions if q['question_type'] in ('mcq', 'true_false')]

    if not quiz_questions:
        flash("No MCQ or True/False questions available for a quiz on this document.", "warning")
        return redirect(url_for('note_detail', note_id=note_id))

    return render_template('quiz.html', note=doc, mcqs=quiz_questions)


@app.route('/documents/<int:note_id>/submit-quiz', methods=['POST'])
@app.route('/notes/<int:note_id>/submit-quiz', methods=['POST'])
@login_required
def submit_quiz(note_id):
    doc = db.get_document_by_id(note_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    questions = db.get_questions_by_document(note_id)
    quiz_questions = [q for q in questions if q['question_type'] in ('mcq', 'true_false')]

    payload = request.get_json() or {}
    # Support both direct {qid: answer} and structured {answers: {...}, time_taken_sec: N}
    if 'answers' in payload and isinstance(payload['answers'], dict):
        user_answers = payload['answers']
        time_taken_sec = _safe_int(payload.get('time_taken_sec', 0), default=0, min_v=0, max_v=86400)
    else:
        user_answers = payload
        time_taken_sec = 0

    score = 0
    total = len(quiz_questions)
    results = []

    for q in quiz_questions:
        qid_str = str(q['id'])
        chosen_raw = str(user_answers.get(qid_str, '')).strip()
        correct_raw = str(q['correct_answer']).strip()

        is_correct = (chosen_raw.lower() == correct_raw.lower())
        if is_correct:
            score += 1

        results.append({
            'question_id': q['id'],
            'question_type': q['question_type'],
            'chosen': chosen_raw,
            'correct': correct_raw,
            'is_correct': is_correct,
            'explanation': q['explanation']
        })

    db.save_quiz_score(session['user_id'], note_id, score, total, time_taken_sec=time_taken_sec, details=results)

    return jsonify({
        'score': score,
        'total': total,
        'percentage': round((score / total) * 100, 1) if total > 0 else 0,
        'results': results
    })


@app.route('/documents/<int:note_id>/delete', methods=['POST'])
@app.route('/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_note(note_id):
    is_admin = (session.get('user_role') == 'admin')
    user_id = session.get('user_id')
    success = db.delete_document(note_id, user_id=user_id, is_admin=is_admin)

    flash("Document deleted successfully." if success else "Could not delete document.", "success" if success else "danger")
    if is_admin:
        return redirect(url_for('admin_notes'))
    return redirect(url_for('student_history'))


@app.route('/history')
@login_required
def student_history():
    user_id = session['user_id']
    docs = db.get_documents_by_user(user_id)
    quiz_scores = db.get_quiz_scores_by_user(user_id)
    gen_history = db.get_generation_history_by_user(user_id)
    return render_template('history.html', notes=docs, quiz_scores=quiz_scores, gen_history=gen_history)


@app.route('/question-bank')
@login_required
def student_question_bank():
    user_id = session['user_id']
    q_type = request.args.get('type', '')
    difficulty = request.args.get('difficulty', '')
    search = request.args.get('search', '')
    doc_id = request.args.get('document_id', '')

    questions = db.get_questions_filtered(
        user_id=user_id,
        q_type=q_type,
        difficulty=difficulty,
        search=search,
        document_id=int(doc_id) if doc_id.isdigit() else None
    )
    docs = db.get_documents_by_user(user_id)
    return render_template(
        'question_bank.html',
        questions=questions,
        documents=docs,
        filters={'type': q_type, 'difficulty': difficulty, 'search': search, 'document_id': doc_id}
    )


@app.route('/question-bank/export/<fmt>')
@login_required
def export_student_question_bank(fmt):
    user_id = session['user_id']
    q_type = request.args.get('type', '')
    difficulty = request.args.get('difficulty', '')
    search = request.args.get('search', '')
    doc_id = request.args.get('document_id', '')

    questions = db.get_questions_filtered(
        user_id=user_id,
        q_type=q_type,
        difficulty=difficulty,
        search=search,
        document_id=int(doc_id) if doc_id.isdigit() else None
    )
    website_name = db.get_setting('website_name', Config.APP_NAME)
    if fmt == 'pdf':
        buf = export_utils.generate_questions_pdf("My Question Bank", questions, website_name=website_name)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name="question_bank.pdf")
    elif fmt == 'docx':
        buf = export_utils.generate_questions_docx("My Question Bank", questions, website_name=website_name)
        return send_file(
            buf,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            as_attachment=True,
            download_name="question_bank.docx"
        )
    abort(400)


@app.route('/questions/<int:question_id>/delete', methods=['POST'])
@login_required
def student_delete_question(question_id):
    is_admin = (session.get('user_role') == 'admin')
    ok = db.delete_question(question_id, user_id=session['user_id'], is_admin=is_admin)
    flash("Question removed." if ok else "Could not remove question.", "success" if ok else "danger")
    return redirect(request.referrer or url_for('student_question_bank'))


@app.route('/analytics')
@login_required
def student_analytics():
    user_id = session['user_id']
    stats = db.get_stats(user_id)
    analytics = db.get_student_analytics(user_id)
    return render_template('analytics.html', stats=stats, analytics=analytics)


@app.route('/feedback', methods=['GET', 'POST'])
@login_required
def student_feedback():
    if request.method == 'POST':
        category = request.form.get('category', 'feedback')
        if category not in ('feedback', 'complaint', 'bug', 'feature'):
            category = 'feedback'
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()
        rating = _safe_int(request.form.get('rating', 5), default=5, min_v=1, max_v=5)

        if not subject or not message:
            flash("Please provide both a subject and message.", "danger")
        else:
            db.save_feedback(session['user_id'], category, subject, message, rating)
            flash("Thank you! Your feedback has been submitted.", "success")
            return redirect(url_for('student_feedback'))

    my_feedback = db.get_feedback_by_user(session['user_id'])
    return render_template('feedback.html', feedback_list=my_feedback)


# ----------------- Admin Panel Routes -----------------
@app.route('/admin')
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    stats = db.get_stats()
    students = db.get_all_students()[:5]
    recent_docs = db.get_all_documents()[:5]
    activities = db.get_recent_activities(limit=8)
    reports = db.get_admin_reports_data()
    return render_template(
        'admin_dashboard.html',
        stats=stats,
        students=students,
        recent_notes=recent_docs,
        activities=activities,
        monthly_data=reports['monthly']
    )


@app.route('/admin/students')
@admin_required
def admin_students():
    search = request.args.get('search', '')
    students = db.get_all_students(search=search)
    return render_template('admin_students.html', students=students, search=search)


@app.route('/admin/students/<int:student_id>/toggle-status', methods=['POST'])
@admin_required
def admin_toggle_student(student_id):
    new_status = db.toggle_student_status(student_id)
    if new_status is None:
        flash("Student not found.", "danger")
    else:
        state_label = "activated" if new_status else "deactivated"
        flash(f"Student account {state_label} successfully.", "success")
    return redirect(url_for('admin_students'))


@app.route('/admin/students/<int:student_id>/delete', methods=['POST'])
@admin_required
def admin_delete_student(student_id):
    success = db.delete_user(student_id)
    flash(
        "Student account and associated records removed successfully." if success else "Could not delete student.",
        "success" if success else "danger"
    )
    return redirect(url_for('admin_students'))


@app.route('/admin/documents')
@app.route('/admin/notes')
@admin_required
def admin_notes():
    search = request.args.get('search', '')
    file_type = request.args.get('file_type', '')
    docs = db.get_all_documents(search=search, file_type=file_type)
    return render_template('admin_notes.html', notes=docs, search=search, file_type=file_type)


@app.route('/admin/questions')
@admin_required
def admin_questions():
    q_type = request.args.get('type', '')
    difficulty = request.args.get('difficulty', '')
    search = request.args.get('search', '')
    questions = db.get_questions_filtered(q_type=q_type, difficulty=difficulty, search=search)
    duplicate_count = sum(1 for q in questions if q.get('is_duplicate'))
    return render_template(
        'admin_questions.html',
        questions=questions,
        filters={'type': q_type, 'difficulty': difficulty, 'search': search},
        duplicate_count=duplicate_count
    )


@app.route('/admin/questions/<int:question_id>/delete', methods=['POST'])
@admin_required
def admin_delete_question(question_id):
    ok = db.delete_question(question_id, is_admin=True)
    flash("Question deleted." if ok else "Could not delete question.", "success" if ok else "danger")
    return redirect(request.referrer or url_for('admin_questions'))


@app.route('/admin/questions/delete-duplicates', methods=['POST'])
@admin_required
def admin_delete_duplicates():
    removed = db.delete_duplicate_questions()
    flash(f"Removed {removed} duplicate question(s).", "success" if removed > 0 else "info")
    return redirect(request.referrer or url_for('admin_questions'))


@app.route('/admin/question-bank')
@admin_required
def admin_question_bank():
    q_type = request.args.get('type', '')
    difficulty = request.args.get('difficulty', '')
    search = request.args.get('search', '')
    questions = db.get_questions_filtered(q_type=q_type, difficulty=difficulty, search=search)
    return render_template(
        'admin_question_bank.html',
        questions=questions,
        filters={'type': q_type, 'difficulty': difficulty, 'search': search}
    )


@app.route('/admin/question-bank/export/<fmt>')
@admin_required
def admin_export_question_bank(fmt):
    q_type = request.args.get('type', '')
    difficulty = request.args.get('difficulty', '')
    search = request.args.get('search', '')
    questions = db.get_questions_filtered(q_type=q_type, difficulty=difficulty, search=search)
    website_name = db.get_setting('website_name', Config.APP_NAME)

    if fmt == 'pdf':
        buf = export_utils.generate_questions_pdf("Admin Master Question Bank", questions, website_name=website_name)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name="master_question_bank.pdf")
    elif fmt == 'docx':
        buf = export_utils.generate_questions_docx("Admin Master Question Bank", questions, website_name=website_name)
        return send_file(
            buf,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            as_attachment=True,
            download_name="master_question_bank.docx"
        )
    abort(400)


@app.route('/admin/reports')
@admin_required
def admin_reports():
    stats = db.get_stats()
    reports = db.get_admin_reports_data()
    return render_template('admin_reports.html', stats=stats, reports=reports)


@app.route('/admin/reports/download-pdf')
@admin_required
def admin_download_report_pdf():
    stats = db.get_stats()
    reports = db.get_admin_reports_data()
    website_name = db.get_setting('website_name', Config.APP_NAME)
    buf = export_utils.generate_admin_report_pdf(stats, reports, website_name=website_name)
    return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name="admin_analytics_report.pdf")


@app.route('/admin/feedback')
@admin_required
def admin_feedback():
    category = request.args.get('category', '')
    status = request.args.get('status', '')
    items = db.get_all_feedback(category=category, status=status)
    return render_template('admin_feedback.html', items=items, filters={'category': category, 'status': status})


@app.route('/admin/feedback/<int:feedback_id>/update', methods=['POST'])
@admin_required
def admin_update_feedback(feedback_id):
    status = request.form.get('status', 'reviewed')
    if status not in ('pending', 'reviewed', 'resolved'):
        status = 'reviewed'
    admin_reply = request.form.get('admin_reply', '')
    db.update_feedback_status(feedback_id, status, admin_reply)
    flash("Feedback status and reply updated.", "success")
    return redirect(url_for('admin_feedback'))


@app.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def admin_settings():
    admin_user = db.get_user_by_id(session['user_id'])
    if request.method == 'POST':
        action = request.form.get('action', '')
        if action == 'website':
            new_site_name = request.form.get('website_name', '').strip()
            if new_site_name:
                db.set_setting('website_name', new_site_name)
                flash("Website name updated successfully.", "success")
            else:
                flash("Website name cannot be empty.", "danger")
        elif action == 'profile':
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            college = request.form.get('college', '').strip()
            if not name or not email:
                flash("Name and email are required.", "danger")
            else:
                ok, err = db.update_user_profile(session['user_id'], name, email, college)
                if ok:
                    session['user_name'] = name
                    session['user_email'] = email.lower()
                    flash("Admin profile updated.", "success")
                else:
                    flash(err, "danger")
        elif action == 'password':
            current_pw = request.form.get('current_password', '')
            new_pw = request.form.get('new_password', '')
            confirm_pw = request.form.get('confirm_password', '')
            if not check_password_hash(admin_user['password_hash'], current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                db.update_user_password(session['user_id'], new_pw)
                flash("Password changed successfully.", "success")
        return redirect(url_for('admin_settings'))

    website_name = db.get_setting('website_name', Config.APP_NAME)
    return render_template('admin_settings.html', admin_user=admin_user, current_website_name=website_name)


# ----------------- Error Handlers -----------------
@app.errorhandler(404)
def page_not_found(e):
    return render_template(
        'base.html',
        custom_body='<div class="container py-5 text-center"><h2>404 - Page Not Found</h2><p class="text-muted">The requested page does not exist.</p><a href="/" class="btn btn-primary mt-3">Return to Home</a></div>'
    ), 404


@app.errorhandler(403)
def forbidden(e):
    return render_template(
        'base.html',
        custom_body='<div class="container py-5 text-center"><h2>403 - Access Forbidden</h2><p class="text-muted">You do not have permission to view this resource.</p><a href="/" class="btn btn-primary mt-3">Return to Home</a></div>'
    ), 403


if __name__ == '__main__':
    print("=" * 60)
    print(f"{Config.APP_NAME} - MySQL ({Config.MYSQL_DATABASE})")
    print("Default Admin Login: admin@autoquestiongen.com / admin123 (or 'admin')")
    print("Server running at: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='127.0.0.1', port=5000)
