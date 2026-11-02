import re
import os
import random
import string
from collections import Counter
import requests
from config import Config

try:
    import pypdf
except ImportError:
    try:
        import PyPDF2 as pypdf
    except ImportError:
        pypdf = None

# Comprehensive built-in stopwords list (ensures zero external download dependencies)
STOPWORDS = {
    'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', "you're", "you've", "you'll", "you'd",
    'your', 'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself', 'she', "she's", 'her', 'hers',
    'herself', 'it', "it's", 'its', 'itself', 'they', 'them', 'their', 'theirs', 'themselves', 'what', 'which',
    'who', 'whom', 'this', 'that', "that'll", 'these', 'those', 'am', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'have', 'has', 'had', 'having', 'do', 'does', 'did', 'doing', 'a', 'an', 'the', 'and', 'but',
    'if', 'or', 'because', 'as', 'until', 'while', 'of', 'at', 'by', 'for', 'with', 'about', 'against', 'between',
    'into', 'through', 'during', 'before', 'after', 'above', 'below', 'to', 'from', 'up', 'down', 'in', 'out',
    'on', 'off', 'over', 'under', 'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why',
    'how', 'all', 'any', 'both', 'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not',
    'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'can', 'will', 'just', 'don', "don't", 'should',
    "should've", 'now', 'd', 'll', 'm', 'o', 're', 've', 'y', 'ain', 'aren', "aren't", 'couldn', "couldn't",
    'didn', "didn't", 'doesn', "doesn't", 'hadn', "hadn't", 'hasn', "hasn't", 'haven', "haven't", 'isn', "isn't",
    'ma', 'mightn', "mightn't", 'mustn', "mustn't", 'needn', "needn't", 'shan', "shan't", 'shouldn', "shouldn't",
    'wasn', "wasn't", 'weren', "weren't", 'won', "won't", 'wouldn', "wouldn't", 'also', 'etc', 'e.g.', 'i.e.'
}

# Key indicator words that signal high academic importance
IMPORTANCE_SIGNALS = {
    'important', 'significance', 'significant', 'result', 'conclude', 'conclusion', 'defined', 'definition',
    'concept', 'primary', 'function', 'purpose', 'method', 'process', 'feature', 'advantage', 'disadvantage',
    'architecture', 'mechanism', 'algorithm', 'system', 'principle', 'fundamental', 'essential', 'key',
    'crucial', 'major', 'structure', 'component', 'application', 'benefit', 'objective', 'role'
}

def extract_text_from_pdf(file_path):
    """Extracts clean text from an uploaded PDF file."""
    if not pypdf:
        return ""
    
    extracted_text = []
    try:
        reader = pypdf.PdfReader(file_path)
        for page_idx, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                extracted_text.append(page_text.strip())
        
        full_text = "\n\n".join(extracted_text)
        # Normalize whitespace and line breaks
        cleaned_text = re.sub(r'[ \t]+', ' ', full_text)
        cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text)
        return cleaned_text.strip()
    except Exception as e:
        print(f"[AI ENGINE] PDF extraction error: {e}")
        return ""

def extract_text_from_txt(file_path):
    """Extracts text from a plain text file."""
    encodings = ['utf-8', 'latin-1', 'cp1252']
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                return f.read().strip()
        except UnicodeDecodeError:
            continue
        except Exception as e:
            print(f"[AI ENGINE] TXT read error: {e}")
            break
    return ""

def clean_and_split_sentences(text):
    """Splits raw text into clean, coherent sentences."""
    # Remove excessive newlines inside sentences
    text = re.sub(r'\s*\n\s*', ' ', text)
    # Split using sentence boundary regex
    raw_sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = []
    for s in raw_sentences:
        s_clean = s.strip()
        # Keep sentences that have a reasonable length and end with punctuation
        if len(s_clean.split()) >= 4:
            sentences.append(s_clean)
    return sentences

def extract_words(text):
    """Tokenizes words and converts to lower case."""
    return re.findall(r'[a-zA-Z0-9_\-]+', text.lower())

def summarize_text_extractive(text, summary_length='medium'):
    """
    Intelligent Extractive Summarization based on TF-IDF scoring,
    sentence position weights, and academic keyword signals.
    """
    sentences = clean_and_split_sentences(text)
    if not sentences:
        return text.strip(), []
    
    if len(sentences) <= 3:
        summary = " ".join(sentences)
        return summary, sentences

    # Calculate word frequencies
    all_words = extract_words(text)
    filtered_words = [w for w in all_words if w not in STOPWORDS and len(w) > 2]
    
    if not filtered_words:
        return " ".join(sentences[:3]), sentences[:2]
        
    freq_table = Counter(filtered_words)
    max_freq = max(freq_table.values())
    
    # Normalized frequency weights
    word_weights = {word: freq / max_freq for word, freq in freq_table.items()}

    # Determine number of sentences based on length setting
    total_sents = len(sentences)
    if summary_length == 'short':
        target_count = max(2, min(4, int(total_sents * 0.25)))
    elif summary_length == 'detailed':
        target_count = max(6, min(12, int(total_sents * 0.55)))
    else: # medium
        target_count = max(3, min(7, int(total_sents * 0.38)))

    # Score each sentence
    sentence_scores = []
    for idx, sent in enumerate(sentences):
        words = extract_words(sent)
        word_count = len(words)
        if word_count < 5 or word_count > 65:
            continue
            
        score = 0.0
        signal_count = 0
        for w in words:
            if w in word_weights:
                score += word_weights[w]
            if w in IMPORTANCE_SIGNALS:
                signal_count += 1
                
        # Length normalization
        score = score / (word_count ** 0.6)
        
        # Position boost (first sentences often contain topic definitions)
        if idx == 0:
            score *= 1.4
        elif idx == 1:
            score *= 1.2
        elif idx == total_sents - 1:
            score *= 1.15
            
        # Academic keyword boost
        if signal_count > 0:
            score *= (1.0 + (signal_count * 0.2))
            
        sentence_scores.append((idx, score, sent))

    if not sentence_scores:
        return " ".join(sentences[:target_count]), sentences[:min(3, len(sentences))]

    # Pick top N scoring sentences
    sentence_scores.sort(key=lambda x: x[1], reverse=True)
    top_entries = sentence_scores[:target_count]
    
    # Sort back into chronological order so the summary reads fluently
    top_entries.sort(key=lambda x: x[0])
    
    summary = " ".join([item[2] for item in top_entries])
    
    # Extract 3-5 top key takeaways / bullet points
    takeaway_entries = sorted(sentence_scores[:5], key=lambda x: x[1], reverse=True)
    takeaways = []
    for item in takeaway_entries:
        s = item[2].strip()
        # Clean up any trailing punctuation anomalies
        if not s.endswith(('.', '!', '?')):
            s += '.'
        takeaways.append(s)

    return summary, takeaways

def query_huggingface_summary(text):
    """Optional: Uses Hugging Face API if API key is provided."""
    api_key = Config.HUGGINGFACE_API_KEY
    if not api_key:
        return None
        
    api_url = "https://api-inference.huggingface.co/models/facebook/bart-large-cnn"
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "inputs": text[:3500],
        "parameters": {"max_length": 180, "min_length": 50, "do_sample": False}
    }
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=12)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0 and 'summary_text' in data[0]:
                return data[0]['summary_text']
    except Exception as e:
        print(f"[AI ENGINE] HuggingFace API call error (fallback to local): {e}")
    return None

def generate_notes_summary(text, summary_length='medium'):
    """
    Main Summary Generator with fallback mechanism.
    Returns: summary_text, list_of_key_takeaways
    """
    # Try Hugging Face first if configured
    hf_summary = query_huggingface_summary(text)
    
    local_summary, takeaways = summarize_text_extractive(text, summary_length)
    
    if hf_summary:
        return hf_summary, takeaways
    return local_summary, takeaways

def find_candidate_keywords(text):
    """Finds high-value candidate terms and noun phrases to use as answers and distractors."""
    words = extract_words(text)
    # Collect capitalized words or terms with length >= 4
    candidates = []
    
    # Regex for Title Cased phrases e.g. "Machine Learning", "Operating System", "Database"
    proper_phrases = re.findall(r'\b[A-Z][a-zA-Z0-9_\-]{2,}(?:\s+[A-Z][a-zA-Z0-9_\-]+)*\b', text)
    candidates.extend(proper_phrases)
    
    # High frequency meaningful words
    meaningful = [w for w in words if w not in STOPWORDS and len(w) >= 4 and not w.isdigit()]
    counts = Counter(meaningful).most_common(25)
    candidates.extend([word.capitalize() for word, cnt in counts])
    
    # Clean unique list
    unique_candidates = []
    seen = set()
    for c in candidates:
        c_clean = c.strip()
        c_lower = c_clean.lower()
        if c_lower not in seen and c_lower not in STOPWORDS and len(c_clean) > 2:
            seen.add(c_lower)
            unique_candidates.append(c_clean)
            
    # Default fallbacks if text is small
    fallback_terms = ["Algorithm", "Architecture", "Protocol", "Framework", "Component", "Optimization", "Database", "Interface", "Model", "Security"]
    for fb in fallback_terms:
        if fb.lower() not in seen:
            unique_candidates.append(fb)
            seen.add(fb.lower())
            
    return unique_candidates

def generate_mcq_questions(text, summary_text="", num_questions=5):
    """
    Generates Multiple Choice Questions (MCQs) from text with smart distractors,
    correct answer, and explanations.
    """
    source_text = summary_text if summary_text else text
    sentences = clean_and_split_sentences(source_text)
    if len(sentences) < 3:
        sentences = clean_and_split_sentences(text)
        
    candidate_keywords = find_candidate_keywords(text)
    mcqs = []
    used_sentences = set()

    # Look for definition/fact sentences
    for sent in sentences:
        if len(mcqs) >= num_questions:
            break
        if sent in used_sentences:
            continue
            
        words_in_sent = extract_words(sent)
        if len(words_in_sent) < 7 or len(words_in_sent) > 40:
            continue

        # Check for candidate keyword in this sentence
        target_term = None
        for candidate in candidate_keywords:
            # Look for whole word match
            pattern = rf'\b{re.escape(candidate)}\b'
            if re.search(pattern, sent, re.IGNORECASE):
                target_term = candidate
                break

        if not target_term:
            continue

        # Create question by masking target term
        # E.g. "Python is a high-level language" -> "_______ is a high-level language"
        pattern = rf'\b{re.escape(target_term)}\b'
        masked_sent = re.sub(pattern, "____________", sent, count=1, flags=re.IGNORECASE)
        question_text = f"Fill in the blank: \"{masked_sent}\""

        correct_choice = target_term.capitalize()

        # Generate 3 smart distractors
        distractors = [c.capitalize() for c in candidate_keywords if c.lower() != target_term.lower()]
        random.shuffle(distractors)
        chosen_distractors = distractors[:3]
        
        while len(chosen_distractors) < 3:
            dummy = random.choice(["Framework", "Protocol", "Parameter", "Subsystem", "Module"])
            if dummy not in chosen_distractors and dummy.lower() != target_term.lower():
                chosen_distractors.append(dummy)

        all_options = chosen_distractors + [correct_choice]
        random.shuffle(all_options)

        # Assign letters A, B, C, D
        letter_options = []
        correct_letter = "A"
        for i, opt in enumerate(all_options):
            prefix = chr(65 + i) # 'A', 'B', 'C', 'D'
            formatted_opt = f"{prefix}) {opt}"
            letter_options.append(formatted_opt)
            if opt.lower() == correct_choice.lower():
                correct_letter = prefix

        mcqs.append({
            'question_type': 'mcq',
            'question_text': question_text,
            'options': letter_options,
            'correct_answer': correct_letter,
            'explanation': f"Correct answer is {correct_choice}. Context: \"{sent}\""
        })
        used_sentences.add(sent)

    return mcqs

def generate_conceptual_qa(text, summary_text="", num_questions=3):
    """
    Generates Short Answer / Conceptual Questions and Model Answers from the text.
    """
    source_text = summary_text if summary_text else text
    sentences = clean_and_split_sentences(source_text)
    if len(sentences) < 3:
        sentences = clean_and_split_sentences(text)
        
    qa_list = []
    used_sentences = set()

    for sent in sentences:
        if len(qa_list) >= num_questions:
            break
        if sent in used_sentences or len(sent.split()) < 7:
            continue

        # Pattern 1: Definition ("X is defined as...", "X is a...", "X refers to...")
        def_match = re.search(r'\b([A-Z][a-zA-Z0-9_\-\s]{2,25}?)\s+(is|are|refers to|is defined as|means)\s+(.+)', sent, re.IGNORECASE)
        if def_match:
            concept = def_match.group(1).strip()
            if len(concept.split()) <= 4 and concept.lower() not in STOPWORDS:
                q = f"What is meant by '{concept}' based on the study material?"
                qa_list.append({
                    'question_type': 'qa',
                    'question_text': q,
                    'options': [],
                    'correct_answer': sent,
                    'explanation': f"Key conceptual definition: {concept}"
                })
                used_sentences.add(sent)
                continue

        # Pattern 2: Function or Purpose ("used for...", "purpose of...", "helps to...")
        func_match = re.search(r'\b(purpose|function|objective|goal|role|used for|used to|designed to)\b', sent, re.IGNORECASE)
        if func_match:
            words = extract_words(sent)
            key_nouns = [w.capitalize() for w in words if w not in STOPWORDS and len(w) > 4]
            topic = key_nouns[0] if key_nouns else "the discussed system"
            q = f"What is the primary function or objective related to {topic}?"
            qa_list.append({
                'question_type': 'qa',
                'question_text': q,
                'options': [],
                'correct_answer': sent,
                'explanation': f"Functional objective identified in notes."
            })
            used_sentences.add(sent)
            continue

        # Pattern 3: Key principle or takeaway
        signal_found = [s for s in IMPORTANCE_SIGNALS if s in sent.lower()]
        if signal_found:
            q = f"Explain the key principle regarding '{signal_found[0]}' highlighted in the notes."
            qa_list.append({
                'question_type': 'qa',
                'question_text': q,
                'options': [],
                'correct_answer': sent,
                'explanation': f"Core principle regarding {signal_found[0]}."
            })
            used_sentences.add(sent)

    return qa_list

def generate_all_questions(text, summary_text="", num_mcqs=5, num_qa=3):
    """Combines MCQ generation and Conceptual Q&A generation."""
    mcqs = generate_mcq_questions(text, summary_text, num_questions=num_mcqs)
    qas = generate_conceptual_qa(text, summary_text, num_questions=num_qa)
    return mcqs + qas
