import os
import unittest
import json
import uuid
from app import app
import database as db

class StudyAssistantTestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def test_01_homepage(self):
        """Test public homepage loads successfully in English"""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'AI Study Assistant', response.data)
        self.assertIn(b'Student Registration', response.data)

    def test_02_admin_login(self):
        """Test default admin login credentials"""
        response = self.client.post('/login', data={
            'email': 'admin',
            'password': 'admin123',
            'role': 'admin'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'College Administrator', response.data)
        self.assertIn(b'Administrator Dashboard', response.data)

    def test_03_student_registration_and_flow(self):
        """Test full student lifecycle: register, login, add notes, quiz, history"""
        uid = uuid.uuid4().hex[:6]
        test_email = f"student_{uid}@college.edu"
        
        # 1. Register student
        reg_response = self.client.post('/register', data={
            'name': f'Student {uid}',
            'email': test_email,
            'college': 'Institute of Engineering & Technology',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(reg_response.status_code, 200)
        self.assertIn(b'Registration successful', reg_response.data)

        # 2. Login as student
        login_response = self.client.post('/login', data={
            'email': test_email,
            'password': 'password123',
            'role': 'student'
        }, follow_redirects=True)
        self.assertEqual(login_response.status_code, 200)
        self.assertIn(f'Student {uid}'.encode(), login_response.data)

        # 3. Create Note with Text Input and AI Processing
        sample_study_text = (
            "Cloud Computing is the on-demand delivery of IT resources over the Internet with pay-as-you-go pricing. "
            "Instead of buying, owning, and maintaining physical data centers and servers, users can access technology services, "
            "such as computing power, storage, and databases, on an as-needed basis from a cloud provider like Amazon Web Services or Microsoft Azure. "
            "The primary deployment models include Public Cloud, Private Cloud, and Hybrid Cloud. "
            "The essential characteristics of cloud computing are on-demand self-service, broad network access, resource pooling, rapid elasticity, and measured service. "
            "The key advantage of cloud computing is significant cost reduction and high scalability."
        )

        note_response = self.client.post('/notes/new', data={
            'title': 'Cloud Computing Essentials',
            'input_type': 'text',
            'notes_text': sample_study_text,
            'summary_length': 'medium',
            'num_mcqs': 5,
            'num_qa': 3
        }, follow_redirects=True)
        self.assertEqual(note_response.status_code, 200)
        self.assertIn(b'Cloud Computing Essentials', note_response.data)
        self.assertIn(b'AI Notes Summary', note_response.data)
        self.assertIn(b'Multiple Choice Questions', note_response.data)

        # 4. Check Note in Database and fetch its ID
        student_user = db.get_user_by_email_or_username(test_email)
        notes = db.get_notes_by_user(student_user['id'])
        self.assertTrue(len(notes) > 0)
        note_id = notes[0]['id']

        # 5. Check MCQs generated
        questions = db.get_questions_by_note(note_id)
        self.assertTrue(len(questions) > 0)
        mcqs = [q for q in questions if q['question_type'] == 'mcq']
        self.assertTrue(len(mcqs) > 0)

        # 6. Test Interactive Quiz Submission
        first_q = mcqs[0]
        quiz_submit_payload = {
            str(first_q['id']): first_q['correct_answer']
        }
        quiz_response = self.client.post(
            f'/notes/{note_id}/submit-quiz',
            data=json.dumps(quiz_submit_payload),
            content_type='application/json'
        )
        self.assertEqual(quiz_response.status_code, 200)
        quiz_data = json.loads(quiz_response.data)
        self.assertGreaterEqual(quiz_data['score'], 1)

        # 7. Check History Page
        history_response = self.client.get('/history')
        self.assertEqual(history_response.status_code, 200)
        self.assertIn(b'Cloud Computing Essentials', history_response.data)

    def test_04_admin_dashboard_and_management(self):
        """Test admin can view students, notes, questions in English"""
        self.client.post('/login', data={'email': 'admin', 'password': 'admin123', 'role': 'admin'})

        # Admin students view
        resp = self.client.get('/admin/students')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Registered Students', resp.data)

        # Admin notes view
        resp = self.client.get('/admin/notes')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'All Uploaded Notes', resp.data)

        # Admin questions view
        resp = self.client.get('/admin/questions')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'AI-Generated Study Questions', resp.data)

if __name__ == '__main__':
    unittest.main()
