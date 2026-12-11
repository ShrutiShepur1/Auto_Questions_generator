import re
import hashlib
import random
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

IMPORTANCE_SIGNALS = {
    'important', 'significance', 'significant', 'result', 'conclude', 'conclusion', 'defined', 'definition',
    'concept', 'primary', 'function', 'purpose', 'method', 'process', 'feature', 'advantage', 'disadvantage',
    'architecture', 'mechanism', 'algorithm', 'system', 'principle', 'fundamental', 'essential', 'key',
    'crucial', 'major', 'structure', 'component', 'application', 'benefit', 'objective', 'role'
}


def extract_text_from_pdf(file_path):
    """Extracts clean text from an uploaded PDF file, handling empty or malformed PDFs safely."""
    if not pypdf:
        return ""

    extracted_pages = []
    try:
        reader = pypdf.PdfReader(file_path)
        for page in reader.pages:
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    extracted_pages.append(page_text.strip())
            except Exception:
                continue

        if not extracted_pages:
            return ""

        full_text = "\n\n".join(extracted_pages)
        cleaned_text = re.sub(r'[ \t]+', ' ', full_text)
        cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text)
        return cleaned_text.strip()
    except Exception as e:
        print(f"[AI ENGINE] PDF extraction error: {e}")
        return ""


def extract_text_from_txt(file_path):
    """Extracts text from a plain text file across common encodings."""
    encodings = ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252']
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


def extract_words(text):
    return re.findall(r'[a-zA-Z0-9_\-]+', (text or "").lower())


def clean_and_split_sentences(text):
    """Splits raw text into clean, coherent sentences."""
    text = re.sub(r'\s*\n\s*', ' ', (text or ""))
    raw_sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = []
    for s in raw_sentences:
        s_clean = s.strip()
        if len(s_clean.split()) >= 5:
            sentences.append(s_clean)
    return sentences


def find_candidate_keywords(text, limit=30):
    """Finds high-value technical terms and noun phrases for answers and distractors."""
    words = extract_words(text)
    candidates = []

    proper_phrases = re.findall(r'\b[A-Z][a-zA-Z0-9_\-]{2,}(?:\s+[A-Z][a-zA-Z0-9_\-]+){0,2}\b', text or "")
    candidates.extend(proper_phrases)

    meaningful = [w for w in words if w not in STOPWORDS and len(w) >= 4 and not w.isdigit()]
    counts = Counter(meaningful).most_common(limit)
    candidates.extend([word.capitalize() for word, _ in counts])

    unique_candidates = []
    seen = set()
    for c in candidates:
        c_clean = c.strip()
        c_lower = c_clean.lower()
        if c_lower not in seen and c_lower not in STOPWORDS and len(c_clean) > 2:
            seen.add(c_lower)
            unique_candidates.append(c_clean)

    fallback_terms = [
        "Algorithm", "Architecture", "Protocol", "Framework", "Component",
        "Optimization", "Database", "Interface", "Model", "Security"
    ]
    for fb in fallback_terms:
        if fb.lower() not in seen:
            unique_candidates.append(fb)
            seen.add(fb.lower())

    return unique_candidates


def analyze_content(text):
    """
    Phase 2: Smart Content Analysis.
    Returns word count, character count, sentence count, keywords, and estimated question counts.
    """
    cleaned = (text or "").strip()
    words = cleaned.split() if cleaned else []
    word_count = len(words)
    char_count = len(cleaned)
    sentences = clean_and_split_sentences(cleaned)
    sentence_count = len(sentences)

    informative_sentences = [s for s in sentences if 6 <= len(s.split()) <= 55]
    informative_count = len(informative_sentences)

    if word_count < 15 or sentence_count == 0:
        estimated = 0
        rec_mcq, rec_tf, rec_short = 0, 0, 0
        is_valid = False
    else:
        # Base estimate on informative sentences + word density
        raw_est = max(3, min(Config.MAX_TOTAL_QUESTIONS, informative_count + max(1, word_count // 120)))
        estimated = min(Config.MAX_TOTAL_QUESTIONS, max(3, raw_est))
        rec_mcq = max(1, min(Config.MAX_QUESTIONS_PER_TYPE, round(estimated * 0.45)))
        rec_tf = max(1, min(Config.MAX_QUESTIONS_PER_TYPE, round(estimated * 0.30)))
        rec_short = max(1, min(Config.MAX_QUESTIONS_PER_TYPE, estimated - rec_mcq - rec_tf))
        is_valid = True

    all_tokens = [w for w in extract_words(cleaned) if w not in STOPWORDS and len(w) >= 4 and not w.isdigit()]
    top_keywords = [w.capitalize() for w, _ in Counter(all_tokens).most_common(8)]
    read_time_min = max(1, round(word_count / 200)) if word_count > 0 else 0

    return {
        'word_count': word_count,
        'char_count': char_count,
        'sentence_count': sentence_count,
        'informative_sentences': informative_count,
        'estimated_questions': estimated,
        'recommended_mcq': rec_mcq,
        'recommended_tf': rec_tf,
        'recommended_short': rec_short,
        'top_keywords': top_keywords,
        'read_time_min': read_time_min,
        'is_valid': is_valid,
    }


def summarize_text_extractive(text, summary_length='medium'):
    """Extractive summarization using normalized word weights, position boost, and signal terms."""
    sentences = clean_and_split_sentences(text)
    if not sentences:
        return (text or "").strip(), []

    if len(sentences) <= 3:
        return " ".join(sentences), sentences

    all_words = extract_words(text)
    filtered_words = [w for w in all_words if w not in STOPWORDS and len(w) > 2]
    if not filtered_words:
        return " ".join(sentences[:3]), sentences[:2]

    freq_table = Counter(filtered_words)
    max_freq = max(freq_table.values())
    word_weights = {word: freq / max_freq for word, freq in freq_table.items()}

    total_sents = len(sentences)
    if summary_length == 'short':
        target_count = max(2, min(4, int(total_sents * 0.25)))
    elif summary_length == 'detailed':
        target_count = max(6, min(12, int(total_sents * 0.55)))
    else:
        target_count = max(3, min(7, int(total_sents * 0.38)))

    sentence_scores = []
    for idx, sent in enumerate(sentences):
        words = extract_words(sent)
        word_count = len(words)
        if word_count < 5 or word_count > 75:
            continue

        score = 0.0
        signal_count = 0
        for w in words:
            if w in word_weights:
                score += word_weights[w]
            if w in IMPORTANCE_SIGNALS:
                signal_count += 1

        score = score / (word_count ** 0.6)
        if idx == 0:
            score *= 1.4
        elif idx == 1:
            score *= 1.2
        elif idx == total_sents - 1:
            score *= 1.15

        if signal_count > 0:
            score *= (1.0 + signal_count * 0.2)

        sentence_scores.append((idx, score, sent))

    if not sentence_scores:
        return " ".join(sentences[:target_count]), sentences[:min(3, len(sentences))]

    sentence_scores.sort(key=lambda x: x[1], reverse=True)
    top_entries = sorted(sentence_scores[:target_count], key=lambda x: x[0])
    summary = " ".join(item[2] for item in top_entries)

    takeaways = []
    for item in sentence_scores[:5]:
        s = item[2].strip()
        if not s.endswith(('.', '!', '?')):
            s += '.'
        takeaways.append(s)

    return summary, takeaways


def query_huggingface_summary(text):
    """Optional cloud summarization with strict timeout & failure resilience."""
    api_key = Config.HUGGINGFACE_API_KEY
    if not api_key:
        return None

    api_url = "https://api-inference.huggingface.co/models/facebook/bart-large-cnn"
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "inputs": (text or "")[:3500],
        "parameters": {"max_length": 180, "min_length": 50, "do_sample": False}
    }
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0 and 'summary_text' in data[0]:
                return data[0]['summary_text']
    except Exception as e:
        print(f"[AI ENGINE] HuggingFace API error (falling back to local NLP): {e}")
    return None


def generate_notes_summary(text, summary_length='medium'):
    """Generates summary & takeaways; returns (summary_text, takeaways, engine_used)."""
    local_summary, takeaways = summarize_text_extractive(text, summary_length)
    hf_summary = query_huggingface_summary(text)
    if hf_summary:
        return hf_summary, takeaways, 'huggingface_bart'
    return local_summary, takeaways, 'local_nlp'


# ----------------- Deduplication Helpers -----------------
def _question_hash(q_text):
    normalized = " ".join((q_text or "").strip().lower().split())
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def _is_similar_question(q_text, seen_token_sets, seen_hashes, threshold=0.78):
    q_hash = _question_hash(q_text)
    if q_hash in seen_hashes:
        return True

    tokens = set(extract_words(q_text)) - STOPWORDS
    if not tokens:
        return False

    for prev_tokens in seen_token_sets:
        if not prev_tokens:
            continue
        union_len = len(tokens | prev_tokens)
        if union_len > 0:
            jaccard = len(tokens & prev_tokens) / union_len
            if jaccard >= threshold:
                return True
    return False


def _register_question(q_text, seen_token_sets, seen_hashes):
    seen_hashes.add(_question_hash(q_text))
    tokens = set(extract_words(q_text)) - STOPWORDS
    if tokens:
        seen_token_sets.append(tokens)


def _pick_difficulty_for_index(difficulty_setting, idx):
    if difficulty_setting in ('easy', 'medium', 'hard'):
        return difficulty_setting
    cycle = ['easy', 'medium', 'hard']
    return cycle[idx % 3]


def _order_sentences_by_difficulty(sentences, difficulty):
    """Orders candidate sentences to align with requested difficulty."""
    scored = []
    for s in sentences:
        wc = len(s.split())
        has_signal = any(sig in s.lower() for sig in IMPORTANCE_SIGNALS)
        if difficulty == 'easy':
            # Shorter, crisp factual/definition sentences first
            rank = (0 if wc <= 22 else 1, wc)
        elif difficulty == 'hard':
            # Longer, multi-clause analytical sentences first
            rank = (0 if wc >= 18 else 1, -wc)
        else:
            rank = (0 if has_signal else 1, abs(wc - 20))
        scored.append((rank, s))
    scored.sort(key=lambda x: x[0])
    return [item[1] for item in scored]


def _clamp_count(value):
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = 0
    return max(Config.MIN_QUESTIONS_PER_TYPE, min(Config.MAX_QUESTIONS_PER_TYPE, v))


# ----------------- Question Generators -----------------
def generate_mcq_questions(text, summary_text="", num_questions=5, difficulty='medium',
                           seen_hashes=None, seen_token_sets=None):
    num_questions = _clamp_count(num_questions)
    if num_questions == 0:
        return []

    seen_hashes = seen_hashes if seen_hashes is not None else set()
    seen_token_sets = seen_token_sets if seen_token_sets is not None else []

    all_sentences = clean_and_split_sentences(text)
    if not all_sentences:
        all_sentences = clean_and_split_sentences(summary_text)

    ordered = _order_sentences_by_difficulty(all_sentences, difficulty)
    candidate_keywords = find_candidate_keywords(text)
    mcqs = []
    used_sentences = set()

    for sent in ordered:
        if len(mcqs) >= num_questions:
            break
        if sent in used_sentences:
            continue

        words_in_sent = extract_words(sent)
        if len(words_in_sent) < 6 or len(words_in_sent) > 55:
            continue

        target_term = None
        for candidate in candidate_keywords:
            pattern = rf'\b{re.escape(candidate)}\b'
            if re.search(pattern, sent, re.IGNORECASE):
                target_term = candidate
                break

        if not target_term:
            continue

        q_diff = _pick_difficulty_for_index(difficulty, len(mcqs))
        pattern = rf'\b{re.escape(target_term)}\b'
        masked_sent = re.sub(pattern, "____________", sent, count=1, flags=re.IGNORECASE)

        if q_diff == 'easy':
            question_text = f"Identify the correct term to complete the statement: \"{masked_sent}\""
        elif q_diff == 'hard':
            question_text = f"Which concept accurately fits the analytical context: \"{masked_sent}\""
        else:
            question_text = f"Fill in the blank: \"{masked_sent}\""

        if _is_similar_question(question_text, seen_token_sets, seen_hashes):
            continue

        correct_choice = target_term if target_term[0].isupper() else target_term.capitalize()

        # Distractors based on difficulty
        pool = [c for c in candidate_keywords if c.lower() != target_term.lower()]
        if q_diff == 'hard':
            # Similar length distractors for harder MCQs
            pool.sort(key=lambda x: abs(len(x) - len(correct_choice)))
            chosen_distractors = pool[:3]
        else:
            random.shuffle(pool)
            chosen_distractors = pool[:3]

        fallbacks = ["Framework", "Protocol", "Parameter", "Subsystem", "Module", "Architecture"]
        for fb in fallbacks:
            if len(chosen_distractors) >= 3:
                break
            if fb.lower() != target_term.lower() and fb.lower() not in [d.lower() for d in chosen_distractors]:
                chosen_distractors.append(fb)

        all_options = chosen_distractors[:3] + [correct_choice]
        random.shuffle(all_options)

        letter_options = []
        correct_letter = "A"
        for i, opt in enumerate(all_options):
            prefix = chr(65 + i)
            letter_options.append(f"{prefix}) {opt}")
            if opt.lower() == correct_choice.lower():
                correct_letter = prefix

        mcqs.append({
            'question_type': 'mcq',
            'difficulty': q_diff,
            'question_text': question_text,
            'options': letter_options,
            'correct_answer': correct_letter,
            'explanation': f"Correct answer is {correct_choice}. Source context: \"{sent}\""
        })
        used_sentences.add(sent)
        _register_question(question_text, seen_token_sets, seen_hashes)

    return mcqs


def generate_true_false_questions(text, summary_text="", num_questions=3, difficulty='medium',
                                  seen_hashes=None, seen_token_sets=None):
    """Generates True/False questions by preserving factual statements or creating controlled negations/swaps."""
    num_questions = _clamp_count(num_questions)
    if num_questions == 0:
        return []

    seen_hashes = seen_hashes if seen_hashes is not None else set()
    seen_token_sets = seen_token_sets if seen_token_sets is not None else []

    all_sentences = clean_and_split_sentences(text)
    if not all_sentences:
        all_sentences = clean_and_split_sentences(summary_text)

    ordered = _order_sentences_by_difficulty(all_sentences, difficulty)
    candidate_keywords = find_candidate_keywords(text)
    tf_list = []
    used_sentences = set()

    for idx, sent in enumerate(ordered):
        if len(tf_list) >= num_questions:
            break
        if sent in used_sentences:
            continue
        if len(sent.split()) < 6 or len(sent.split()) > 45:
            continue

        q_diff = _pick_difficulty_for_index(difficulty, len(tf_list))
        make_false = (idx % 2 == 1)
        statement = sent
        answer = "True"
        explanation = f"True — this statement directly matches the study material: \"{sent}\""

        if make_false:
            # Try swapping a keyword first for realistic False statements
            swapped = False
            for cand in candidate_keywords:
                pat = rf'\b{re.escape(cand)}\b'
                if re.search(pat, sent, re.IGNORECASE):
                    alts = [c for c in candidate_keywords if c.lower() != cand.lower() and abs(len(c) - len(cand)) <= 6]
                    if alts:
                        replacement = random.choice(alts[:5])
                        statement = re.sub(pat, replacement, sent, count=1, flags=re.IGNORECASE)
                        answer = "False"
                        explanation = f"False — '{replacement}' is incorrect here; the original text states '{cand}': \"{sent}\""
                        swapped = True
                        break

            # Fallback negation flip if no keyword swap happened
            if not swapped:
                neg_patterns = [
                    (r'\bis\b', 'is not'),
                    (r'\bare\b', 'are not'),
                    (r'\bcan\b', 'cannot'),
                    (r'\bwill\b', 'will not'),
                ]
                for pat, rep in neg_patterns:
                    if re.search(pat, sent) and 'not' not in sent.lower():
                        statement = re.sub(pat, rep, sent, count=1)
                        answer = "False"
                        explanation = f"False — the statement was negated. Original fact: \"{sent}\""
                        swapped = True
                        break

        question_text = f"True or False: {statement}"
        if _is_similar_question(question_text, seen_token_sets, seen_hashes):
            continue

        tf_list.append({
            'question_type': 'true_false',
            'difficulty': q_diff,
            'question_text': question_text,
            'options': ['True', 'False'],
            'correct_answer': answer,
            'explanation': explanation,
        })
        used_sentences.add(sent)
        _register_question(question_text, seen_token_sets, seen_hashes)

    return tf_list


def generate_short_answer_questions(text, summary_text="", num_questions=3, difficulty='medium',
                                    seen_hashes=None, seen_token_sets=None):
    """Generates Short Answer conceptual questions with model answers and explanations."""
    num_questions = _clamp_count(num_questions)
    if num_questions == 0:
        return []

    seen_hashes = seen_hashes if seen_hashes is not None else set()
    seen_token_sets = seen_token_sets if seen_token_sets is not None else []

    all_sentences = clean_and_split_sentences(text)
    if not all_sentences:
        all_sentences = clean_and_split_sentences(summary_text)

    ordered = _order_sentences_by_difficulty(all_sentences, difficulty)
    qa_list = []
    used_sentences = set()

    for sent in ordered:
        if len(qa_list) >= num_questions:
            break
        if sent in used_sentences or len(sent.split()) < 7:
            continue

        q_diff = _pick_difficulty_for_index(difficulty, len(qa_list))
        q = None
        exp = ""

        def_match = re.search(
            r'\b([A-Z][a-zA-Z0-9_\-\s]{2,28}?)\s+(is|are|refers to|is defined as|means)\s+(.+)',
            sent, re.IGNORECASE
        )
        if def_match:
            concept = def_match.group(1).strip()
            if 1 <= len(concept.split()) <= 4 and concept.lower() not in STOPWORDS:
                if q_diff == 'hard':
                    q = f"Analyze and explain the significance of '{concept}' as described in the text."
                elif q_diff == 'easy':
                    q = f"Define '{concept}' based on the study material."
                else:
                    q = f"What is meant by '{concept}' according to the notes?"
                exp = f"Key definition for '{concept}'."

        if not q:
            func_match = re.search(
                r'\b(purpose|function|objective|goal|role|used for|used to|designed to|advantage|benefit)\b',
                sent, re.IGNORECASE
            )
            if func_match:
                key_nouns = [w.capitalize() for w in extract_words(sent) if w not in STOPWORDS and len(w) > 4]
                topic = key_nouns[0] if key_nouns else "this concept"
                q = f"Explain the primary purpose or benefit related to {topic}."
                exp = f"Functional objective/benefit related to {topic}."

        if not q:
            key_nouns = [w.capitalize() for w in extract_words(sent) if w not in STOPWORDS and len(w) > 4]
            if key_nouns:
                topic = key_nouns[0]
                if q_diff == 'hard':
                    q = f"How does {topic} contribute to the overall process discussed in the document?"
                else:
                    q = f"Briefly explain the key point regarding {topic}."
                exp = f"Core concept involving {topic}."

        if not q or _is_similar_question(q, seen_token_sets, seen_hashes):
            continue

        qa_list.append({
            'question_type': 'short_answer',
            'difficulty': q_diff,
            'question_text': q,
            'options': [],
            'correct_answer': sent,
            'explanation': exp,
        })
        used_sentences.add(sent)
        _register_question(q, seen_token_sets, seen_hashes)

    return qa_list


def generate_all_questions(text, summary_text="", num_mcqs=5, num_tf=3, num_short=3,
                           difficulty='medium', existing_hashes=None):
    """
    Combines MCQ, True/False, and Short Answer generation with difficulty control,
    question limits, and duplicate prevention.
    """
    num_mcqs = _clamp_count(num_mcqs)
    num_tf = _clamp_count(num_tf)
    num_short = _clamp_count(num_short)

    # Enforce overall cap while preserving proportional requests
    total_req = num_mcqs + num_tf + num_short
    if total_req > Config.MAX_TOTAL_QUESTIONS:
        scale = Config.MAX_TOTAL_QUESTIONS / total_req
        num_mcqs = int(num_mcqs * scale)
        num_tf = int(num_tf * scale)
        num_short = max(0, Config.MAX_TOTAL_QUESTIONS - num_mcqs - num_tf)

    seen_hashes = set(existing_hashes) if existing_hashes else set()
    seen_token_sets = []

    mcqs = generate_mcq_questions(
        text, summary_text, num_questions=num_mcqs, difficulty=difficulty,
        seen_hashes=seen_hashes, seen_token_sets=seen_token_sets
    )
    tfs = generate_true_false_questions(
        text, summary_text, num_questions=num_tf, difficulty=difficulty,
        seen_hashes=seen_hashes, seen_token_sets=seen_token_sets
    )
    shorts = generate_short_answer_questions(
        text, summary_text, num_questions=num_short, difficulty=difficulty,
        seen_hashes=seen_hashes, seen_token_sets=seen_token_sets
    )
    return mcqs + tfs + shorts
