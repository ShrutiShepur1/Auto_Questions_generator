// Auto Question Generator - Main JavaScript

document.addEventListener('DOMContentLoaded', () => {
    // 1. Mobile Sidebar Toggle
    const sidebarToggle = document.getElementById('sidebarToggle');
    const appSidebar = document.getElementById('appSidebar');
    if (sidebarToggle && appSidebar) {
        sidebarToggle.addEventListener('click', () => {
            appSidebar.classList.toggle('show');
        });
    }

    // 2. Toggle between Direct Text Input and PDF/TXT Upload
    const inputTypeRadios = document.querySelectorAll('input[name="input_type"]');
    const fileSection = document.getElementById('file-upload-section');
    const textSection = document.getElementById('text-input-section');

    if (inputTypeRadios.length > 0 && fileSection && textSection) {
        inputTypeRadios.forEach(radio => {
            radio.addEventListener('change', (e) => {
                if (e.target.value === 'file') {
                    fileSection.style.display = 'block';
                    textSection.style.display = 'none';
                } else {
                    fileSection.style.display = 'none';
                    textSection.style.display = 'block';
                }
            });
        });
    }

    // 3. Live Word Count & Estimated Questions for Textarea
    const notesTextarea = document.getElementById('notes_text');
    const wordCounter = document.getElementById('word-count-display');

    if (notesTextarea && wordCounter) {
        const updateCount = () => {
            const text = notesTextarea.value.trim();
            const words = text ? text.split(/\s+/).length : 0;
            const chars = text.length;
            const sents = text ? text.split(/[.!?]+/).filter(s => s.trim().split(/\s+/).length >= 4).length : 0;
            const est = words >= 15 && sents > 0 ? Math.min(45, Math.max(3, sents + Math.floor(words / 120))) : 0;
            wordCounter.textContent = `${words} words | ${sents} sentences | ~${est} estimated questions`;
        };
        notesTextarea.addEventListener('input', updateCount);
        updateCount();
    }

    // 4. Smart Content Analysis Button (AJAX /api/analyze)
    const analyzeBtn = document.getElementById('analyze-content-btn');
    const analysisPanel = document.getElementById('analysis-result-panel');
    if (analyzeBtn && analysisPanel) {
        analyzeBtn.addEventListener('click', async () => {
            const form = document.getElementById('note-form');
            const fd = new FormData(form);
            analyzeBtn.disabled = true;
            analyzeBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Analyzing Content...';

            try {
                const res = await fetch('/api/analyze', { method: 'POST', body: fd });
                const data = await res.json();
                if (!res.ok) {
                    alert(data.error || 'Could not analyze content.');
                    return;
                }

                const a = data.analysis;
                document.getElementById('ana-words').textContent = a.word_count;
                document.getElementById('ana-sentences').textContent = a.sentence_count;
                document.getElementById('ana-estimated').textContent = a.estimated_questions;
                document.getElementById('ana-readtime').textContent = `${a.read_time_min} min`;
                document.getElementById('ana-preview').textContent = data.preview_text || '';

                const kwContainer = document.getElementById('ana-keywords');
                kwContainer.innerHTML = '';
                (a.top_keywords || []).forEach(kw => {
                    const span = document.createElement('span');
                    span.className = 'badge bg-primary-subtle text-primary border me-1 mb-1';
                    span.textContent = kw;
                    kwContainer.appendChild(span);
                });

                // Apply recommended question counts
                const mcqInput = document.getElementById('num_mcqs');
                const tfInput = document.getElementById('num_tf');
                const shortInput = document.getElementById('num_short');
                if (mcqInput) mcqInput.value = a.recommended_mcq;
                if (tfInput) tfInput.value = a.recommended_tf;
                if (shortInput) shortInput.value = a.recommended_short;

                analysisPanel.style.display = 'block';
                analysisPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            } catch (err) {
                console.error(err);
                alert('Failed to analyze content. Please try again.');
            } finally {
                analyzeBtn.disabled = false;
                analyzeBtn.innerHTML = '<i class="fa-solid fa-magnifying-glass-chart me-2"></i> Smart Content Analysis';
            }
        });
    }

    // 5. Quiz Option Selection Highlight
    document.querySelectorAll('.quiz-option-label').forEach(label => {
        const radio = label.querySelector('input[type="radio"]');
        if (radio) {
            radio.addEventListener('change', () => {
                document.querySelectorAll(`input[name="${radio.name}"]`).forEach(r => {
                    r.closest('.quiz-option-label').classList.remove('selected');
                });
                if (radio.checked) label.classList.add('selected');
            });
        }
    });

    // 6. Interactive Quiz Timer & Submission (MCQ + True/False)
    const quizForm = document.getElementById('interactive-quiz-form');
    const timerDisplay = document.getElementById('quiz-timer');
    let elapsedSeconds = 0;
    let timerInterval = null;

    if (quizForm && timerDisplay) {
        timerInterval = setInterval(() => {
            elapsedSeconds += 1;
            const mins = String(Math.floor(elapsedSeconds / 60)).padStart(2, '0');
            const secs = String(elapsedSeconds % 60).padStart(2, '0');
            timerDisplay.textContent = `${mins}:${secs}`;
        }, 1000);
    }

    if (quizForm) {
        quizForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const noteId = quizForm.dataset.noteId;
            const submitBtn = document.getElementById('submit-quiz-btn');

            const formData = new FormData(quizForm);
            const userAnswers = {};
            for (let [key, value] of formData.entries()) {
                userAnswers[key] = value;
            }

            if (Object.keys(userAnswers).length === 0) {
                alert("Please answer at least one question before submitting.");
                return;
            }

            if (timerInterval) clearInterval(timerInterval);
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Evaluating Answers...';

            try {
                const response = await fetch(`/documents/${noteId}/submit-quiz`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ answers: userAnswers, time_taken_sec: elapsedSeconds })
                });

                const data = await response.json();
                if (response.ok) {
                    displayQuizResults(data);
                } else {
                    alert(data.error || "An error occurred while grading your quiz.");
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = '<i class="fa-solid fa-paper-plane me-2"></i> Submit Quiz Answers';
                }
            } catch (err) {
                console.error(err);
                alert("Could not connect to the server.");
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="fa-solid fa-paper-plane me-2"></i> Submit Quiz Answers';
            }
        });
    }
});

function displayQuizResults(data) {
    const resultBox = document.getElementById('quiz-result-box');
    const scoreText = document.getElementById('score-text');
    const scorePct = document.getElementById('score-percentage');
    const submitBtn = document.getElementById('submit-quiz-btn');

    if (resultBox && scoreText) {
        resultBox.style.display = 'block';
        scoreText.textContent = `${data.score} / ${data.total}`;
        scorePct.textContent = `(${data.percentage}%)`;

        const scoreBadge = document.getElementById('score-badge');
        if (scoreBadge) {
            if (data.percentage >= 80) {
                scoreBadge.className = 'badge bg-success p-2 fs-6';
                scoreBadge.textContent = 'Excellent Work!';
            } else if (data.percentage >= 50) {
                scoreBadge.className = 'badge bg-warning text-dark p-2 fs-6';
                scoreBadge.textContent = 'Good Effort - Keep Practicing!';
            } else {
                scoreBadge.className = 'badge bg-danger p-2 fs-6';
                scoreBadge.textContent = 'Needs Review & Improvement';
            }
        }

        data.results.forEach(res => {
            const qContainer = document.getElementById(`quiz-q-${res.question_id}`);
            if (qContainer) {
                qContainer.querySelectorAll('.quiz-option-label').forEach(optLabel => {
                    const input = optLabel.querySelector('input');
                    const optValue = input.value;
                    if (optValue.toLowerCase() === res.correct.toLowerCase()) {
                        optLabel.classList.add('correct-choice');
                    }
                    if (!res.is_correct && optValue.toLowerCase() === res.chosen.toLowerCase()) {
                        optLabel.classList.add('wrong-choice');
                    }
                    input.disabled = true;
                });
                const expBox = document.getElementById(`explanation-${res.question_id}`);
                if (expBox) expBox.style.display = 'block';
            }
        });

        submitBtn.style.display = 'none';
        resultBox.scrollIntoView({ behavior: 'smooth' });
    }
}

function copyToClipboard(elementId, btnElement) {
    const targetElement = document.getElementById(elementId);
    if (!targetElement) return;
    const text = targetElement.innerText || targetElement.textContent;
    navigator.clipboard.writeText(text).then(() => {
        const originalHtml = btnElement.innerHTML;
        btnElement.innerHTML = '<i class="fa-solid fa-check me-1"></i> Copied!';
        btnElement.classList.add('btn-success');
        btnElement.classList.remove('btn-outline-secondary');
        setTimeout(() => {
            btnElement.innerHTML = originalHtml;
            btnElement.classList.remove('btn-success');
            btnElement.classList.add('btn-outline-secondary');
        }, 1800);
    });
}
