"""
Skill Verification module for SwapSkills.

Handles question loading, test generation, scoring, and verification state
on user documents. Supports beginner / intermediate / advanced levels with
per-skill question banks loaded from app/static/data/skills/.

Public API (unchanged — all existing callers continue to work):
    get_questions_for_skill(skill, level, count)
    strip_answers(questions)
    grade_test(skill, answers, level)
    get_skill_verifications(user_data)
    is_skill_verified(user_data, skill)
    get_verified_offered_skills(user_data)
    get_unverified_offered_skills(user_data)
    needs_skill_verification(user_data)
    build_verification_status(user_data)
    save_verification_result(db, user_id, skill, grade_result, level)
    invalidate_skill_verification(db, user_id, skill)
"""

import json
import os
import random

from firebase_admin import firestore

# ── constants ───────────────────────────────────────────────────
PASS_THRESHOLD = 0.70
DEFAULT_LEVEL = 'beginner'
QUESTIONS_PER_TEST = 8
LEVELS = ('beginner', 'intermediate', 'advanced')

# ── internal caches ─────────────────────────────────────────────
_SKILL_FILES_CACHE = {}      # skill_key -> list[dict]
_INDEX_CACHE = None           # skill_name -> filename mapping
_LEGACY_BANK_CACHE = None     # old combined JSON (fallback)
_ANSWER_KEY_CACHE = {}        # question_id -> correct index


def _data_dir():
    return os.path.join(os.path.dirname(__file__), 'static', 'data')


def _skills_dir():
    return os.path.join(_data_dir(), 'skills')


def _legacy_bank_path():
    return os.path.join(_data_dir(), 'skill-verification-questions.json')


# ── index loading ───────────────────────────────────────────────
def _load_index():
    """Load skills/_index.json mapping skill names to filenames."""
    global _INDEX_CACHE
    if _INDEX_CACHE is not None:
        return _INDEX_CACHE

    index_path = os.path.join(_skills_dir(), '_index.json')
    try:
        with open(index_path, 'r', encoding='utf-8') as f:
            _INDEX_CACHE = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        _INDEX_CACHE = {}
    return _INDEX_CACHE


def _load_skill_file(skill_key):
    """Load a single skill question file and return its questions list."""
    if skill_key in _SKILL_FILES_CACHE:
        return _SKILL_FILES_CACHE[skill_key]

    path = os.path.join(_skills_dir(), skill_key)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        questions = data.get('questions', [])
        _SKILL_FILES_CACHE[skill_key] = questions
        return questions
    except (FileNotFoundError, json.JSONDecodeError):
        _SKILL_FILES_CACHE[skill_key] = []
        return []


def _load_legacy_bank():
    """Load the old combined JSON file as a fallback source."""
    global _LEGACY_BANK_CACHE
    if _LEGACY_BANK_CACHE is not None:
        return _LEGACY_BANK_CACHE

    try:
        with open(_legacy_bank_path(), 'r', encoding='utf-8') as f:
            _LEGACY_BANK_CACHE = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        _LEGACY_BANK_CACHE = {}
    return _LEGACY_BANK_CACHE


# ── answer-key loading (for grading) ────────────────────────────
def _build_answer_key():
    """Build a global map of question_id -> correct index from all sources."""
    global _ANSWER_KEY_CACHE
    if _ANSWER_KEY_CACHE:
        return _ANSWER_KEY_CACHE

    # From per-skill files
    skills_dir = _skills_dir()
    if os.path.isdir(skills_dir):
        for fname in os.listdir(skills_dir):
            if fname.startswith('_') or not fname.endswith('.json'):
                continue
            questions = _load_skill_file(fname)
            for q in questions:
                _ANSWER_KEY_CACHE[q['id']] = q['correct']

    # From legacy bank
    bank = _load_legacy_bank()
    for skill_data in bank.get('skills', {}).values():
        for q in skill_data.get('questions', []):
            _ANSWER_KEY_CACHE[q['id']] = q['correct']
    for cat_data in bank.get('categories', {}).values():
        for q in cat_data.get('questions', []):
            _ANSWER_KEY_CACHE[q['id']] = q['correct']
    for q in bank.get('default', {}).get('questions', []):
        _ANSWER_KEY_CACHE[q['id']] = q['correct']

    return _ANSWER_KEY_CACHE


# ── skill resolution ────────────────────────────────────────────
def _normalize_skill(skill):
    return skill.strip() if skill else ''


def _resolve_skill_file(skill):
    """
    Map a skill name to a filename in the skills/ directory.
    Checks: exact index match, case-insensitive index match, legacy bank.
    Returns (filename, source) or (None, None) if no dedicated bank exists.
    """
    skill = _normalize_skill(skill)
    if not skill:
        return None, None

    index = _load_index()

    # Exact match
    if skill in index:
        return index[skill], 'dedicated'

    # Case-insensitive match
    skill_lower = skill.lower()
    for key, fname in index.items():
        if key.lower() == skill_lower:
            return fname, 'dedicated'

    # Check legacy bank for skill-level questions
    bank = _load_legacy_bank()
    if skill in bank.get('skills', {}):
        return None, 'legacy_skill'

    # Check legacy aliases
    aliases = bank.get('aliases', {})
    if skill in aliases:
        target = aliases[skill]
        if target in bank.get('skills', {}):
            return None, 'legacy_skill'

    # Check legacy categories
    for category, data in bank.get('categories', {}).items():
        match_list = [m.lower() for m in data.get('match', [])]
        if skill_lower in match_list:
            return None, 'legacy_category'

    return None, None


def has_questions_for_skill(skill):
    """Check if a dedicated question bank exists for this skill."""
    fname, source = _resolve_skill_file(skill)
    if fname:
        questions = _load_skill_file(fname)
        return len(questions) > 0
    if source == 'legacy_skill':
        bank = _load_legacy_bank()
        return len(bank.get('skills', {}).get(skill, {}).get('questions', [])) > 0
    return False


def get_available_skills():
    """Return a sorted list of skill names that have question banks."""
    skills = set()

    # Per-skill files
    index = _load_index()
    for key in index:
        fname = index[key]
        questions = _load_skill_file(fname)
        if questions:
            skills.add(key.title())

    # Legacy skills
    bank = _load_legacy_bank()
    for skill_name in bank.get('skills', {}):
        skills.add(skill_name)

    return sorted(skills)


# ── question selection ──────────────────────────────────────────
def _collect_pool(skill):
    """
    Gather all available questions for a skill from:
    1. Per-skill JSON file (dedicated bank)
    2. Legacy combined JSON (skill-level or category-level)
    Returns (pool, source_label).
    """
    fname, source = _resolve_skill_file(skill)

    if fname:
        questions = _load_skill_file(fname)
        if questions:
            return questions, 'dedicated'

    if source == 'legacy_skill':
        bank = _load_legacy_bank()
        questions = bank.get('skills', {}).get(skill, {}).get('questions', [])
        if questions:
            return questions, 'legacy_skill'

    if source == 'legacy_category':
        bank = _load_legacy_bank()
        # Find the category
        skill_lower = skill.lower()
        for cat_name, cat_data in bank.get('categories', {}).items():
            match_list = [m.lower() for m in cat_data.get('match', [])]
            if skill_lower in match_list:
                questions = cat_data.get('questions', [])
                if questions:
                    return questions, f'legacy_category:{cat_name}'

    return [], None


def get_questions_for_skill(skill, level=DEFAULT_LEVEL, count=QUESTIONS_PER_TEST):
    """
    Return full question objects (including correct index) for a skill.

    Selection strategy:
    1. Try dedicated per-skill file first (highest quality).
    2. Fall back to legacy combined JSON (skill or category).
    3. If no questions exist at all, return an empty list (caller
       should display "test being prepared" message).

    Questions are randomized and mixed across difficulty levels
    to provide a varied testing experience.
    """
    pool, source = _collect_pool(skill)

    if not pool:
        return []

    # Separate by level
    by_level = {}
    for q in pool:
        lv = q.get('level', DEFAULT_LEVEL)
        by_level.setdefault(lv, []).append(q)

    # Build selection: prefer requested level, but mix in others
    selected = []
    requested = by_level.get(level, [])
    other_levels = [lv for lv in LEVELS if lv != level]
    other_pool = [q for lv in other_levels for q in by_level.get(lv, [])]

    if requested:
        take = min(count, len(requested))
        selected.extend(random.sample(requested, take))

    # Fill remaining from other levels
    remaining = count - len(selected)
    if remaining > 0 and other_pool:
        take = min(remaining, len(other_pool))
        selected.extend(random.sample(other_pool, take))

    # If still short, pull from entire pool (avoid duplicates)
    if len(selected) < count:
        ids_used = {q['id'] for q in selected}
        extras = [q for q in pool if q['id'] not in ids_used]
        if extras:
            take = min(count - len(selected), len(extras))
            selected.extend(random.sample(extras, take))

    random.shuffle(selected)
    return selected[:count]


def strip_answers(questions):
    """Remove correct answers before sending questions to the client."""
    return [
        {
            'id': q['id'],
            'question': q['question'],
            'options': q['options'],
            'level': q.get('level', DEFAULT_LEVEL),
        }
        for q in questions
    ]


def grade_test(skill, answers, level=DEFAULT_LEVEL):
    """
    Grade submitted answers against the question bank.
    answers: dict of { question_id: selected_index }
    Returns dict with score, passed, correct_count, total.
    """
    answer_key = _build_answer_key()

    correct = 0
    total = len(answers)
    for qid, selected in answers.items():
        if qid in answer_key and int(selected) == int(answer_key[qid]):
            correct += 1

    if total == 0:
        return {'score': 0, 'passed': False, 'correct_count': 0, 'total': 0}

    score = round((correct / total) * 100)
    return {
        'score': score,
        'passed': score >= int(PASS_THRESHOLD * 100),
        'correct_count': correct,
        'total': total,
    }


# ── user verification state ─────────────────────────────────────
def get_skill_verifications(user_data):
    """Return the skillVerifications map from user data."""
    if not user_data:
        return {}
    return user_data.get('skillVerifications', {}) or {}


def is_skill_verified(user_data, skill):
    """Check if a specific offered skill is verified."""
    verifications = get_skill_verifications(user_data)
    skill_info = verifications.get(_normalize_skill(skill), {})
    return skill_info.get('skillVerified', False)


def get_verified_offered_skills(user_data):
    """Return only verified offered skills (for public display)."""
    offered = user_data.get('offeredSkill', []) if user_data else []
    if not offered:
        return []
    return [s for s in offered if is_skill_verified(user_data, s)]


def get_unverified_offered_skills(user_data):
    """Return offered skills that still need verification."""
    offered = user_data.get('offeredSkill', []) if user_data else []
    if not offered:
        return []
    return [s for s in offered if not is_skill_verified(user_data, s)]


def needs_skill_verification(user_data):
    """True if user has offered skills pending verification."""
    return len(get_unverified_offered_skills(user_data)) > 0


def build_verification_status(user_data):
    """Build a summary of verification state for API responses."""
    offered = user_data.get('offeredSkill', []) if user_data else []
    verifications = get_skill_verifications(user_data)
    unverified = get_unverified_offered_skills(user_data)
    verified = get_verified_offered_skills(user_data)

    skills_detail = []
    for skill in offered:
        info = verifications.get(skill, {})
        skills_detail.append({
            'skill': skill,
            'skillVerified': info.get('skillVerified', False),
            'verificationScore': info.get('verificationScore'),
            'verificationLevel': info.get('verificationLevel', DEFAULT_LEVEL),
            'verificationDate': info.get('verificationDate'),
            'hasQuestions': has_questions_for_skill(skill),
        })

    return {
        'needsVerification': len(unverified) > 0,
        'unverifiedSkills': unverified,
        'verifiedSkills': verified,
        'totalOffered': len(offered),
        'skills': skills_detail,
    }


def save_verification_result(db, user_id, skill, grade_result, level=DEFAULT_LEVEL):
    """Persist verification result to Firestore user document."""
    user_ref = db.collection('users').document(user_id)
    user_doc = user_ref.get()
    user_data = user_doc.to_dict() if user_doc.exists else {}
    verifications = get_skill_verifications(user_data)

    existing = verifications.get(skill, {})
    attempts = existing.get('attempts', 0) + 1

    update_entry = {
        'skillVerified': grade_result['passed'],
        'verificationScore': grade_result['score'],
        'verificationLevel': level if grade_result['passed'] else existing.get('verificationLevel', DEFAULT_LEVEL),
        'lastAttemptAt': firestore.SERVER_TIMESTAMP,
        'attempts': attempts,
        'correctCount': grade_result['correct_count'],
        'totalQuestions': grade_result['total'],
    }

    if grade_result['passed']:
        update_entry['verificationDate'] = firestore.SERVER_TIMESTAMP

    verifications[skill] = {**existing, **update_entry}

    user_ref.set({
        'skillVerifications': verifications,
        'updatedAt': firestore.SERVER_TIMESTAMP,
    }, merge=True)

    return update_entry


def invalidate_skill_verification(db, user_id, skill):
    """Mark a skill as unverified (e.g. when user re-adds or edits skills)."""
    user_ref = db.collection('users').document(user_id)
    user_doc = user_ref.get()
    if not user_doc.exists:
        return

    user_data = user_doc.to_dict()
    verifications = get_skill_verifications(user_data)
    if skill in verifications:
        verifications[skill]['skillVerified'] = False
        user_ref.update({
            'skillVerifications': verifications,
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })
