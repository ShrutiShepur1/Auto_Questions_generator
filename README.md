# AI Study Assistant – Notes Summarizer & Question Generator
🎓 **Academic College Project (Mini / Major Project)**

---

## 📌 1. Project Overview

**AI Study Assistant** is an intelligent web-based learning and revision platform designed for college students and educators. 
The application allows students to upload lengthy textbook chapters or syllabus documents in **PDF or plain text format** and automatically generates:
1. **Extractive Notes Summaries** with bulleted key takeaways and word reduction analytics.
2. **Multiple-Choice Questions (MCQs)** with 4 plausible choices, correct answers, and contextual explanations.
3. **Conceptual Questions & Answers (Q&A)** for exam revision.
4. **Interactive Practice Quizzes** with instant automated scoring, grade indicators, and color-coded feedback.

The system features two secure, role-based panels:
- **Student Panel:** Register, upload PDF notes, view summaries, take quizzes, and track study history.
- **Admin Panel:** Monitor student registrations, inspect uploaded documents, review generated questions, and manage user accounts.

---

## 🚀 2. Key Modules & Features

### 🧑‍🎓 Student Panel
- **Registration & Authentication:** Secure registration and password hashing using `werkzeug.security`.
- **Student Dashboard:** Real-time statistics including total notes analyzed, questions generated, quizzes taken, and average score.
- **PDF Upload & Text Input:** Support for `.pdf` and `.txt` files up to 16 MB with automatic text extraction, as well as direct text entry (includes a one-click *Load Demo Sample* button for demonstrations).
- **AI Notes Summary:** Customizable summary length (Short, Medium, Detailed), key concept takeaways, and original vs. summary word count reduction percentage.
- **AI Question Generator:** Auto-generates 4-option MCQs with smart distractors and conceptual Q&As.
- **Interactive Quiz Mode:** In-browser quiz taking with immediate grading, score percentage, colored right/wrong option indicators, and explanatory feedback.
- **Personal History:** Comprehensive archive of past summaries and quiz scores.
- **Export Tools:** One-click clipboard copy and print/save to PDF functionality.

### 🛡️ Admin Panel
- **Administrative Login:** Dedicated credentials for college instructors/administrators.
- **Admin Dashboard:** Platform-wide metrics showing total students, uploaded notes, questions generated, and completed quizzes.
- **Student Management:** View student details (name, email, college/department, registration date) with cascade delete capabilities.
- **Notes Management:** Browse all student-submitted study notes and generated summaries.
- **Questions Management:** Inspect all generated MCQs and conceptual Q&As with quick type filtering.

---

## 🛠️ 3. Technology Stack

| Component | Technology | Description |
|---|---|---|
| **Backend** | Python Flask (v3.1) | Application routing, authentication, and business logic |
| **Frontend** | HTML5, CSS3, JavaScript | Clean, responsive interface using DOM and Fetch API |
| **Styling** | Bootstrap 5 + FontAwesome 6 | Professional UI cards, status badges, and typography |
| **Database** | SQLite3 (`study_assistant.db`) | Relational database with Foreign Key cascade support |
| **PDF Extraction** | PyPDF2 / pypdf | Robust multi-page PDF text parsing |
| **AI / NLP Engine**| Python NLP + Hugging Face API | Intelligent extractive sentence ranking and distractor generation |

---

## 📂 4. Project File Structure

```
ZMyproject/
│
├── app.py                  # Main Flask application and URL routing
├── database.py             # SQLite database schema, tables, and helper queries
├── ai_engine.py            # AI summarization and question generator algorithms
├── config.py               # Global application configuration
├── requirements.txt        # Python dependency specifications
├── test_project.py         # Automated unit test suite
├── README.md               # Complete project documentation and viva guide
│
├── static/
│   ├── css/
│   │   └── style.css       # Custom modern CSS styles
│   ├── js/
│   │   └── main.js        # Interactive quiz grading and clipboard scripts
│   └── uploads/            # Storage folder for uploaded PDF files
│
└── templates/
    ├── base.html           # Master layout with responsive navbar and footer
    ├── index.html          # Public landing homepage
    ├── login.html          # Student & Admin login page
    ├── register.html       # Student registration page
    ├── dashboard.html      # Student dashboard with analytics cards
    ├── new_note.html       # Note input and PDF upload interface
    ├── note_detail.html    # Summary viewer, key takeaways, and question cards
    ├── quiz.html           # Interactive self-assessment practice quiz
    ├── history.html        # Historical notes and quiz score records
    ├── admin_dashboard.html# Administrator metrics and overview
    ├── admin_students.html # Student management table with delete action
    ├── admin_notes.html    # Uploaded notes management
    └── admin_questions.html# AI-generated questions filter table
```

---

## ⚡ 5. Step-by-Step Setup & Execution

### Step 1: Install Dependencies
Open your terminal or command prompt in the project root directory and run:
```bash
pip install -r requirements.txt
```

### Step 2: Start the Application
```bash
python app.py
```

### Step 3: Access the Website
Open your browser and navigate to:
👉 **`http://127.0.0.1:5000`**

---

## 🔑 6. Default Login Credentials

| Role | Username / Email | Password |
|---|---|---|
| **Administrator** | `admin` *(or `admin@studyassistant.com`)* | `admin123` |
| **Student** | Register a new account or use any registered email | *(User-created password)* |

> 💡 **Note:** The default Administrator account is automatically seeded into the SQLite database upon the first application startup.

---

## 🧪 7. Running Unit Tests

To verify that all components, database relations, and AI endpoints operate correctly:
```bash
python test_project.py
```
*All tests run and pass within ~1.5 seconds.*

---

## 🎓 8. College Project Viva / Oral Exam Questions & Answers

### Q1: How is text extracted from uploaded PDF documents?
**Answer:** The application utilizes the `pypdf` / `PyPDF2` library. When a PDF file is uploaded, the backend instantiates a `PdfReader` object, iterates across all pages, calls `extract_text()`, and cleans any anomalous whitespace or non-printable characters.

### Q2: What NLP technique is used for text summarization?
**Answer:** The system uses **Extractive Summarization**:
1. The text is tokenized into individual sentences and words.
2. English stopwords (e.g., *the, is, and, which*) are filtered out.
3. Frequency distributions and normalized TF-IDF term weights are computed for remaining content words.
4. Sentences receive scores based on term significance, position weights (introductory/concluding sentences receive boosts), and academic importance indicator keywords (*defined, primary, principle, function*).
5. The highest-scoring sentences are sorted chronologically to maintain logical flow.

### Q3: How are Multiple-Choice Questions (MCQs) and distractors generated?
**Answer:** The NLP engine scans factual declarative sentences containing key technical terms and noun phrases. The target term is masked with a blank (`_______`) to form the question prompt. Plausible distractors are drawn from other high-frequency domain keywords in the document, shuffled into 4 choices (A, B, C, D), and paired with the source sentence as the explanation.

### Q4: Does the project require an active internet connection to run?
**Answer:** No. The project is designed with a **zero-failure offline mode** that uses an internal NLP engine, ensuring 100% reliable execution during college lab evaluations without external API rate limits. Additionally, it supports cloud models via the Hugging Face Inference API when an API key is provided in the configuration.

---
**Academic Project &bull; Built with Python Flask, SQLite, PyPDF2 & AI NLP**
