// AI Study Assistant - Main JavaScript (100% English)

document.addEventListener('DOMContentLoaded', () => {
    // 1. Toggle between PDF File Upload and Direct Text Input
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

    // 2. Word & Character Counter for Textarea
    const notesTextarea = document.getElementById('notes_text');
    const wordCounter = document.getElementById('word-count-display');

    if (notesTextarea && wordCounter) {
        const updateCount = () => {
            const text = notesTextarea.value.trim();
            const words = text ? text.split(/\s+/).length : 0;
            const chars = text.length;
            wordCounter.textContent = `${words} words | ${chars} characters`;
        };
        notesTextarea.addEventListener('input', updateCount);
        updateCount();
    }

    // 3. Option Selection Highlight for Quiz
    const optionLabels = document.querySelectorAll('.quiz-option-label');
    optionLabels.forEach(label => {
        const radio = label.querySelector('input[type="radio"]');
        if (radio) {
            radio.addEventListener('change', () => {
                const groupName = radio.name;
                document.querySelectorAll(`input[name="${groupName}"]`).forEach(r => {
                    r.closest('.quiz-option-label').classList.remove('selected');
                });
                if (radio.checked) {
                    label.classList.add('selected');
                }
            });
        }
    });

    // 4. Interactive Quiz Submission
    const quizForm = document.getElementById('interactive-quiz-form');
    if (quizForm) {
        quizForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const noteId = quizForm.dataset.noteId;
            const submitBtn = document.getElementById('submit-quiz-btn');
            
            // Gather answers
            const formData = new FormData(quizForm);
            const userAnswers = {};
            for (let [key, value] of formData.entries()) {
                userAnswers[key] = value;
            }

            if (Object.keys(userAnswers).length === 0) {
                alert("Please answer at least one question before submitting.");
                return;
            }

            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Evaluating Answers...';

            try {
                const response = await fetch(`/notes/${noteId}/submit-quiz`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(userAnswers)
                });

                const data = await response.json();
                if (response.ok) {
                    displayQuizResults(data);
                } else {
                    alert(data.error || "An error occurred while grading your quiz. Please try again.");
                    submitBtn.disabled = false;
                    submitBtn.textContent = "Submit Quiz";
                }
            } catch (err) {
                console.error(err);
                alert("Could not connect to the server. Please check your connection.");
                submitBtn.disabled = false;
                submitBtn.textContent = "Submit Quiz";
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

        // Color coding score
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

        // Highlight questions
        data.results.forEach(res => {
            const qContainer = document.getElementById(`quiz-q-${res.question_id}`);
            if (qContainer) {
                const options = qContainer.querySelectorAll('.quiz-option-label');
                options.forEach(optLabel => {
                    const input = optLabel.querySelector('input');
                    const optValue = input.value;
                    
                    // Highlight correct option in green
                    if (optValue === res.correct) {
                        optLabel.classList.add('correct-choice');
                    }
                    // Highlight user's wrong option in red
                    if (!res.is_correct && optValue === res.chosen) {
                        optLabel.classList.add('wrong-choice');
                    }
                    input.disabled = true;
                });

                // Show explanation
                const expBox = document.getElementById(`explanation-${res.question_id}`);
                if (expBox) {
                    expBox.style.display = 'block';
                }
            }
        });

        submitBtn.style.display = 'none';
        resultBox.scrollIntoView({ behavior: 'smooth' });
    }
}

// Utility: Copy text to clipboard
function copyToClipboard(elementId, btnElement) {
    const targetElement = document.getElementById(elementId);
    if (!targetElement) return;

    const text = targetElement.innerText || targetElement.textContent;
    navigator.clipboard.writeText(text).then(() => {
        const originalHtml = btnElement.innerHTML;
        btnElement.innerHTML = '<i class="fa-solid fa-check me-1"></i> Copied!';
        btnElement.classList.add('btn-success');
        btnElement.classList.remove('btn-outline-secondary', 'btn-outline-primary');
        
        setTimeout(() => {
            btnElement.innerHTML = originalHtml;
            btnElement.classList.remove('btn-success');
            btnElement.classList.add('btn-outline-secondary');
        }, 2000);
    }).catch(err => {
        console.error('Failed to copy text: ', err);
    });
}
