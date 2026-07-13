"""
Skill Verification module for SwapSkills.

Handles question loading, test generation, scoring, and verification state
on user documents. Designed to support beginner / intermediate / advanced
levels in the future via verificationLevel.
"""

import json
import os
import random
from datetime import datetime

from firebase_admin import firestore

PASS_THRESHOLD = 0.70
DEFAULT_LEVEL = 'beginner'
QUESTIONS_PER_TEST = 8
LEVELS = ('beginner', 'intermediate', 'advanced')

_QUESTIONS_CACHE = None


def _questions_path():
    return os.path.join(
        os.path.dirname(__file__),
        'static', 'data', 'skill-verification-questions.json'
    )


def load_questions_bank():
    """Load and cache the skill verification question bank."""
    global _QUESTIONS_CACHE
    if _QUESTIONS_CACHE is not None:
        return _QUESTIONS_CACHE

    with open(_questions_path(), 'r', encoding='utf-8') as f:
        _QUESTIONS_CACHE = json.load(f)
    return _QUESTIONS_CACHE


def _normalize_skill(skill):
    return skill.strip() if skill else ''


def _resolve_skill_key(skill):
    """Map a skill name to a question-bank key (exact, alias, or category)."""
    bank = load_questions_bank()
    skill = _normalize_skill(skill)
    if not skill:
        return None

    skills_map = bank.get('skills', {})
    if skill in skills_map:
        return skill

    aliases = bank.get('aliases', {})
    if skill in aliases:
        return aliases[skill]

    skill_lower = skill.lower()
    for alias, target in aliases.items():
        if alias.lower() == skill_lower:
            return target

    for category, data in bank.get('categories', {}).items():
        match_list = [m.lower() for m in data.get('match', [])]
        if skill_lower in match_list:
            return f'category:{category}'

    return None


def get_questions_for_skill(skill, level=DEFAULT_LEVEL, count=QUESTIONS_PER_TEST):
    """
    Return full question objects (including correct index) for a skill.
    Falls back to category or default beginner questions.
    """
    bank = load_questions_bank()
    key = _resolve_skill_key(skill)
    pool = []

    if key and not key.startswith('category:'):
        pool = bank.get('skills', {}).get(key, {}).get('questions', [])
    elif key and key.startswith('category:'):
        category = key.split(':', 1)[1]
        pool = bank.get('categories', {}).get(category, {}).get('questions', [])

    if not pool:
        pool = bank.get('default', {}).get('questions', [])

    # Future-ready: filter by level when intermediate/advanced banks exist
    level_pool = [q for q in pool if q.get('level', DEFAULT_LEVEL) == level]
    if not level_pool:
        level_pool = pool

    selected = random.sample(level_pool, min(count, len(level_pool)))

    # Personalize default/generic questions with the skill name
    personalized = []
    for q in selected:
        q_copy = dict(q)
        q_copy['question'] = q_copy['question'].replace('{skill}', skill)
        for i, opt in enumerate(q_copy.get('options', [])):
            q_copy['options'][i] = opt.replace('{skill}', skill)
        personalized.append(q_copy)

    return personalized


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
    questions = get_questions_for_skill(skill, level=level, count=QUESTIONS_PER_TEST)
    # Re-fetch same IDs — use full bank lookup by ID for grading consistency
    bank = load_questions_bank()
    answer_key = {}

    def collect_questions():
        for skill_data in bank.get('skills', {}).values():
            for q in skill_data.get('questions', []):
                answer_key[q['id']] = q['correct']
        for cat_data in bank.get('categories', {}).values():
            for q in cat_data.get('questions', []):
                answer_key[q['id']] = q['correct']
        for q in bank.get('default', {}).get('questions', []):
            answer_key[q['id']] = q['correct']

    collect_questions()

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
