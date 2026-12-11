import io
import json
import uuid
import unittest
from unittest.mock import patch
from fpdf import FPDF

from app import app
from config import Config
import database as db
import ai_engine


def _build_pdf_bytes(pages_text):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    for page_txt in pages_text:
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(0, 6, page_txt)
    return io.BytesIO(pdf.output())


class AutoQuestionGeneratorTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def _register_and_login_student(self):
        uid = uuid.uuid4().hex[:6]
        email = f"student_{uid}@college.edu"
        self.client.post('/register', data={
            'name': f'Student {uid}',
            'email': email,
            'college': 'Computer Engineering',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.client.post('/login', data={
            'email': email,
            'password': 'password123',
            'role': 'student'
        }, follow_redirects=True)
        return email, f'Student {uid}'

    def test_01_branding_and_homepage(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Auto Question Generator', res.data)

    def test_02_txt_upload_analysis_and_mysql_records(self):
        email, _ = self._register_and_login_student()
        txt_content = (
            "Operating System is system software that manages computer hardware and software resources. "
            "Process scheduling allows the CPU to switch efficiently among multiple processes. "
            "Virtual memory is a memory management capability that uses disk space to extend RAM. "
            "Deadlock occurs when two or more processes wait indefinitely for resources held by each other. "
            "Paging divides physical memory into fixed-size frames and logical memory into pages. "
            "Semaphore is a synchronization primitive used to avoid race conditions in concurrent systems."
        ).encode('utf-8')

        # Smart Content Analysis via /api/analyze
        ana_res = self.client.post('/api/analyze', data={
            'pdf_file': (io.BytesIO(txt_content), 'os_notes.txt')
        }, content_type='multipart/form-data')
        self.assertEqual(ana_res.status_code, 200)
        ana_json = json.loads(ana_res.data)
        self.assertTrue(ana_json['analysis']['is_valid'])
        self.assertGreater(ana_json['analysis']['word_count'], 40)
        self.assertGreater(ana_json['analysis']['estimated_questions'], 0)

        # Upload & Generate MCQ, True/False, Short Answer
        up_res = self.client.post('/upload', data={
            'title': 'OS Core Concepts TXT',
            'input_type': 'file',
            'pdf_file': (io.BytesIO(txt_content), 'os_notes.txt'),
            'difficulty': 'hard',
            'summary_length': 'medium',
            'num_mcqs': 3,
            'num_tf': 2,
            'num_short': 2
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(up_res.status_code, 200)
        self.assertIn(b'OS Core Concepts TXT', up_res.data)

        # Verify MySQL tables
        user = db.get_user_by_email_or_username(email)
        docs = db.get_documents_by_user(user['id'])
        self.assertEqual(len(docs), 1)
        doc_id = docs[0]['id']
        self.assertEqual(docs[0]['file_type'], 'txt')

        history = db.get_generation_history_by_user(user['id'])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['difficulty'], 'hard')

        questions = db.get_questions_by_document(doc_id)
        self.assertGreater(len(questions), 0)
        q_types = {q['question_type'] for q in questions}
        self.assertTrue('mcq' in q_types or 'true_false' in q_types)

        # Verify PDF & DOCX exports
        pdf_res = self.client.get(f'/documents/{doc_id}/export/pdf')
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.data.startswith(b'%PDF'))

        docx_res = self.client.get(f'/documents/{doc_id}/export/docx')
        self.assertEqual(docx_res.status_code, 200)
        self.assertTrue(docx_res.data.startswith(b'PK'))

        # Verify Quiz (MCQ + True/False), Question Bank, Analytics, Feedback
        quiz_qs = [q for q in questions if q['question_type'] in ('mcq', 'true_false')]
        if quiz_qs:
            answers = {str(q['id']): q['correct_answer'] for q in quiz_qs}
            q_res = self.client.post(
                f'/documents/{doc_id}/submit-quiz',
                data=json.dumps({'answers': answers, 'time_taken_sec': 25}),
                content_type='application/json'
            )
            self.assertEqual(q_res.status_code, 200)
            q_data = json.loads(q_res.data)
            self.assertEqual(q_data['score'], len(quiz_qs))

        self.assertEqual(self.client.get('/question-bank').status_code, 200)
        self.assertEqual(self.client.get('/analytics').status_code, 200)

        fb_res = self.client.post('/feedback', data={
            'category': 'feedback',
            'rating': '5',
            'subject': 'Great Generator',
            'message': 'Works smoothly with MySQL!'
        }, follow_redirects=True)
        self.assertEqual(fb_res.status_code, 200)
        self.assertIn(b'Great Generator', fb_res.data)

    def test_03_large_pdf_and_question_limits(self):
        self._register_and_login_student()

        # Build a 10-page PDF
        paragraph = (
            "Artificial Intelligence is the simulation of human intelligence in machines. "
            "Machine Learning enables algorithms to learn patterns directly from training datasets. "
            "Neural Networks consist of interconnected layers of nodes inspired by biological neurons. "
            "Supervised Learning relies on labeled input-output pairs to train predictive models. "
            "Reinforcement Learning optimizes sequential decisions using rewards and penalties. "
        )
        pages = [f"Page {i+1}. " + (paragraph * 3) for i in range(10)]
        large_pdf = _build_pdf_bytes(pages)

        # Request oversized question counts to verify clamping limits
        res = self.client.post('/upload', data={
            'title': 'Large AI Textbook PDF',
            'input_type': 'file',
            'pdf_file': (large_pdf, 'large_ai_notes.pdf'),
            'difficulty': 'mixed',
            'num_mcqs': 99,
            'num_tf': 99,
            'num_short': 99
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Large AI Textbook PDF', res.data)

        # Verify generated count respects Config.MAX_TOTAL_QUESTIONS
        all_qs = ai_engine.generate_all_questions(" ".join(pages), num_mcqs=99, num_tf=99, num_short=99, difficulty='mixed')
        self.assertLessEqual(len(all_qs), Config.MAX_TOTAL_QUESTIONS)

    def test_04_empty_pdf_and_api_failure_fallback(self):
        self._register_and_login_student()

        # Empty PDF (blank page with no text)
        blank_pdf = _build_pdf_bytes([""])
        res = self.client.post('/api/analyze', data={
            'pdf_file': (blank_pdf, 'empty.pdf')
        }, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 400)
        self.assertIn(b'empty', res.data.lower())

        # Corrupted PDF bytes
        corrupt_res = self.client.post('/upload', data={
            'input_type': 'file',
            'pdf_file': (io.BytesIO(b'not-a-valid-pdf'), 'broken.pdf')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(corrupt_res.status_code, 200)
        self.assertIn(b'Could not extract readable text', corrupt_res.data)

        # Simulated HuggingFace API failure fallback
        with patch.object(Config, 'HUGGINGFACE_API_KEY', 'fake_test_key'), \
             patch('ai_engine.requests.post', side_effect=ConnectionError("API Down")):
            summary, takeaways, engine = ai_engine.generate_notes_summary(
                "Cloud Computing delivers scalable IT infrastructure over the Internet. "
                "Virtualization abstracts physical hardware into virtual machines. "
                "Containers package applications and dependencies into lightweight units."
            )
            self.assertEqual(engine, 'local_nlp')
            self.assertTrue(len(summary) > 10)

    def test_05_duplicate_prevention(self):
        sample = (
            "Database Normalization reduces data redundancy in relational tables. "
            "Primary Key uniquely identifies each record in a database table. "
            "Foreign Key establishes referential integrity between two tables. "
            "SQL is the standard query language for relational database systems."
        )
        first_batch = ai_engine.generate_all_questions(sample, num_mcqs=2, num_tf=2, num_short=2, difficulty='medium')
        existing_hashes = {db.normalize_question_hash(q['question_text']) for q in first_batch}
        second_batch = ai_engine.generate_all_questions(
            sample, num_mcqs=2, num_tf=2, num_short=2, difficulty='medium', existing_hashes=existing_hashes
        )
        second_hashes = {db.normalize_question_hash(q['question_text']) for q in second_batch}
        self.assertTrue(existing_hashes.isdisjoint(second_hashes))

    def test_06_admin_all_8_sections(self):
        # Create a student to manage
        student_email, _ = self._register_and_login_student()
        student = db.get_user_by_email_or_username(student_email)
        self.client.get('/logout')

        # Login as Admin
        login_res = self.client.post('/login', data={
            'email': 'admin',
            'password': 'admin123',
            'role': 'admin'
        }, follow_redirects=True)
        self.assertEqual(login_res.status_code, 200)
        self.assertIn(b'Administrator Dashboard', login_res.data)

        # 1. Dashboard & 2. Student Management (search + toggle deactivate/activate)
        self.assertEqual(self.client.get('/admin/dashboard').status_code, 200)
        self.assertEqual(self.client.get(f'/admin/students?search={student_email}').status_code, 200)

        # Deactivate student -> verify student cannot log in -> reactivate
        self.client.post(f"/admin/students/{student['id']}/toggle-status")
        self.client.get('/logout')
        blocked_login = self.client.post('/login', data={
            'email': student_email, 'password': 'password123', 'role': 'student'
        }, follow_redirects=True)
        self.assertIn(b'deactivated', blocked_login.data)

        self.client.post('/login', data={'email': 'admin', 'password': 'admin123', 'role': 'admin'})
        self.client.post(f"/admin/students/{student['id']}/toggle-status")

        # 3. Document Management, 4. Question Management, 5. Question Bank
        self.assertEqual(self.client.get('/admin/documents').status_code, 200)
        self.assertEqual(self.client.get('/admin/questions?type=mcq&difficulty=hard').status_code, 200)
        self.assertEqual(self.client.get('/admin/question-bank').status_code, 200)

        # 6. Reports & Analytics + PDF Report Download
        self.assertEqual(self.client.get('/admin/reports').status_code, 200)
        rep_pdf = self.client.get('/admin/reports/download-pdf')
        self.assertEqual(rep_pdf.status_code, 200)
        self.assertTrue(rep_pdf.data.startswith(b'%PDF'))

        # 7. Feedback & 8. Settings
        self.assertEqual(self.client.get('/admin/feedback').status_code, 200)
        self.assertEqual(self.client.get('/admin/settings').status_code, 200)


if __name__ == '__main__':
    unittest.main(verbosity=2)
