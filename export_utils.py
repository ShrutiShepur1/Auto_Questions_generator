import io
from datetime import datetime
from fpdf import FPDF
from docx import Document
from docx.shared import Pt, RGBColor


def _safe_pdf_text(text):
    """Sanitize text for FPDF core Latin-1 fonts so exports never fail on special Unicode symbols."""
    if text is None:
        return ""
    replacements = {
        '\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"',
        '\u2013': '-', '\u2014': '--', '\u2022': '*', '\u2026': '...',
        '\u00a0': ' ', '\u2192': '->', '\u2713': '[ok]',
    }
    s = str(text)
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode('latin-1', 'replace').decode('latin-1')


class _StyledPDF(FPDF):
    def __init__(self, header_title="Auto Question Generator"):
        super().__init__()
        self.header_title = _safe_pdf_text(header_title)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(79, 70, 229)
        self.cell(0, 8, self.header_title, border=0, align="L", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(220, 224, 235)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')} | Page {self.page_no()}", align="C")


def generate_questions_pdf(title, questions, summary_text="", website_name="Auto Question Generator"):
    """Generates a cleanly formatted PDF containing summary (optional), questions, and answer key."""
    pdf = _StyledPDF(header_title=website_name)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(15, 23, 42)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 8, _safe_pdf_text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(pdf.epw, 6, f"Total Questions: {len(questions)}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    if summary_text:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(79, 70, 229)
        pdf.cell(pdf.epw, 7, "Study Summary", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(30, 41, 59)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5.5, _safe_pdf_text(summary_text), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

    # Questions Section
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(pdf.epw, 8, "Generated Questions", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    type_labels = {'mcq': 'MCQ', 'true_false': 'True/False', 'short_answer': 'Short Answer'}

    for idx, q in enumerate(questions, start=1):
        qtype = type_labels.get(q.get('question_type'), q.get('question_type', '').upper())
        diff = (q.get('difficulty') or 'medium').capitalize()

        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(15, 23, 42)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6, _safe_pdf_text(f"Q{idx}. [{qtype} | {diff}] {q.get('question_text', '')}"), new_x="LMARGIN", new_y="NEXT")

        options = q.get('options') or []
        if options:
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(51, 65, 85)
            for opt in options:
                pdf.set_x(pdf.l_margin + 6)
                pdf.multi_cell(pdf.epw - 6, 5.5, _safe_pdf_text(str(opt)), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # Answer Key Page
    if questions:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(5, 150, 105)
        pdf.cell(pdf.epw, 8, "Answer Key & Explanations", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

        for idx, q in enumerate(questions, start=1):
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(15, 23, 42)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5.5, _safe_pdf_text(f"Q{idx} Answer: {q.get('correct_answer', '')}"), new_x="LMARGIN", new_y="NEXT")
            if q.get('explanation'):
                pdf.set_font("Helvetica", "I", 9.5)
                pdf.set_text_color(100, 116, 139)
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(pdf.epw, 5, _safe_pdf_text(f"Explanation: {q.get('explanation')}"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)

    output = io.BytesIO(pdf.output())
    output.seek(0)
    return output


def generate_questions_docx(title, questions, summary_text="", website_name="Auto Question Generator"):
    """Generates a structured Word (.docx) document with summary, questions, and answer key."""
    doc = Document()

    header_p = doc.add_paragraph()
    run_h = header_p.add_run(website_name)
    run_h.bold = True
    run_h.font.size = Pt(11)
    run_h.font.color.rgb = RGBColor(79, 70, 229)

    doc.add_heading(title, level=1)
    doc.add_paragraph(f"Total Questions: {len(questions)} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    if summary_text:
        doc.add_heading("Study Summary", level=2)
        doc.add_paragraph(summary_text)

    doc.add_heading("Generated Questions", level=2)
    type_labels = {'mcq': 'MCQ', 'true_false': 'True/False', 'short_answer': 'Short Answer'}

    for idx, q in enumerate(questions, start=1):
        qtype = type_labels.get(q.get('question_type'), q.get('question_type', '').upper())
        diff = (q.get('difficulty') or 'medium').capitalize()
        p = doc.add_paragraph()
        r = p.add_run(f"Q{idx}. [{qtype} | {diff}] {q.get('question_text', '')}")
        r.bold = True

        for opt in (q.get('options') or []):
            opt_p = doc.add_paragraph(str(opt))
            opt_p.paragraph_format.left_indent = Pt(20)
            opt_p.paragraph_format.space_after = Pt(2)

    if questions:
        doc.add_page_break()
        doc.add_heading("Answer Key & Explanations", level=2)
        for idx, q in enumerate(questions, start=1):
            p = doc.add_paragraph()
            r = p.add_run(f"Q{idx}. Answer: ")
            r.bold = True
            p.add_run(str(q.get('correct_answer', '')))
            if q.get('explanation'):
                exp_p = doc.add_paragraph(f"Explanation: {q.get('explanation')}")
                exp_p.paragraph_format.left_indent = Pt(14)

    output = io.BytesIO()
    doc.save(output)
    output.seek(0)
    return output


def generate_admin_report_pdf(stats, reports_data, website_name="Auto Question Generator"):
    """Generates the Admin Analytics & Usage PDF Report."""
    pdf = _StyledPDF(header_title=f"{website_name} - Admin Analytics Report")
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 10, "Platform Usage & Question Generation Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, f"Report Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Summary Metrics
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(79, 70, 229)
    pdf.cell(0, 8, "1. Overview Metrics", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(30, 41, 59)
    metrics = [
        ("Total Registered Students", stats.get('total_students', 0)),
        ("Students Who Generated Questions", reports_data.get('active_generators', 0)),
        ("Total Uploaded Documents", stats.get('total_documents', 0)),
        ("PDF Uploads / TXT Uploads", f"{stats.get('total_pdfs', 0)} PDF / {stats.get('total_txts', 0)} TXT"),
        ("Total Generated Questions", stats.get('total_questions', 0)),
        ("Total Quizzes Completed", stats.get('total_quizzes', 0)),
    ]
    for label, val in metrics:
        pdf.cell(95, 7, _safe_pdf_text(label), border=1)
        pdf.cell(0, 7, _safe_pdf_text(str(val)), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Questions by Type
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(79, 70, 229)
    pdf.cell(0, 8, "2. Questions by Type", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    type_map = {'mcq': 'Multiple Choice (MCQ)', 'true_false': 'True / False', 'short_answer': 'Short Answer'}
    for row in reports_data.get('by_type', []):
        t_name = type_map.get(row['question_type'], row['question_type'])
        pdf.cell(95, 7, _safe_pdf_text(t_name), border=1)
        pdf.cell(0, 7, str(row['cnt']), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Monthly Breakdown
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(79, 70, 229)
    pdf.cell(0, 8, "3. Monthly Question Generation", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    if reports_data.get('monthly'):
        for m in reports_data['monthly']:
            pdf.cell(95, 7, _safe_pdf_text(m['label']), border=1)
            pdf.cell(0, 7, f"{m['cnt']} Questions", border=1, new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 7, "No monthly data recorded yet.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Top Students
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(79, 70, 229)
    pdf.cell(0, 8, "4. Top Active Students", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(65, 7, "Student Name", border=1)
    pdf.cell(65, 7, "Email", border=1)
    pdf.cell(30, 7, "Documents", border=1)
    pdf.cell(0, 7, "Questions", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for s in reports_data.get('top_students', []):
        pdf.cell(65, 7, _safe_pdf_text(s['name'][:28]), border=1)
        pdf.cell(65, 7, _safe_pdf_text(s['email'][:30]), border=1)
        pdf.cell(30, 7, str(s['docs_count']), border=1)
        pdf.cell(0, 7, str(s['questions_count']), border=1, new_x="LMARGIN", new_y="NEXT")

    output = io.BytesIO(pdf.output())
    output.seek(0)
    return output
