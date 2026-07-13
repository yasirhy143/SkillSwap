# api_features.py - New Feature API Endpoints

from flask import Blueprint, request, session, jsonify
from .firebase_config import db
from .ai_helpers import (
    calculate_match_score,
    get_skill_recommendations,
    calculate_coins_earned,
    get_coins_level,
    check_achievements,
    calculate_trust_score,
    calculate_user_rank_score,
    generate_learning_roadmap,
    get_chatbot_recommendation,
)
from datetime import datetime, timedelta
from firebase_admin import firestore
import json
import uuid
import os

features_api = Blueprint('features_api', __name__, url_prefix='/api/features')


# ============================================================
# FEATURE 2: SMART SKILL MATCHING
# ============================================================

@features_api.route('/match/<target_user_id>', methods=['GET'])
def get_match_score(target_user_id):
    """Calculate AI-based match score with target user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        # Get current user
        current_user_doc = db.collection('users').document(user_id).get()
        if not current_user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        current_user = current_user_doc.to_dict()
        
        # Get target user
        target_user_doc = db.collection('users').document(target_user_id).get()
        if not target_user_doc.exists:
            return jsonify({'status': 'error', 'message': 'Target user not found'}), 404
        
        target_user = target_user_doc.to_dict()
        
        # Get skills
        current_skills = {s: s for s in current_user.get('offeredSkill', [])}
        target_skills = {s: s for s in target_user.get('requestedSkill', [])}
        
        # Calculate match
        user_rating = current_user.get('averageRating', 3.0)
        distance_km = 50  # Would calculate from actual location in production
        availability_match = True  # Would check actual availability
        
        match_score, reason = calculate_match_score(
            current_skills,
            target_skills,
            user_rating,
            distance_km,
            availability_match
        )
        
        return jsonify({
            'status': 'success',
            'data': {
                'match_score': match_score,
                'reason': reason,
                'common_skills': list(set(current_skills.keys()) & set(target_skills.keys())),
                'user_name': target_user.get('name', 'Unknown'),
                'user_rating': target_user.get('averageRating', 0),
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/recommendations', methods=['GET'])
def get_recommendations():
    """Get recommended skills and users for current user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        user_data = user_doc.to_dict()
        
        # Get current skills
        current_skills = user_data.get('offeredSkill', [])
        
        # Get skill recommendations
        skill_recommendations = get_skill_recommendations(current_skills)
        
        # Get user recommendations (users with skills user wants to learn)
        wanted_skills = user_data.get('requestedSkill', [])
        
        user_recommendations = []
        if wanted_skills:
            users_ref = db.collection('users').stream()
            for doc in users_ref:
                if doc.id == user_id:
                    continue
                
                other_user = doc.to_dict()
                other_skills = other_user.get('offeredSkill', [])
                
                common = set(other_skills) & set(wanted_skills)
                if common:
                    rating = other_user.get('averageRating', 0)
                    user_recommendations.append({
                        'user_id': doc.id,
                        'name': other_user.get('name', 'Unknown'),
                        'rating': rating,
                        'skills': list(common),
                        'profile_image': other_user.get('profileImage', ''),
                    })
        
        # Sort by rating
        user_recommendations.sort(key=lambda x: x['rating'], reverse=True)
        
        return jsonify({
            'status': 'success',
            'data': {
                'skill_recommendations': skill_recommendations[:5],
                'user_recommendations': user_recommendations[:10],
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 3: SKILL WALLET / COINS SYSTEM
# ============================================================

@features_api.route('/coins/balance', methods=['GET'])
def get_coins_balance():
    """Get current user's coin balance."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        user_data = user_doc.to_dict()
        coins = user_data.get('coins', 0)
        level = get_coins_level(coins)
        
        return jsonify({
            'status': 'success',
            'data': {
                'coins': coins,
                'level': level['level'],
                'color': level['color'],
                'benefits': level['benefits'],
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/coins/add', methods=['POST'])
def add_coins():
    """Add coins to user (admin endpoint or system event)."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        amount = int(data.get('amount', 0))
        reason = data.get('reason', 'reward')
        
        if amount <= 0:
            return jsonify({'status': 'error', 'message': 'Invalid amount'}), 400
        
        user_ref = db.collection('users').document(user_id)
        user_doc = user_ref.get()
        
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        current_coins = user_doc.to_dict().get('coins', 0)
        new_coins = current_coins + amount
        
        # Update coins
        user_ref.update({
            'coins': new_coins,
            'lastCoinUpdate': datetime.utcnow().isoformat(),
        })
        
        # Log transaction
        db.collection('coin_transactions').add({
            'user_id': user_id,
            'amount': amount,
            'reason': reason,
            'timestamp': datetime.utcnow().isoformat(),
            'balance_after': new_coins,
        })
        
        return jsonify({
            'status': 'success',
            'data': {
                'coins': new_coins,
                'amount_added': amount,
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 4: ACHIEVEMENT SYSTEM
# ============================================================

@features_api.route('/achievements', methods=['GET'])
def get_achievements():
    """Get user's achievements and badges."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        user_data = user_doc.to_dict()
        achievements = check_achievements(user_data)
        
        return jsonify({
            'status': 'success',
            'data': {
                'achievements': achievements,
                'total': len(achievements),
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 15: TRUST SCORE
# ============================================================

@features_api.route('/trust-score', methods=['GET'])
def get_trust_score():
    """Get current user's trust score."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        user_data = user_doc.to_dict()
        trust_score = calculate_trust_score(user_data)
        
        return jsonify({
            'status': 'success',
            'data': {
                'trust_score': trust_score,
                'level': 'Trusted' if trust_score >= 70 else 'Verified' if trust_score >= 50 else 'New Member',
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 14: LEARNING ROADMAPS
# ============================================================

@features_api.route('/roadmap/<skill>', methods=['GET'])
def get_roadmap(skill):
    """Get learning roadmap for a specific skill."""
    try:
        roadmap = generate_learning_roadmap(skill)
        
        return jsonify({
            'status': 'success',
            'data': {
                'skill': skill,
                'roadmap': roadmap,
                'estimated_duration_weeks': sum(step.get('duration_weeks', 0) for step in roadmap),
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 17: AI CHATBOT
# ============================================================

@features_api.route('/chatbot/ask', methods=['POST'])
def chatbot_ask():
    """Get AI chatbot response based on user query."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        query = data.get('message', '')
        
        if not query:
            return jsonify({'status': 'error', 'message': 'Query required'}), 400
        
        user_doc = db.collection('users').document(user_id).get()
        user_data = user_doc.to_dict() if user_doc.exists else {'name': 'User', 'offeredSkill': [], 'requestedSkill': []}
        
        # Gather platform context: real users with their skills
        platform_users = []
        for doc in db.collection('users').limit(50).stream():
            u = doc.to_dict()
            if doc.id != user_id:
                platform_users.append({
                    'name': u.get('name', 'User'),
                    'offeredSkill': u.get('offeredSkill', []),
                    'requestedSkill': u.get('requestedSkill', []),
                    'rating': u.get('averageRating', 0),
                    'userId': doc.id,
                })
        
        reply = get_chatbot_recommendation(query, user_data, platform_users)
        
        return jsonify({
            'status': 'success',
            'reply': reply
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 5: LEADERBOARD
# ============================================================

@features_api.route('/leaderboard', methods=['GET'])
def get_leaderboard():
    """Get leaderboard rankings."""
    period = request.args.get('period', 'overall')  # weekly, monthly, overall
    category = request.args.get('category', 'top_teachers')  # top_teachers, top_learners, top_helpers
    limit = int(request.args.get('limit', 10))
    
    try:
        users_ref = db.collection('users').stream()
        users_list = []
        
        for doc in users_ref:
            user_data = doc.to_dict()
            user_id = doc.id
            
            users_list.append({
                'user_id': user_id,
                'name': user_data.get('name', 'Unknown'),
                'avatar': user_data.get('profileImage', ''),
                'rating': user_data.get('averageRating', 0),
                'completed_swaps': len(user_data.get('completedSwaps', [])),
                'teaching_hours': user_data.get('teachingHours', 0),
                'coins': user_data.get('coins', 0),
                'rank_score': calculate_user_rank_score(user_data),
            })
        
        # Sort based on category
        if category == 'top_teachers':
            users_list.sort(key=lambda x: (x['teaching_hours'], x['rating']), reverse=True)
        elif category == 'top_learners':
            users_list.sort(key=lambda x: x['completed_swaps'], reverse=True)
        else:  # top_helpers
            users_list.sort(key=lambda x: x['rank_score'], reverse=True)
        
        leaderboard = users_list[:limit]
        
        # Add rank
        for i, user in enumerate(leaderboard, 1):
            user['rank'] = i
        
        return jsonify({
            'status': 'success',
            'data': {
                'period': period,
                'category': category,
                'leaderboard': leaderboard,
            }
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 23: REVIEWS & RATINGS SYSTEM
# ============================================================

@features_api.route('/reviews/<target_user_id>', methods=['GET'])
def get_user_reviews(target_user_id):
    """Get all reviews for a user."""
    try:
        reviews_ref = db.collection('reviews').where('revieweeId', '==', target_user_id).stream()
        reviews = []
        total_rating = 0

        for doc in reviews_ref:
            review = doc.to_dict()
            review['id'] = doc.id
            reviews.append(review)
            total_rating += review.get('rating', 0)

        avg_rating = round(total_rating / len(reviews), 2) if reviews else 0

        reviews.sort(key=lambda x: x.get('createdAt', ''), reverse=True)

        return jsonify({
            'status': 'success',
            'data': {
                'reviews': reviews,
                'average_rating': avg_rating,
                'total_reviews': len(reviews),
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/reviews', methods=['POST'])
def submit_review():
    """Submit a review for a user after completed swap."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        reviewee_id = data.get('revieweeId', '')
        swap_id = data.get('swapId', '')
        rating = data.get('rating')
        comment = data.get('comment', '').strip()

        if not reviewee_id or not swap_id or rating is None:
            return jsonify({'status': 'error', 'message': 'revieweeId, swapId, and rating are required'}), 400

        try:
            rating = int(rating)
        except (TypeError, ValueError):
            return jsonify({'status': 'error', 'message': 'Rating must be an integer'}), 400

        if rating < 1 or rating > 5:
            return jsonify({'status': 'error', 'message': 'Rating must be between 1 and 5'}), 400

        if reviewee_id == user_id:
            return jsonify({'status': 'error', 'message': 'You cannot review yourself'}), 400

        swap_query = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        swap_doc = None
        for doc in swap_query:
            swap_doc = doc
            break

        if not swap_doc:
            return jsonify({'status': 'error', 'message': 'Swap not found'}), 404

        swap_data = swap_doc.to_dict()
        if swap_data.get('status', '').lower() != 'completed':
            return jsonify({'status': 'error', 'message': 'Swap is not completed yet'}), 400

        is_participant = swap_data.get('fromUserId') == user_id or swap_data.get('toUserId') == user_id
        if not is_participant:
            return jsonify({'status': 'error', 'message': 'You are not a participant of this swap'}), 403

        existing_review = db.collection('reviews')\
            .where('swapId', '==', swap_id)\
            .where('reviewerId', '==', user_id)\
            .limit(1).stream()

        if len(list(existing_review)) > 0:
            return jsonify({'status': 'error', 'message': 'You have already reviewed this swap'}), 400

        review_id = str(uuid.uuid4())[:12].upper()
        reviewer_doc = db.collection('users').document(user_id).get()
        reviewer_name = reviewer_doc.to_dict().get('name', 'Anonymous') if reviewer_doc.exists else 'Anonymous'

        review_doc = {
            'reviewId': review_id,
            'reviewerId': user_id,
            'reviewerName': reviewer_name,
            'revieweeId': reviewee_id,
            'swapId': swap_id,
            'rating': rating,
            'comment': comment,
            'createdAt': firestore.SERVER_TIMESTAMP,
        }

        db.collection('reviews').document(review_id).set(review_doc)

        reviewee_ref = db.collection('users').document(reviewee_id)
        reviewee_doc = reviewee_ref.get()
        if reviewee_doc.exists:
            reviewee_data = reviewee_doc.to_dict()
            current_avg = reviewee_data.get('averageRating', 0)
            current_count = reviewee_data.get('reviewCount', 0)
            new_count = current_count + 1
            new_avg = round(((current_avg * current_count) + rating) / new_count, 2)

            reviewee_ref.update({
                'averageRating': new_avg,
                'reviewCount': new_count,
                'updatedAt': firestore.SERVER_TIMESTAMP,
            })

        return jsonify({
            'status': 'success',
            'data': {
                'reviewId': review_id,
                'rating': rating,
            }
        }), 201

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/reviews/check/<swap_id>', methods=['GET'])
def check_review_exists(swap_id):
    """Check if current user has already reviewed this swap."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        existing_review = db.collection('reviews')\
            .where('swapId', '==', swap_id)\
            .where('reviewerId', '==', user_id)\
            .limit(1).stream()

        has_reviewed = False
        for doc in existing_review:
            has_reviewed = True
            break

        return jsonify({
            'status': 'success',
            'data': {
                'has_reviewed': has_reviewed,
                'swap_id': swap_id,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 16: NOTIFICATIONS SYSTEM
# ============================================================

def create_notification(db, user_id, notification_type, title, message, data=None):
    """Helper function to create a notification."""
    try:
        notif_id = str(uuid.uuid4())[:12].upper()
        notif_doc = {
            'notificationId': notif_id,
            'userId': user_id,
            'type': notification_type,
            'title': title,
            'message': message,
            'data': data or {},
            'read': False,
            'createdAt': firestore.SERVER_TIMESTAMP,
        }
        db.collection('notifications').document(notif_id).set(notif_doc)
        return notif_id
    except Exception:
        return None


@features_api.route('/notifications', methods=['GET'])
def get_notifications():
    """Get notifications for current user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        limit = int(request.args.get('limit', 20))

        docs = list(db.collection('notifications').where('userId', '==', user_id).stream())

        notifications = []
        for doc in docs:
            notif = doc.to_dict()
            notif['id'] = doc.id
            notifications.append(notif)

        notifications.sort(key=lambda n: n.get('createdAt', ''), reverse=True)

        has_more = len(notifications) > limit
        notifications = notifications[:limit]

        return jsonify({
            'status': 'success',
            'data': {
                'notifications': notifications,
                'has_more': has_more,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/notifications/read', methods=['POST'])
def mark_notifications_read():
    """Mark notifications as read."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        notification_ids = data.get('notification_ids', [])

        if not notification_ids:
            unread_query = db.collection('notifications')\
                .where('userId', '==', user_id)\
                .where('read', '==', False)\
                .stream()

            batch = db.batch()
            count = 0
            for doc in unread_query:
                batch.update(doc.reference, {
                    'read': True,
                    'readAt': firestore.SERVER_TIMESTAMP,
                })
                count += 1
                if count >= 450:
                    batch.commit()
                    batch = db.batch()
                    count = 0
            if count > 0:
                batch.commit()

            return jsonify({
                'status': 'success',
                'message': 'All notifications marked as read',
            }), 200
        else:
            batch = db.batch()
            for notif_id in notification_ids:
                notif_ref = db.collection('notifications').document(notif_id)
                batch.update(notif_ref, {
                    'read': True,
                    'readAt': firestore.SERVER_TIMESTAMP,
                })
            batch.commit()

            return jsonify({
                'status': 'success',
                'message': f'{len(notification_ids)} notification(s) marked as read',
            }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/notifications/count', methods=['GET'])
def get_unread_notification_count():
    """Get count of unread notifications."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        docs = list(db.collection('notifications').where('userId', '==', user_id).stream())

        count = sum(1 for doc in docs if not doc.to_dict().get('read', True))

        return jsonify({
            'status': 'success',
            'data': {
                'unread_count': count,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 11: BOOKING CALENDAR
# ============================================================

@features_api.route('/availability/<user_id>', methods=['GET'])
def get_user_availability(user_id):
    """Get availability slots for a user."""
    try:
        availability_doc = db.collection('availability').document(user_id).get()

        weekly_schedule = {}
        booked_slots = []

        if availability_doc.exists:
            avail_data = availability_doc.to_dict()
            weekly_schedule = avail_data.get('weeklySchedule', {})

        bookings_ref = db.collection('bookings')\
            .where('teacherId', '==', user_id)\
            .where('status', 'in', ['pending', 'accepted'])\
            .stream()

        for doc in bookings_ref:
            booking = doc.to_dict()
            booking['id'] = doc.id
            booked_slots.append(booking)

        return jsonify({
            'status': 'success',
            'data': {
                'weekly_schedule': weekly_schedule,
                'booked_slots': booked_slots,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/availability', methods=['POST'])
def set_availability():
    """Set/update availability slots (teacher sets their schedule)."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        weekly_schedule = data.get('weekly_schedule', {})

        if not weekly_schedule:
            return jsonify({'status': 'error', 'message': 'weekly_schedule is required'}), 400

        valid_days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        for day in weekly_schedule:
            if day.lower() not in valid_days:
                return jsonify({'status': 'error', 'message': f'Invalid day: {day}'}), 400

        avail_ref = db.collection('availability').document(user_id)
        avail_ref.set({
            'userId': user_id,
            'weeklySchedule': weekly_schedule,
            'updatedAt': firestore.SERVER_TIMESTAMP,
        }, merge=True)

        return jsonify({
            'status': 'success',
            'data': {
                'weekly_schedule': weekly_schedule,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/bookings', methods=['POST'])
def create_booking():
    """Book a session with a teacher."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        teacher_id = data.get('teacherId', '')
        date = data.get('date', '')
        start_time = data.get('startTime', '')
        end_time = data.get('endTime', '')
        skill = data.get('skill', '')
        message = data.get('message', '')

        if not teacher_id or not date or not start_time or not end_time or not skill:
            return jsonify({
                'status': 'error',
                'message': 'teacherId, date, startTime, endTime, and skill are required'
            }), 400

        if teacher_id == user_id:
            return jsonify({'status': 'error', 'message': 'You cannot book yourself'}), 400

        teacher_doc = db.collection('users').document(teacher_id).get()
        if not teacher_doc.exists:
            return jsonify({'status': 'error', 'message': 'Teacher not found'}), 404

        conflicting_bookings = db.collection('bookings')\
            .where('teacherId', '==', teacher_id)\
            .where('date', '==', date)\
            .where('status', 'in', ['pending', 'accepted'])\
            .stream()

        for doc in conflicting_bookings:
            existing = doc.to_dict()
            existing_start = existing.get('startTime', '')
            existing_end = existing.get('endTime', '')
            if start_time < existing_end and end_time > existing_start:
                return jsonify({
                    'status': 'error',
                    'message': 'This time slot conflicts with an existing booking'
                }), 400

        student_doc = db.collection('users').document(user_id).get()
        student_name = student_doc.to_dict().get('name', 'Anonymous') if student_doc.exists else 'Anonymous'
        teacher_name = teacher_doc.to_dict().get('name', 'Anonymous') if teacher_doc.exists else 'Anonymous'

        booking_id = str(uuid.uuid4())[:12].upper()
        booking_doc = {
            'bookingId': booking_id,
            'teacherId': teacher_id,
            'teacherName': teacher_name,
            'studentId': user_id,
            'studentName': student_name,
            'date': date,
            'startTime': start_time,
            'endTime': end_time,
            'skill': skill,
            'message': message,
            'status': 'pending',
            'createdAt': firestore.SERVER_TIMESTAMP,
        }

        db.collection('bookings').document(booking_id).set(booking_doc)

        create_notification(
            db,
            teacher_id,
            'booking_request',
            'New Booking Request',
            f'{student_name} wants to book a {skill} session on {date} at {start_time}.',
            {'bookingId': booking_id, 'studentId': user_id}
        )

        return jsonify({
            'status': 'success',
            'data': {
                'bookingId': booking_id,
            }
        }), 201

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/bookings', methods=['GET'])
def get_my_bookings():
    """Get current user's bookings (as teacher or student)."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        status_filter = request.args.get('status', 'all')

        teacher_bookings = db.collection('bookings')\
            .where('teacherId', '==', user_id).stream()
        student_bookings = db.collection('bookings')\
            .where('studentId', '==', user_id).stream()

        bookings = []
        seen_ids = set()

        for doc in teacher_bookings:
            if doc.id not in seen_ids:
                booking = doc.to_dict()
                booking['id'] = doc.id
                booking['role'] = 'teacher'
                if status_filter == 'all' or booking.get('status') == status_filter:
                    bookings.append(booking)
                seen_ids.add(doc.id)

        for doc in student_bookings:
            if doc.id not in seen_ids:
                booking = doc.to_dict()
                booking['id'] = doc.id
                booking['role'] = 'student'
                if status_filter == 'all' or booking.get('status') == status_filter:
                    bookings.append(booking)
                seen_ids.add(doc.id)

        bookings.sort(key=lambda x: x.get('createdAt', ''), reverse=True)

        return jsonify({
            'status': 'success',
            'data': {
                'bookings': bookings,
                'total': len(bookings),
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/bookings/<booking_id>/status', methods=['POST'])
def update_booking_status(booking_id):
    """Accept/reject/cancel a booking."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        new_status = data.get('status', '').lower()

        allowed_statuses = ['accepted', 'rejected', 'cancelled']
        if new_status not in allowed_statuses:
            return jsonify({'status': 'error', 'message': f'Status must be one of: {allowed_statuses}'}), 400

        booking_ref = db.collection('bookings').document(booking_id)
        booking_doc = booking_ref.get()

        if not booking_doc.exists:
            return jsonify({'status': 'error', 'message': 'Booking not found'}), 404

        booking_data = booking_doc.to_dict()
        teacher_id = booking_data.get('teacherId', '')
        student_id = booking_data.get('studentId', '')

        if new_status in ['accepted', 'rejected']:
            if teacher_id != user_id:
                return jsonify({'status': 'error', 'message': 'Only the teacher can accept or reject bookings'}), 403
        elif new_status == 'cancelled':
            if user_id not in [teacher_id, student_id]:
                return jsonify({'status': 'error', 'message': 'You are not a participant of this booking'}), 403

        booking_ref.update({
            'status': new_status,
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })

        notify_user_id = student_id if new_status in ['accepted', 'rejected'] else teacher_id
        status_messages = {
            'accepted': 'accepted your booking',
            'rejected': 'rejected your booking',
            'cancelled': 'cancelled the booking',
        }

        if notify_user_id != user_id:
            create_notification(
                db,
                notify_user_id,
                'booking_update',
                f'Booking {new_status.title()}',
                status_messages[new_status],
                {'bookingId': booking_id}
            )

        return jsonify({
            'status': 'success',
            'data': {
                'bookingId': booking_id,
                'new_status': new_status,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 12: CERTIFICATES
# ============================================================

@features_api.route('/certificates', methods=['GET'])
def get_my_certificates():
    """Get all certificates for current user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        certs_ref = db.collection('certificates')\
            .where('recipientId', '==', user_id).stream()

        certificates = []
        for doc in certs_ref:
            cert = doc.to_dict()
            cert['id'] = doc.id
            certificates.append(cert)

        certs_ref2 = db.collection('certificates')\
            .where('teacherId', '==', user_id).stream()

        for doc in certs_ref2:
            cert = doc.to_dict()
            cert['id'] = doc.id
            cert['role'] = 'teacher'
            if not any(c.get('certificateId') == cert.get('certificateId') for c in certificates):
                certificates.append(cert)

        certificates.sort(key=lambda x: x.get('issuedDate', ''), reverse=True)

        return jsonify({
            'status': 'success',
            'data': {
                'certificates': certificates,
                'total': len(certificates),
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/certificates/generate', methods=['POST'])
def generate_certificate():
    """Generate a certificate for a completed swap."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        swap_id = data.get('swapId', '')

        if not swap_id:
            return jsonify({'status': 'error', 'message': 'swapId is required'}), 400

        swap_query = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        swap_doc = None
        for doc in swap_query:
            swap_doc = doc
            break

        if not swap_doc:
            return jsonify({'status': 'error', 'message': 'Swap not found'}), 404

        swap_data = swap_doc.to_dict()

        if swap_data.get('status', '').lower() != 'completed':
            return jsonify({'status': 'error', 'message': 'Swap is not completed yet'}), 400

        is_participant = swap_data.get('fromUserId') == user_id or swap_data.get('toUserId') == user_id
        if not is_participant:
            return jsonify({'status': 'error', 'message': 'You are not a participant of this swap'}), 403

        existing_cert = db.collection('certificates')\
            .where('swapId', '==', swap_id)\
            .where('recipientId', '==', user_id)\
            .limit(1).stream()

        if len(list(existing_cert)) > 0:
            return jsonify({'status': 'error', 'message': 'Certificate already exists for this swap'}), 400

        teacher_id = swap_data.get('toUserId', '')
        if swap_data.get('fromUserId') == user_id:
            teacher_id = swap_data.get('toUserId', '')
        else:
            teacher_id = swap_data.get('fromUserId', '')

        teacher_doc = db.collection('users').document(teacher_id).get()
        teacher_name = teacher_doc.to_dict().get('name', 'Anonymous') if teacher_doc.exists else 'Anonymous'

        skill = swap_data.get('offeredSkill', '') or swap_data.get('requestedSkill', '')

        cert_id = str(uuid.uuid4())[:12].upper()
        cert_doc = {
            'certificateId': cert_id,
            'swapId': swap_id,
            'recipientId': user_id,
            'teacherId': teacher_id,
            'teacherName': teacher_name,
            'skill': skill,
            'issuedDate': datetime.utcnow().isoformat(),
            'issuedAt': firestore.SERVER_TIMESTAMP,
            'qrCode': f'https://swapskills.com/verify/certificate/{cert_id}',
        }

        db.collection('certificates').document(cert_id).set(cert_doc)

        return jsonify({
            'status': 'success',
            'data': {
                'certificateId': cert_id,
                'skill': skill,
                'issuedDate': cert_doc['issuedDate'],
                'qrCode': cert_doc['qrCode'],
            }
        }), 201

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/certificates/<cert_id>/verify', methods=['GET'])
def verify_certificate(cert_id):
    """Verify a certificate by its ID (public endpoint)."""
    try:
        cert_doc = db.collection('certificates').document(cert_id).get()

        if not cert_doc.exists:
            return jsonify({
                'status': 'success',
                'data': {
                    'valid': False,
                    'message': 'Certificate not found',
                }
            }), 200

        cert = cert_doc.to_dict()
        cert['id'] = cert_doc.id

        recipient_doc = db.collection('users').document(cert.get('recipientId', '')).get()
        teacher_doc = db.collection('users').document(cert.get('teacherId', '')).get()

        recipient_name = recipient_doc.to_dict().get('name', 'Unknown') if recipient_doc.exists else 'Unknown'
        teacher_name = teacher_doc.to_dict().get('name', 'Unknown') if teacher_doc.exists else 'Unknown'

        return jsonify({
            'status': 'success',
            'data': {
                'valid': True,
                'certificate': {
                    'certificateId': cert.get('certificateId'),
                    'recipientName': recipient_name,
                    'teacherName': teacher_name,
                    'skill': cert.get('skill', ''),
                    'issuedDate': cert.get('issuedDate', ''),
                }
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 6: AI RESUME GENERATOR
# ============================================================

@features_api.route('/resume/generate', methods=['POST'])
def generate_resume():
    """Generate a professional resume from user profile data."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        user_data = user_doc.to_dict()

        resume_data = {
            'name': user_data.get('name', ''),
            'headline': user_data.get('headline', ''),
            'about': user_data.get('about', ''),
            'location': ', '.join(filter(None, [
                user_data.get('city', ''),
                user_data.get('state', ''),
                user_data.get('country', ''),
            ])),
            'email': user_data.get('email', ''),
            'phone': user_data.get('phone', ''),
            'website': user_data.get('website', ''),
            'linkedin': user_data.get('linkedin', ''),
            'github': user_data.get('github', ''),
            'skills': user_data.get('offeredSkill', []),
            'wanted_skills': user_data.get('requestedSkill', []),
            'experience': user_data.get('experience', []),
            'education': user_data.get('education', []),
            'certifications': user_data.get('certifications', []),
            'projects': user_data.get('projects', []),
            'languages': user_data.get('languages', []),
            'achievements': user_data.get('achievements', []),
            'stats': {
                'completed_swaps': user_data.get('completedSwapCount', 0),
                'teaching_hours': user_data.get('teachingHours', 0),
                'average_rating': user_data.get('averageRating', 0),
                'coins': user_data.get('coins', 0),
            },
        }

        return jsonify({
            'status': 'success',
            'data': resume_data,
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 7: AI PORTFOLIO GENERATOR
# ============================================================

@features_api.route('/portfolio/generate', methods=['POST'])
def generate_portfolio():
    """Generate portfolio data from user profile."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        user_data = user_doc.to_dict()

        portfolio_data = {
            'hero': {
                'name': user_data.get('name', ''),
                'headline': user_data.get('headline', ''),
                'photo_url': user_data.get('photo_url', ''),
                'location': ', '.join(filter(None, [
                    user_data.get('city', ''),
                    user_data.get('state', ''),
                    user_data.get('country', ''),
                ])),
            },
            'about': {
                'bio': user_data.get('about', ''),
                'website': user_data.get('website', ''),
                'email': user_data.get('email', ''),
                'social': {
                    'linkedin': user_data.get('linkedin', ''),
                    'twitter': user_data.get('twitter', ''),
                    'instagram': user_data.get('instagram', ''),
                    'github': user_data.get('github', ''),
                },
            },
            'skills': {
                'offered': user_data.get('offeredSkill', []),
                'wanted': user_data.get('requestedSkill', []),
                'languages': user_data.get('languages', []),
            },
            'projects': user_data.get('projects', []),
            'experience': user_data.get('experience', []),
            'education': user_data.get('education', []),
            'certifications': user_data.get('certifications', []),
            'contact': {
                'email': user_data.get('email', ''),
                'phone': user_data.get('phone', ''),
                'website': user_data.get('website', ''),
            },
        }

        return jsonify({
            'status': 'success',
            'data': portfolio_data,
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ============================================================
# FEATURE 18: ANALYTICS DASHBOARD
# ============================================================

def _is_admin():
    """Check if current user is an admin."""
    user_id = session.get('user_id')
    if not user_id:
        return False
    admin_ids = os.environ.get('ADMIN_USER_IDS', '')
    if not admin_ids:
        return False
    return user_id in [uid.strip() for uid in admin_ids.split(',') if uid.strip()]


@features_api.route('/analytics/overview', methods=['GET'])
def get_analytics_overview():
    """Get platform analytics (admin only)."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    if not _is_admin():
        return jsonify({'status': 'error', 'message': 'Admin access required'}), 403

    try:
        users_stream = list(db.collection('users').stream())
        swaps_stream = list(db.collection('swaps').stream())

        total_users = len(users_stream)

        now = datetime.utcnow()
        month_start = datetime(now.year, now.month, 1)
        active_users_this_month = 0
        for doc in users_stream:
            user_data = doc.to_dict()
            last_active = user_data.get('lastActive') or user_data.get('updatedAt')
            if last_active and hasattr(last_active, 'to_date'):
                if last_active.to_date() >= month_start:
                    active_users_this_month += 1

        total_swaps = len(swaps_stream)
        completed_swaps = sum(1 for d in swaps_stream if d.to_dict().get('status', '').lower() == 'completed')
        success_rate = round((completed_swaps / total_swaps * 100), 2) if total_swaps > 0 else 0

        skill_counts = {}
        for doc in users_stream:
            user_data = doc.to_dict()
            for skill in user_data.get('offeredSkill', []):
                skill_counts[skill] = skill_counts.get(skill, 0) + 1
        popular_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        monthly_swaps = {}
        for doc in swaps_stream:
            swap_data = doc.to_dict()
            created = swap_data.get('createdAt')
            if created and hasattr(created, 'to_date'):
                dt = created.to_date()
                key = dt.strftime('%Y-%m')
                monthly_swaps[key] = monthly_swaps.get(key, 0) + 1

        last_12_months = []
        for i in range(11, -1, -1):
            dt = now - timedelta(days=i * 30)
            key = dt.strftime('%Y-%m')
            last_12_months.append({
                'month': key,
                'count': monthly_swaps.get(key, 0),
            })

        user_growth = {}
        for doc in users_stream:
            user_data = doc.to_dict()
            created = user_data.get('createdAt') or user_data.get('signupDate')
            if created and hasattr(created, 'to_date'):
                key = created.to_date().strftime('%Y-%m')
                user_growth[key] = user_growth.get(key, 0) + 1

        return jsonify({
            'status': 'success',
            'data': {
                'total_users': total_users,
                'active_users_this_month': active_users_this_month,
                'total_swaps': total_swaps,
                'completed_swaps': completed_swaps,
                'success_rate': success_rate,
                'popular_skills': [{'skill': s, 'count': c} for s, c in popular_skills],
                'monthly_swaps': last_12_months,
                'user_growth': user_growth,
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@features_api.route('/analytics/charts', methods=['GET'])
def get_analytics_charts():
    """Get chart data for admin dashboard."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    if not _is_admin():
        return jsonify({'status': 'error', 'message': 'Admin access required'}), 403

    try:
        swaps_stream = list(db.collection('swaps').stream())
        users_stream = list(db.collection('users').stream())

        now = datetime.utcnow()

        swap_status_counts = {'pending': 0, 'accepted': 0, 'completed': 0, 'rejected': 0, 'cancelled': 0}
        monthly_registrations = {}
        day_of_week_counts = {
            'Monday': 0, 'Tuesday': 0, 'Wednesday': 0, 'Thursday': 0,
            'Friday': 0, 'Saturday': 0, 'Sunday': 0,
        }

        for doc in swaps_stream:
            swap_data = doc.to_dict()
            status = swap_data.get('status', 'pending').lower()
            swap_status_counts[status] = swap_status_counts.get(status, 0) + 1

        for doc in users_stream:
            user_data = doc.to_dict()
            created = user_data.get('createdAt') or user_data.get('signupDate')
            if created and hasattr(created, 'to_date'):
                dt = created.to_date()
                key = dt.strftime('%Y-%m')
                monthly_registrations[key] = monthly_registrations.get(key, 0) + 1

                day_name = dt.strftime('%A')
                day_of_week_counts[day_name] = day_of_week_counts.get(day_name, 0) + 1

        skill_counts = {}
        for doc in users_stream:
            user_data = doc.to_dict()
            for skill in user_data.get('offeredSkill', []):
                skill_counts[skill] = skill_counts.get(skill, 0) + 1
        top_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        last_12_months_reg = []
        for i in range(11, -1, -1):
            dt = now - timedelta(days=i * 30)
            key = dt.strftime('%Y-%m')
            last_12_months_reg.append({
                'month': key,
                'count': monthly_registrations.get(key, 0),
            })

        day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        activity_by_day = [{'day': d, 'count': day_of_week_counts.get(d, 0)} for d in day_order]

        return jsonify({
            'status': 'success',
            'data': {
                'swaps_by_status': {
                    'labels': list(swap_status_counts.keys()),
                    'values': list(swap_status_counts.values()),
                },
                'monthly_registrations': {
                    'labels': [m['month'] for m in last_12_months_reg],
                    'values': [m['count'] for m in last_12_months_reg],
                },
                'top_skills': {
                    'labels': [s[0] for s in top_skills],
                    'values': [s[1] for s in top_skills],
                },
                'activity_by_day': {
                    'labels': [d['day'] for d in activity_by_day],
                    'values': [d['count'] for d in activity_by_day],
                },
            }
        }), 200

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500
