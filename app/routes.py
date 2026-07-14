import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import firestore
from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, Response
from .firebase_config import db
from . import site_config as site_cfg
from datetime import datetime
from functools import wraps
import random
from math import ceil
import uuid
import csv
import io
from .skill_verification import (
    get_questions_for_skill,
    strip_answers,
    grade_test,
    needs_skill_verification,
    build_verification_status,
    save_verification_result,
    get_verified_offered_skills,
    get_unverified_offered_skills,
    get_skill_verifications,
    is_skill_verified,
    invalidate_skill_verification,
    has_questions_for_skill,
    DEFAULT_LEVEL,
    PASS_THRESHOLD,
    QUESTIONS_PER_TEST,
)
from .notifications import (
    create_notification,
    notify_swap_request_sent,
    notify_swap_accepted,
    notify_swap_rejected,
    notify_swap_cancelled,
    notify_swap_completed,
)
from .auth import is_admin, set_user_role, get_user_role

main = Blueprint('main', __name__)


# ----------------------- Admin Decorators ------------------
def admin_required(f):
    """Decorator that restricts access to admin users only."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('main.login'))
        if not is_admin():
            return redirect(url_for('main.app'))
        return f(*args, **kwargs)
    return decorated_function


def admin_api_required(f):
    """Decorator for admin-only JSON API endpoints."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
        if not is_admin():
            return jsonify({'status': 'error', 'message': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function


def is_user_banned(user_id):
    """Check if a user is banned."""
    if not user_id:
        return False
    user_doc = db.collection('users').document(user_id).get()
    if not user_doc.exists:
        return False
    return user_doc.to_dict().get('banned', False)


def get_admin_stats():
    """Aggregate platform statistics for the admin dashboard."""
    users = list(db.collection('users').stream())
    swaps = list(db.collection('swaps').stream())

    swap_counts = {'pending': 0, 'accepted': 0, 'completed': 0, 'rejected': 0, 'cancelled': 0}
    for doc in swaps:
        status = doc.to_dict().get('status', 'pending').lower()
        swap_counts[status] = swap_counts.get(status, 0) + 1

    try:
        messages_count = len(list(db.collection('messages').limit(500).stream()))
    except Exception:
        messages_count = 0

    try:
        announcements_count = len(list(db.collection('announcements').stream()))
    except Exception:
        announcements_count = 0

    return {
        'total_users': len(users),
        'public_users': sum(1 for u in users if u.to_dict().get('profileVisibility', 'Public') == 'Public'),
        'banned_users': sum(1 for u in users if u.to_dict().get('banned', False)),
        'total_swaps': len(swaps),
        'total_messages': messages_count,
        'total_announcements': announcements_count,
        **{f'swap_{k}': v for k, v in swap_counts.items()},
    }


def format_admin_swap(doc):
    """Format a swap document for the admin dashboard."""
    swap = doc.to_dict()
    metadata = swap.get('metadata', {})
    created_at = swap.get('createdAt')
    return {
        'firestore_id': doc.id,
        'swapId': swap.get('swapId', doc.id),
        'fromUserId': swap.get('fromUserId', ''),
        'toUserId': swap.get('toUserId', ''),
        'fromUserName': metadata.get('fromUserName', 'Unknown'),
        'toUserName': metadata.get('toUserName', 'Unknown'),
        'offeredSkill': swap.get('offeredSkill', ''),
        'requestedSkill': swap.get('requestedSkill', ''),
        'message': swap.get('message', ''),
        'status': swap.get('status', 'pending'),
        'createdAt_formatted': format_swap_timestamp(created_at),
    }

# ----------------------- Helper ------------------
def generate_random_rating():
    value = round(random.uniform(1, 5), 1)
    return int(value) if value.is_integer() else value

# ---------------------- Landing Page --------------
@main.route('/')
def landing():
    """Landing page for non-authenticated users"""
    if session.get('user_id'):
        return redirect(url_for('main.app'))
    return render_template('landing.html')

# ------------------ Home Route (for backward compatibility) ------------------
@main.route('/home')
def home():
    """Redirect to app home for backward compatibility"""
    return redirect(url_for('main.app'))

@main.route('/reviews')
def reviews_page():
    """User reviews page."""
    return render_template('reviews.html')

# ------------------ App Home ------------------
@main.route('/app')
def app():
    """Main app page for authenticated users"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))

    if is_user_banned(user_id):
        session.clear()
        return redirect(url_for('main.login'))

    # Redirect to skill verification if offered skills are pending
    current_user_data = {}
    current_user_doc = db.collection('users').document(user_id).get()
    if current_user_doc.exists:
        current_user_data = current_user_doc.to_dict()
        if needs_skill_verification(current_user_data):
            return redirect(url_for('main.verify_skills_page'))
    
    query = request.args.get('q', '').strip().lower()
    page = int(request.args.get('page', 1))
    per_page = 12

    # Get total user count from Firebase
    users_ref = db.collection('users')
    total_users_query = users_ref.where('profileVisibility', '==', 'Public').stream()
    total_users = len(list(total_users_query))

    # Fetch ALL users from Firebase
    users_ref = db.collection('users').stream()
    user_data = []

    for doc in users_ref:
        user = doc.to_dict()
        user_id = doc.id

        # Skip users who are not public
        if user.get('profileVisibility', 'Public') != 'Public':
            continue

        # Get location data
        city = user.get('city', '')
        state = user.get('state', '')
        location = user.get('location', '')
        
        # Create display location
        if city and state:
            display_location = f"{city}, {state}"
        elif city:
            display_location = city
        elif location:
            display_location = location
        else:
            display_location = "Location not specified"

        # Get skills — show all offered skills, mark verified ones
        verified_offered = get_verified_offered_skills(user)
        all_offered = user.get('offeredSkill', [])
        
        # Use all offered skills for display (not just verified)
        offered_skills = [skill.lower() for skill in all_offered]
        requested_skills = [skill.lower() for skill in user.get('requestedSkill', [])]
        
        # Get user name
        user_name = user.get('name', '').lower()
        
        # Enhanced search functionality - ONLY search by name and offered skills
        matches_search = False
        if not query:
            matches_search = True  # Show all if no query
        else:
            # Search in user name
            if query in user_name:
                matches_search = True
            
            # Search in offered skills (EXACT MATCH or CONTAINS)
            for skill in offered_skills:
                if query in skill or query == skill:
                    matches_search = True
                    break
        
        # Only add user if they match the search criteria
        if matches_search:
            user_data.append({
                'name': user.get('name', 'Anonymous'),
                'photo_url': user.get('photo_url', '/static/default-profile.png'),
                'offeredSkill': all_offered,  # Show all offered skills
                'requestedSkill': user.get('requestedSkill', []),
                'skillVerifications': get_skill_verifications(user),
                'rating': generate_random_rating(),
                'user_id': doc.id,
                'city': city,
                'state': state,
                'location': location,
                'display_location': display_location,
                'availability': user.get('availability', '')
            })

    # Sort users by name
    user_data.sort(key=lambda x: x['name'])

    # Get AI recommendations for logged-in users
    ai_recommendations = []
    current_user_id = session.get('user_id')
    is_authenticated = bool(current_user_id)
    
    if current_user_id and current_user_data:
            wanted_skills = current_user_data.get('requestedSkill', [])
            
            for skill in wanted_skills:
                if not skill.strip():
                    continue
                    
                skill_users = db.collection('users').where('offeredSkill', 'array_contains', skill.strip()).stream()
                
                for doc in skill_users:
                    user = doc.to_dict()
                    rec_user_id = doc.id
                    
                    if (user.get('profileVisibility', 'Public') != 'Public' or 
                        rec_user_id == current_user_id or
                        not is_skill_verified(user, skill.strip()) or
                        any(rec['user_id'] == rec_user_id for rec in ai_recommendations)):
                        continue
                    
                    verified = get_verified_offered_skills(user)
                    
                    # Get location for recommendations too
                    city = user.get('city', '')
                    state = user.get('state', '')
                    location = user.get('location', '')
                    
                    if city and state:
                        display_location = f"{city}, {state}"
                    elif city:
                        display_location = city
                    elif location:
                        display_location = location
                    else:
                        display_location = "Location not specified"
                    
                    ai_recommendations.append({
                        'name': user.get('name', 'Anonymous'),
                        'photo_url': user.get('photo_url', '/static/default-profile.png'),
                        'offeredSkill': verified,
                        'requestedSkill': user.get('requestedSkill', []),
                        'skillVerifications': get_skill_verifications(user),
                        'rating': generate_random_rating(),
                        'user_id': rec_user_id,
                        'display_location': display_location
                    })
                    
                    if len(ai_recommendations) >= 6:
                        break
                
                if len(ai_recommendations) >= 6:
                    break

    # Pagination
    total_filtered_users = len(user_data)
    total_pages = ceil(total_filtered_users / per_page) if total_filtered_users > 0 else 1
    
    # Ensure page is within valid range
    if page < 1:
        page = 1
    elif page > total_pages and total_pages > 0:
        page = total_pages
    
    start = (page - 1) * per_page
    end = start + per_page
    paginated_users = user_data[start:end]

    return render_template(
        'index.html',
        swaps=paginated_users,
        current_page=page,
        total_pages=total_pages,
        query=query,
        total_users=total_users,
        ai_recommendations=ai_recommendations,
        is_authenticated=is_authenticated,
        search_results_count=total_filtered_users
    )

# ------------------ Admin Dashboard ------------------
@main.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard with users, swaps, stats, and announcements."""
    query = request.args.get('q', '').strip().lower()
    swap_status = request.args.get('swap_status', 'all').strip().lower()
    active_tab = request.args.get('tab', 'overview')

    users_ref = db.collection('users').stream()
    users = []

    for doc in users_ref:
        user = doc.to_dict()
        user_id = doc.id

        name = user.get('name', 'Anonymous').lower()
        offered = [s.lower() for s in user.get('offeredSkill', [])]
        requested = [s.lower() for s in user.get('requestedSkill', [])]

        if query:
            if query not in name and not any(query in s for s in offered) and not any(query in s for s in requested):
                continue

        city = user.get('city', '')
        state = user.get('state', '')
        if city and state:
            display_location = f"{city}, {state}"
        elif city:
            display_location = city
        else:
            display_location = user.get('location', 'Not specified')

        users.append({
            'user_id': user_id,
            'name': user.get('name', 'Anonymous'),
            'email': user.get('email', ''),
            'photo_url': user.get('photo_url', ''),
            'headline': user.get('headline', ''),
            'city': city,
            'state': state,
            'display_location': display_location,
            'offeredSkill': user.get('offeredSkill', []),
            'requestedSkill': user.get('requestedSkill', []),
            'availability': user.get('availability', ''),
            'languages': user.get('languages', []),
            'profileVisibility': user.get('profileVisibility', 'Public'),
            'about': user.get('about', ''),
            'phone': user.get('phone', ''),
            'banned': user.get('banned', False),
            'bannedReason': user.get('bannedReason', ''),
            'swapCount': user.get('swapCount', 0),
            'completedSwapCount': user.get('completedSwapCount', 0),
        })

    users.sort(key=lambda u: u['name'])

    swaps = []
    for doc in db.collection('swaps').stream():
        swap_row = format_admin_swap(doc)
        if swap_status != 'all' and swap_row['status'].lower() != swap_status:
            continue
        swaps.append(swap_row)
    swaps.sort(key=lambda s: s.get('createdAt_formatted', ''), reverse=True)

    announcements = []
    try:
        ann_stream = db.collection('announcements').order_by('createdAt', direction=firestore.Query.DESCENDING).stream()
    except Exception:
        ann_stream = db.collection('announcements').stream()

    for doc in ann_stream:
        ann = doc.to_dict()
        announcements.append({
            'id': doc.id,
            'title': ann.get('title', ''),
            'message': ann.get('message', ''),
            'type': ann.get('type', 'info'),
            'active': ann.get('active', True),
            'createdAt_formatted': format_swap_timestamp(ann.get('createdAt')),
            'createdBy': ann.get('createdByName', 'Admin'),
        })

    stats = get_admin_stats()

    return render_template(
        'admin.html',
        users=users,
        swaps=swaps,
        announcements=announcements,
        stats=stats,
        query=query,
        swap_status=swap_status,
        active_tab=active_tab,
        total_count=len(users),
    )


@main.route('/api/admin/users/<user_id>/ban', methods=['POST'])
@admin_api_required
def admin_ban_user(user_id):
    """Ban a user from the platform."""
    try:
        if user_id == session.get('user_id'):
            return jsonify({'status': 'error', 'message': 'Cannot ban yourself'}), 400

        data = request.get_json() or {}
        reason = data.get('reason', 'Violated platform policies').strip()

        user_ref = db.collection('users').document(user_id)
        if not user_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        admin_doc = db.collection('users').document(session['user_id']).get()
        admin_name = admin_doc.to_dict().get('name', 'Admin') if admin_doc.exists else 'Admin'

        user_ref.update({
            'banned': True,
            'bannedReason': reason,
            'bannedAt': firestore.SERVER_TIMESTAMP,
            'bannedBy': session['user_id'],
            'bannedByName': admin_name,
            'profileVisibility': 'Private',
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })

        return jsonify({'status': 'success', 'message': 'User banned successfully'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/users/<user_id>/unban', methods=['POST'])
@admin_api_required
def admin_unban_user(user_id):
    """Remove ban from a user."""
    try:
        user_ref = db.collection('users').document(user_id)
        if not user_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        user_ref.update({
            'banned': False,
            'bannedReason': '',
            'bannedAt': None,
            'bannedBy': '',
            'bannedByName': '',
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })

        return jsonify({'status': 'success', 'message': 'User unbanned successfully'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/users/<user_id>/visibility', methods=['POST'])
@admin_api_required
def admin_toggle_visibility(user_id):
    """Toggle a user's profile visibility."""
    try:
        data = request.get_json() or {}
        visibility = data.get('visibility', 'Public')

        if visibility not in ('Public', 'Private'):
            return jsonify({'status': 'error', 'message': 'Invalid visibility value'}), 400

        user_ref = db.collection('users').document(user_id)
        if not user_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        user_ref.update({
            'profileVisibility': visibility,
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })

        return jsonify({'status': 'success', 'message': f'Visibility set to {visibility}'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/users/<user_id>/delete', methods=['DELETE'])
@admin_api_required
def admin_delete_user(user_id):
    """Delete a user account."""
    try:
        if user_id == session.get('user_id'):
            return jsonify({'status': 'error', 'message': 'Cannot delete yourself'}), 400

        user_ref = db.collection('users').document(user_id)
        if not user_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        # Delete Firestore document
        user_ref.delete()

        # Delete Firebase Auth account
        try:
            firebase_auth.delete_user(user_id)
        except Exception:
            pass  # User may not have an Auth account

        return jsonify({'status': 'success', 'message': 'User deleted successfully'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/swaps/<swap_id>/status', methods=['POST'])
@admin_api_required
def admin_update_swap_status(swap_id):
    """Force-update a swap status."""
    try:
        data = request.get_json() or {}
        new_status = data.get('status', '').lower()

        allowed = ('pending', 'accepted', 'rejected', 'completed', 'cancelled')
        if new_status not in allowed:
            return jsonify({'status': 'error', 'message': 'Invalid status'}), 400

        swap_ref = None
        swap_query = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        for doc in swap_query:
            swap_ref = doc.reference
            break

        if not swap_ref:
            swap_ref = db.collection('swaps').document(swap_id)
            if not swap_ref.get().exists:
                return jsonify({'status': 'error', 'message': 'Swap not found'}), 404

        swap_ref.update({
            'status': new_status,
            'updatedAt': firestore.SERVER_TIMESTAMP,
            'adminOverride': True,
            'adminOverrideBy': session.get('user_id'),
        })

        return jsonify({'status': 'success', 'message': f'Swap marked as {new_status}'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/swaps/<swap_id>/delete', methods=['DELETE'])
@admin_api_required
def admin_delete_swap(swap_id):
    """Delete a swap request."""
    try:
        swap_ref = None
        swap_query = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        for doc in swap_query:
            swap_ref = doc.reference
            break

        if not swap_ref:
            swap_ref = db.collection('swaps').document(swap_id)
            if not swap_ref.get().exists:
                return jsonify({'status': 'error', 'message': 'Swap not found'}), 404

        swap_ref.delete()
        return jsonify({'status': 'success', 'message': 'Swap deleted successfully'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/announcements', methods=['POST'])
@admin_api_required
def admin_create_announcement():
    """Create a platform-wide announcement."""
    try:
        data = request.get_json() or {}
        title = data.get('title', '').strip()
        message = data.get('message', '').strip()
        ann_type = data.get('type', 'info')
        broadcast = data.get('broadcast', False)

        if not title or not message:
            return jsonify({'status': 'error', 'message': 'Title and message are required'}), 400

        admin_doc = db.collection('users').document(session['user_id']).get()
        admin_name = admin_doc.to_dict().get('name', 'Admin') if admin_doc.exists else 'Admin'

        ann_ref = db.collection('announcements').document()
        ann_ref.set({
            'title': title,
            'message': message,
            'type': ann_type,
            'active': True,
            'createdAt': firestore.SERVER_TIMESTAMP,
            'createdBy': session['user_id'],
            'createdByName': admin_name,
        })

        if broadcast:
            users = db.collection('users').stream()
            batch = db.batch()
            count = 0
            for user_doc in users:
                if user_doc.id == session['user_id']:
                    continue
                if user_doc.to_dict().get('banned', False):
                    continue
                msg_ref = db.collection('messages').document()
                batch.set(msg_ref, {
                    'senderId': session['user_id'],
                    'receiverId': user_doc.id,
                    'content': f"📢 {title}: {message}",
                    'timestamp': firestore.SERVER_TIMESTAMP,
                    'read': False,
                    'type': 'announcement',
                    'senderName': 'SkillSwap Admin',
                    'receiverName': user_doc.to_dict().get('name', 'User'),
                })
                count += 1
                if count >= 400:
                    batch.commit()
                    batch = db.batch()
                    count = 0
            if count > 0:
                batch.commit()

        return jsonify({'status': 'success', 'message': 'Announcement published', 'id': ann_ref.id})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/announcements/<ann_id>/toggle', methods=['POST'])
@admin_api_required
def admin_toggle_announcement(ann_id):
    """Activate or deactivate an announcement."""
    try:
        ann_ref = db.collection('announcements').document(ann_id)
        ann_doc = ann_ref.get()
        if not ann_doc.exists:
            return jsonify({'status': 'error', 'message': 'Announcement not found'}), 404

        current = ann_doc.to_dict().get('active', True)
        ann_ref.update({'active': not current})
        return jsonify({'status': 'success', 'message': 'Announcement updated'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/announcements/<ann_id>/delete', methods=['DELETE'])
@admin_api_required
def admin_delete_announcement(ann_id):
    """Delete an announcement."""
    try:
        ann_ref = db.collection('announcements').document(ann_id)
        if not ann_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'Announcement not found'}), 404
        ann_ref.delete()
        return jsonify({'status': 'success', 'message': 'Announcement deleted'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/export/<export_type>')
@admin_api_required
def admin_export(export_type):
    """Export users or swaps as CSV."""
    try:
        output = io.StringIO()
        writer = csv.writer(output)

        if export_type == 'users':
            writer.writerow([
                'User ID', 'Name', 'Email', 'Location', 'Offered Skills',
                'Requested Skills', 'Visibility', 'Banned', 'Swap Count', 'Completed Swaps'
            ])
            for doc in db.collection('users').stream():
                u = doc.to_dict()
                city = u.get('city', '')
                state = u.get('state', '')
                location = f"{city}, {state}" if city and state else (city or u.get('location', ''))
                writer.writerow([
                    doc.id,
                    u.get('name', ''),
                    u.get('email', ''),
                    location,
                    '; '.join(u.get('offeredSkill', [])),
                    '; '.join(u.get('requestedSkill', [])),
                    u.get('profileVisibility', 'Public'),
                    u.get('banned', False),
                    u.get('swapCount', 0),
                    u.get('completedSwapCount', 0),
                ])
            filename = 'swapskills_users.csv'

        elif export_type == 'swaps':
            writer.writerow([
                'Swap ID', 'From User', 'To User', 'Offered Skill',
                'Requested Skill', 'Status', 'Message', 'Created'
            ])
            for doc in db.collection('swaps').stream():
                s = format_admin_swap(doc)
                writer.writerow([
                    s['swapId'], s['fromUserName'], s['toUserName'],
                    s['offeredSkill'], s['requestedSkill'], s['status'],
                    s['message'], s['createdAt_formatted'],
                ])
            filename = 'swapskills_swaps.csv'
        else:
            return jsonify({'status': 'error', 'message': 'Invalid export type'}), 400

        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/users/<user_id>/role', methods=['POST'])
@admin_api_required
def admin_set_user_role(user_id):
    """Set a user's role (admin or user)."""
    try:
        data = request.get_json() or {}
        role = data.get('role', 'user').strip().lower()

        if role not in ('admin', 'user'):
            return jsonify({'status': 'error', 'message': 'Invalid role. Must be "admin" or "user".'}), 400

        user_ref = db.collection('users').document(user_id)
        if not user_ref.get().exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        if user_id == session.get('user_id') and role != 'admin':
            return jsonify({'status': 'error', 'message': 'Cannot remove your own admin role'}), 400

        set_user_role(user_id, role)

        return jsonify({'status': 'success', 'message': f'User role set to {role}', 'role': role})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/admin/check-role', methods=['GET'])
@admin_api_required
def admin_check_role():
    """Check admin status of current user (for debugging)."""
    user_id = session.get('user_id')
    from .auth import get_user_role
    role = get_user_role(user_id)
    return jsonify({'status': 'success', 'user_id': user_id, 'role': role, 'is_admin': is_admin()})


@main.route('/api/announcements')
def api_public_announcements():
    """Get active platform announcements for all users."""
    try:
        announcements = []
        for doc in db.collection('announcements').where('active', '==', True).stream():
            ann = doc.to_dict()
            announcements.append({
                'id': doc.id,
                'title': ann.get('title', ''),
                'message': ann.get('message', ''),
                'type': ann.get('type', 'info'),
            })
        return jsonify({'status': 'success', 'announcements': announcements[:5]})
    except Exception as e:
        return jsonify({'status': 'success', 'announcements': []})

# ------------------ Enhanced Search API Endpoint ------------------
@main.route('/api/search_users', methods=['GET'])
def api_search_users():
    """API endpoint for searching users across entire database"""
    try:
        query = request.args.get('q', '').strip().lower()
        users_ref = db.collection('users').stream()
        
        search_results = []
        
        for doc in users_ref:
            user = doc.to_dict()
            user_id = doc.id

            if user.get('profileVisibility', 'Public') != 'Public':
                continue

            # Get user name and skills
            user_name = user.get('name', '').lower()
            offered_skills = [skill.lower() for skill in user.get('offeredSkill', [])]
            
            # Check if matches search query
            matches = False
            if not query:
                matches = True
            else:
                # Search in user name
                if query in user_name:
                    matches = True
                
                # Search in offered skills
                if not matches:
                    for skill in offered_skills:
                        if query in skill or query == skill:
                            matches = True
                            break
            
            if matches:
                # Get location
                city = user.get('city', '')
                state = user.get('state', '')
                if city and state:
                    display_location = f"{city}, {state}"
                elif city:
                    display_location = city
                else:
                    display_location = user.get('location', 'Location not specified')
                
                search_results.append({
                    'name': user.get('name', 'Anonymous'),
                    'photo_url': user.get('photo_url', '/static/default-profile.png'),
                    'offeredSkill': user.get('offeredSkill', []),
                    'requestedSkill': user.get('requestedSkill', []),
                    'rating': generate_random_rating(),
                    'user_id': user_id,
                    'display_location': display_location
                })
        
        return jsonify({
            'status': 'success',
            'count': len(search_results),
            'results': search_results[:10]  # Limit to 10 results for performance
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

# ------------------ Auth Routes ------------------
@main.route('/login')
def login():
    if session.get('user_id'):
        return redirect(url_for('main.app'))
    return render_template('signin.html')

@main.route('/signup')
def signup():
    if session.get('user_id'):
        return redirect(url_for('main.app'))
    return render_template('signup.html')

@main.route('/verify-email')
def verify_email():
    """Email verification page - prompts user to verify before accessing the app."""
    if session.get('user_id'):
        return redirect(url_for('main.app'))
    return render_template('verify_email.html', email=request.args.get('email', ''))

@main.route('/handle-verification')
def handle_verification():
    """Handle email verification via deep link (handleCodeInApp mode)."""
    return render_template('handle_verification.html')

@main.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('main.landing'))

@main.route('/set-session', methods=['POST'])
def set_session():
    try:
        data = request.get_json()
        id_token = data.get('idToken')
        
        if not id_token:
            return jsonify({'status': 'error', 'error': 'No ID token provided'}), 401

        # Verify the Firebase ID token
        try:
            decoded_token = firebase_auth.verify_id_token(id_token)
        except Exception:
            return jsonify({'status': 'error', 'error': 'Invalid or expired token'}), 401

        user_id = decoded_token['uid']

        if is_user_banned(user_id):
            user_doc = db.collection('users').document(user_id).get()
            reason = user_doc.to_dict().get('bannedReason', 'Your account has been suspended.') if user_doc.exists else 'Your account has been suspended.'
            return jsonify({'status': 'error', 'error': f'Account banned: {reason}', 'banned': True}), 403

        # Check if account is deactivated
        user_doc = db.collection('users').document(user_id).get()
        if user_doc.exists and user_doc.to_dict().get('deactivated'):
            return jsonify({'status': 'error', 'error': 'Your account is deactivated. Please contact support to reactivate.', 'deactivated': True}), 403
        
        # Set session
        session['user_id'] = user_id
        session['logged_in'] = True
        
        return jsonify({'status': 'success', 'message': 'Session set successfully'})
        
    except Exception as e:
        print(f"Session error: {str(e)}")
        return jsonify({'status': 'error', 'error': str(e)}), 500

# ------------------ Profile Routes ------------------
@main.route('/profile')
def profile():
    """User profile page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    
    # Get user data from Firestore
    user_doc = db.collection('users').document(user_id).get()
    
    if user_doc.exists:
        user_data = user_doc.to_dict()
        user_data['id'] = user_id
        
        # Check if account is deactivated
        if user_data.get('deactivated'):
            session.clear()
            return redirect(url_for('main.login'))
        
        # Initialize new fields if they don't exist
        default_fields = {
            'headline': '',
            'about': '',
            'country': 'India',
            'email': '',
            'phone': '',
            'website': '',
            'languages': [],
            'education': [],
            'experience': [],
            'certifications': [],
            'projects': [],
            'achievements': [],
            'skills': [],
            'skillVerifications': {}
        }
        
        # Add any missing default fields
        for field, default_value in default_fields.items():
            if field not in user_data:
                user_data[field] = default_value
        
        # Add verification status
        user_data['verificationStatus'] = build_verification_status(user_data)
        
        # Check if user has no skills - this might be a new user
        has_skills = user_data.get('offeredSkill') and len(user_data['offeredSkill']) > 0
        user_data['isNewUser'] = not has_skills
        user_data['id'] = user_id
                
    else:
        user_data = {
            'id': user_id,
            'headline': '',
            'about': '',
            'country': 'India',
            'email': '',
            'phone': '',
            'website': '',
            'languages': [],
            'education': [],
            'experience': [],
            'certifications': [],
            'projects': [],
            'achievements': [],
            'skills': []
        }
    
    return render_template('profile.html', user_data=user_data)

# NEW ROUTE: Save extended profile data via AJAX
@main.route('/save-extended-profile', methods=['POST'])
def save_extended_profile():
    """Save extended profile data via AJAX"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
        
        data = request.get_json()
        
        # Extract all fields from the request
        update_data = {
            # Personal Info
            'name': data.get('name', ''),
            'headline': data.get('headline', ''),
            'about': data.get('about', ''),
            'city': data.get('city', ''),
            'state': data.get('state', ''),
            'country': data.get('country', 'India'),
            'availability': data.get('availability', 'Flexible'),
            'email': data.get('email', ''),
            'phone': data.get('phone', ''),
            'website': data.get('website', ''),
            'photo_url': data.get('photo_url', ''),
            
            # Social Links
            'linkedin': data.get('linkedin', ''),
            'twitter': data.get('twitter', ''),
            'instagram': data.get('instagram', ''),
            'github': data.get('github', ''),
            
            # Skills
            'offeredSkill': data.get('offeredSkill', []),
            'requestedSkill': data.get('requestedSkill', []),
            
            # New Sections
            'languages': data.get('languages', []),
            'education': data.get('education', []),
            'experience': data.get('experience', []),
            'certifications': data.get('certifications', []),
            'projects': data.get('projects', []),
            'achievements': data.get('achievements', []),
            'skills': data.get('skills', []),
            
            # Timestamp
            'updatedAt': firestore.SERVER_TIMESTAMP
        }
        
        # Get current user data to check for skill changes
        user_doc = db.collection('users').document(user_id).get()
        current_offered_skills = []
        if user_doc.exists:
            current_data = user_doc.to_dict()
            current_offered_skills = current_data.get('offeredSkill', [])
        
        new_offered_skills = data.get('offeredSkill', [])
        
        # Invalidate verification for removed or modified skills
        skills_to_invalidate = set(current_offered_skills) - set(new_offered_skills)
        for skill in skills_to_invalidate:
            invalidate_skill_verification(db, user_id, skill)
        
        # Update in Firestore
        db.collection('users').document(user_id).set(update_data, merge=True)
        
        # Check if this is a new user adding their first skills
        if new_offered_skills and len(new_offered_skills) > 0 and len(current_offered_skills) == 0:
            return jsonify({
                'status': 'success', 
                'message': 'Profile updated successfully',
                'redirect_to_verification': True
            })
        
        return jsonify({
            'status': 'success', 
            'message': 'Profile updated successfully'
        })
        
    except Exception as e:
        print(f"Error saving extended profile: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# NEW ROUTE: Get user data for AJAX requests
@main.route('/api/user-data')
def api_user_data():
    """Get user data for AJAX requests"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

        user_doc = db.collection('users').document(user_id).get()

        if user_doc.exists:
            user_data = user_doc.to_dict()
            user_data['user_id'] = user_id
            return jsonify({
                'status': 'success',
                'data': user_data
            })
        else:
            return jsonify({
                'status': 'success',
                'data': {'user_id': user_id}
            })

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ------------------ Skill Verification Routes ------------------
@main.route('/verify-skills')
def verify_skills_page():
    """Skill verification page for users to verify their offered skills"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    
    # Get user data
    user_doc = db.collection('users').document(user_id).get()
    if not user_doc.exists:
        return redirect(url_for('main.profile'))
    
    user_data = user_doc.to_dict()
    
    # Get verification status
    verification_status = build_verification_status(user_data)
    
    # If no skills need verification, redirect to profile
    if not verification_status['needsVerification']:
        return redirect(url_for('main.profile'))
    
    return render_template('verify_skills.html', 
                          user_data=user_data,
                          verification_status=verification_status)


@main.route('/api/verification/questions', methods=['GET'])
def api_get_verification_questions():
    """Get verification questions for a specific skill"""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    skill = request.args.get('skill')
    if not skill:
        return jsonify({'status': 'error', 'message': 'Skill parameter required'}), 400
    
    try:
        if not has_questions_for_skill(skill):
            return jsonify({
                'status': 'unavailable',
                'skill': skill,
                'message': f'This skill verification test is currently being prepared. Please check back later.',
                'questions': [],
                'total_questions': 0,
                'pass_threshold': int(PASS_THRESHOLD * 100)
            })

        questions = get_questions_for_skill(skill, level=DEFAULT_LEVEL, count=QUESTIONS_PER_TEST)
        questions_without_answers = strip_answers(questions)
        
        return jsonify({
            'status': 'success',
            'skill': skill,
            'questions': questions_without_answers,
            'total_questions': len(questions_without_answers),
            'pass_threshold': int(PASS_THRESHOLD * 100)
        })
    except Exception as e:
        print(f"Error getting questions: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/verification/submit', methods=['POST'])
def api_submit_verification():
    """Submit skill verification test answers"""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        skill = data.get('skill')
        answers = data.get('answers', {})
        
        if not skill or not answers:
            return jsonify({'status': 'error', 'message': 'Skill and answers required'}), 400
        
        # Grade the test
        grade_result = grade_test(skill, answers, level=DEFAULT_LEVEL)
        
        # Save result to Firestore
        save_verification_result(db, user_id, skill, grade_result, level=DEFAULT_LEVEL)
        
        return jsonify({
            'status': 'success',
            'result': grade_result
        })
    except Exception as e:
        print(f"Error submitting verification: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/verification/status')
def api_verification_status():
    """Get current user's verification status"""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        user_data = user_doc.to_dict()
        verification_status = build_verification_status(user_data)
        
        return jsonify({
            'status': 'success',
            'verification': verification_status
        })
    except Exception as e:
        print(f"Error getting verification status: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@main.route('/api/verification/skip', methods=['POST'])
def api_skip_verification():
    """Skip verification for now (allows user to proceed without verification)"""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        return jsonify({
            'status': 'success',
            'message': 'Verification skipped. You can verify your skills later from your profile.'
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# Existing route - keep unchanged
@main.route('/edit-profile', methods=['GET', 'POST'])
def edit_profile():
    """Edit user profile - OLD VERSION (keep for backward compatibility)"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    
    if request.method == 'POST':
        # Handle profile update
        name = request.form.get('name')
        offered_skills = request.form.get('offeredSkill', '').split(',')
        requested_skills = request.form.get('requestedSkill', '').split(',')
        location = request.form.get('location', '')
        city = request.form.get('city', '')
        state = request.form.get('state', '')
        availability = request.form.get('availability', '')
        profile_visibility = request.form.get('profileVisibility', 'Public')
        
        # Clean up skills (remove empty strings and strip whitespace)
        offered_skills = [skill.strip() for skill in offered_skills if skill.strip()]
        requested_skills = [skill.strip() for skill in requested_skills if skill.strip()]
        
        # Get current user data to check for skill changes
        user_doc = db.collection('users').document(user_id).get()
        current_offered_skills = []
        if user_doc.exists:
            current_data = user_doc.to_dict()
            current_offered_skills = current_data.get('offeredSkill', [])
        
        # Invalidate verification for removed skills
        skills_to_invalidate = set(current_offered_skills) - set(offered_skills)
        for skill in skills_to_invalidate:
            invalidate_skill_verification(db, user_id, skill)
        
        update_data = {
            'name': name,
            'offeredSkill': offered_skills,
            'requestedSkill': requested_skills,
            'location': location,
            'city': city,
            'state': state,
            'availability': availability,
            'profileVisibility': profile_visibility,
            'updatedAt': firestore.SERVER_TIMESTAMP
        }
        
        # Update in Firestore
        db.collection('users').document(user_id).update(update_data)
        
        return redirect(url_for('main.profile'))
    
    # GET request - load current user data
    user_doc = db.collection('users').document(user_id).get()
    user_data = user_doc.to_dict() if user_doc.exists else {}
    
    return render_template('edit_profile.html', user_data=user_data)

# ------------------ Helper Functions for Swaps ------------------
def generate_swap_id():
    """Generate unique sequential swap ID"""
    try:
        counter_ref = db.collection('swap_counters').document('swap_counter')
        
        # Get current counter value
        counter = counter_ref.get()
        if counter.exists:
            new_count = counter.get('count', 0) + 1
        else:
            new_count = 1
        
        # Update counter
        counter_ref.set({
            'count': new_count,
            'lastUpdated': firestore.SERVER_TIMESTAMP
        })
        
        return f"SWP{new_count:06d}"
        
    except Exception as e:
        # Fallback to UUID if transaction fails
        print(f"Error generating sequential ID: {str(e)}")
        return f"SWP{uuid.uuid4().hex[:8].upper()}"

def format_swap_timestamp(timestamp):
    """Format Firestore timestamp to human-readable format"""
    if not timestamp:
        return "Recently"
    
    try:
        # Handle Firestore timestamp
        if hasattr(timestamp, 'to_date'):
            dt = timestamp.to_date()
        elif hasattr(timestamp, 'seconds'):
            dt = datetime.fromtimestamp(timestamp.seconds)
        elif isinstance(timestamp, datetime):
            dt = timestamp
        else:
            return "Recently"
        
        # Format: "Dec 4, 2025 at 3:33 AM"
        return dt.strftime('%b %d, %Y at %I:%M %p')
        
    except Exception as e:
        print(f"Error formatting timestamp: {str(e)}")
        return "Recently"

def get_relative_time(dt):
    """Convert datetime to relative time string"""
    from datetime import datetime
    now = datetime.now()
    
    # If dt is a Firestore timestamp, convert to datetime
    if hasattr(dt, 'to_date'):
        dt = dt.to_date()
    
    diff = now - dt
    
    seconds = diff.total_seconds()
    minutes = seconds // 60
    hours = minutes // 60
    days = hours // 24
    
    if days > 365:
        years = int(days // 365)
        return f"{years} year{'s' if years > 1 else ''} ago"
    elif days > 30:
        months = int(days // 30)
        return f"{months} month{'s' if months > 1 else ''} ago"
    elif days > 0:
        return f"{int(days)} day{'s' if days > 1 else ''} ago"
    elif hours > 0:
        return f"{int(hours)} hour{'s' if hours > 1 else ''} ago"
    elif minutes > 0:
        return f"{int(minutes)} minute{'s' if minutes > 1 else ''} ago"
    else:
        return "just now"

# ------------------ Swap Routes ------------------
@main.route('/request_swap/<target_user_id>', methods=['GET', 'POST'])
def request_swap(target_user_id):
    """Request a skill swap with another user"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return redirect(url_for('main.login'))

    try:
        current_user_doc = db.collection('users').document(current_user_id).get()
        current_user_data = current_user_doc.to_dict() if current_user_doc.exists else {}

        target_user_doc = db.collection('users').document(target_user_id).get()
        target_user_data = target_user_doc.to_dict() if target_user_doc.exists else {}

        if not target_user_data:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        if request.method == 'POST':
            # Get form data
            if request.is_json:
                data = request.get_json()
                your_skill = data.get('your_skill', '')
                their_skill = data.get('their_skill', '')
                message = data.get('message', '')
            else:
                your_skill = request.form.get('your_skill', '')
                their_skill = request.form.get('their_skill', '')
                message = request.form.get('message', '')
            
            if not your_skill or not their_skill:
                if request.is_json:
                    return jsonify({'status': 'error', 'message': 'Please select both skills'}), 400
                return redirect(url_for('main.request_swap', target_user_id=target_user_id))

            # Check for duplicate pending swap request between these users
            existing_docs = list(db.collection('swaps')
                .where('fromUserId', '==', current_user_id)
                .where('toUserId', '==', target_user_id)
                .stream())
            has_pending = any(d.to_dict().get('status') == 'pending' for d in existing_docs)
            if has_pending:
                msg = 'You already have a pending swap request with this user.'
                if request.is_json:
                    return jsonify({'status': 'error', 'message': msg}), 409
                return redirect(url_for('main.see_request', view='my_requests'))

            # Generate swap ID
            swap_id = generate_swap_id()
            
            # Create swap document
            swap_data = {
                'swapId': swap_id,
                'fromUserId': current_user_id,
                'toUserId': target_user_id,
                'offeredSkill': your_skill,
                'requestedSkill': their_skill,
                'message': message,
                'status': 'pending',
                'createdAt': firestore.SERVER_TIMESTAMP,
                'updatedAt': firestore.SERVER_TIMESTAMP,
                'metadata': {
                    'fromUserName': current_user_data.get('name', 'Unknown'),
                    'fromUserPhoto': current_user_data.get('photo_url', '/static/default-profile.png'),
                    'toUserName': target_user_data.get('name', 'Unknown'),
                    'toUserPhoto': target_user_data.get('photo_url', '/static/default-profile.png')
                }
            }
            
            # Create swap document
            swap_ref = db.collection('swaps').document()
            swap_ref.set(swap_data)
            
            # Update denormalized user_swaps collections
            # For sender
            sent_ref = db.collection('user_swaps').document(f"{current_user_id}_sent")
            sent_doc = sent_ref.get()
            
            if sent_doc.exists:
                sent_ref.update({
                    'swaps': firestore.ArrayUnion([swap_id]),
                    'updatedAt': firestore.SERVER_TIMESTAMP
                })
            else:
                sent_ref.set({
                    'userId': current_user_id,
                    'type': 'sent',
                    'swaps': [swap_id],
                    'createdAt': firestore.SERVER_TIMESTAMP,
                    'updatedAt': firestore.SERVER_TIMESTAMP
                })
            
            # For receiver
            received_ref = db.collection('user_swaps').document(f"{target_user_id}_received")
            received_doc = received_ref.get()
            
            if received_doc.exists:
                received_ref.update({
                    'swaps': firestore.ArrayUnion([swap_id]),
                    'updatedAt': firestore.SERVER_TIMESTAMP
                })
            else:
                received_ref.set({
                    'userId': target_user_id,
                    'type': 'received',
                    'swaps': [swap_id],
                    'createdAt': firestore.SERVER_TIMESTAMP,
                    'updatedAt': firestore.SERVER_TIMESTAMP
                })
            
            # Update user stats
            # Update sender stats
            sender_ref = db.collection('users').document(current_user_id)
            sender_ref.update({
                'swapCount': firestore.Increment(1),
                'updatedAt': firestore.SERVER_TIMESTAMP
            })
            
            # Update receiver stats
            receiver_ref = db.collection('users').document(target_user_id)
            receiver_ref.update({
                'pendingSwapCount': firestore.Increment(1),
                'updatedAt': firestore.SERVER_TIMESTAMP
            })
            
            # Notify both parties about the new swap request
            notify_swap_request_sent(
                sender_id=current_user_id,
                receiver_id=target_user_id,
                swap_id=swap_id,
                offered_skill=your_skill,
                requested_skill=their_skill
            )
            
            if request.is_json:
                return jsonify({
                    'status': 'success',
                    'message': 'Swap request sent successfully!',
                    'swapId': swap_id
                })
            
            return redirect(url_for('main.see_request', view='my_requests'))

        # GET request - render form
        current_skills = [s for s in current_user_data.get('offeredSkill', []) if s]
        target_skills = [s for s in target_user_data.get('offeredSkill', []) if s]
        
        return render_template(
            'swap_request.html',
            current_user_skills=current_skills,
            target_user_offered_skills=target_skills,
            target_user_id=target_user_id,
            target_user_name=target_user_data.get('name', 'User'),
            current_user_data=current_user_data
        )

    except Exception as e:
        print(f"Error in swap request: {str(e)}")
        if request.is_json:
            return jsonify({'status': 'error', 'message': str(e)}), 500
        return redirect(url_for('main.app'))



@main.route('/swap/<user_id>')
def view_swap_profile(user_id):
    """View another user's profile for swapping"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return redirect(url_for('main.login'))

    if user_id == current_user_id:
        return redirect(url_for('main.profile'))

    # Get current user data
    current_user_doc = db.collection('users').document(current_user_id).get()
    current_user_data = current_user_doc.to_dict() if current_user_doc.exists else {}

    # Get target user data
    target_user_doc = db.collection('users').document(user_id).get()
    user_data = target_user_doc.to_dict() if target_user_doc.exists else None

    if not user_data:
        return "<h2>User not found</h2>", 404

    # Initialize new fields for swap profile view
    default_fields = {
        'headline': '',
        'about': '',
        'education': [],
        'experience': [],
        'certifications': [],
        'projects': [],
        'achievements': [],
        'skills': [],
        'languages': []
    }
    
    for field, default_value in default_fields.items():
        if field not in user_data:
            user_data[field] = default_value

    return render_template(
        "swap_profile.html",
        user_data=user_data,
        target_user_id=user_id,
        current_user_data=current_user_data
    )

# ------------------ Swap Requests Management ------------------
@main.route('/see-request', methods=['GET'])
def see_request():
    """View swap requests - FIXED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return redirect(url_for('main.login'))

    try:
        # Get current user data
        current_user_doc = db.collection('users').document(current_user_id).get()
        current_user_data = current_user_doc.to_dict() if current_user_doc.exists else {
            'name': 'User',
            'photo_url': '/static/default-profile.png'
        }

        # Get view type and filters
        view_type = request.args.get('view', 'invitations')
        status_filter = request.args.get('status', 'all')
        search_query = request.args.get('q', '').lower()
        
        # Initialize empty results
        swap_requests = []
        
        # Determine query based on view type
        if view_type == 'invitations':
            # Get swaps where current user is receiver
            query = db.collection('swaps').where('toUserId', '==', current_user_id)
        else:
            # Get swaps where current user is sender
            query = db.collection('swaps').where('fromUserId', '==', current_user_id)
        
        # Execute query
        swaps_docs = query.stream()
        
        # Process each swap
        for doc in swaps_docs:
            swap_data = doc.to_dict()
            swap_data['firestore_id'] = doc.id
            
            # Apply status filter
            if status_filter != 'all' and swap_data.get('status', '').lower() != status_filter:
                continue
            
            # Determine which user info to show based on view
            if view_type == 'invitations':
                # For invitations: show sender's info (who sent the request)
                other_user_id = swap_data.get('fromUserId')
                user_name = swap_data.get('metadata', {}).get('fromUserName', 'Unknown')
                user_photo = swap_data.get('metadata', {}).get('fromUserPhoto', '/static/default-profile.png')
            else:
                # For my_requests: show receiver's info (who received the request)
                other_user_id = swap_data.get('toUserId')
                user_name = swap_data.get('metadata', {}).get('toUserName', 'Unknown')
                user_photo = swap_data.get('metadata', {}).get('toUserPhoto', '/static/default-profile.png')
            
            # Format timestamp
            created_at = swap_data.get('createdAt')
            created_at_formatted = format_swap_timestamp(created_at)
            
            # Get user data for additional info
            other_user_doc = db.collection('users').document(other_user_id).get()
            other_user_data = other_user_doc.to_dict() if other_user_doc.exists else {}
            
            # Prepare request data for template
            request_data = {
                'id': swap_data.get('swapId', doc.id),
                'firestore_id': doc.id,
                'swapId': swap_data.get('swapId', f"SWP{doc.id[:8].upper()}"),
                'userId': other_user_id,
                'userName': user_name,
                'userPhoto': user_photo,
                'offeredSkill': swap_data.get('offeredSkill', 'Not specified'),
                'requestedSkill': swap_data.get('requestedSkill', 'Not specified'),
                'message': swap_data.get('message', ''),
                'status': swap_data.get('status', 'pending').capitalize(),
                'createdAt_formatted': created_at_formatted,
                'rating': generate_random_rating(),
                'display_location': other_user_data.get('location', ''),
                'city': other_user_data.get('city', ''),
                'state': other_user_data.get('state', '')
            }
            
            # Apply search filter
            if search_query:
                searchable_fields = [
                    request_data['userName'].lower(),
                    request_data['offeredSkill'].lower(),
                    request_data['requestedSkill'].lower(),
                    request_data['swapId'].lower()
                ]
                if not any(search_query in field for field in searchable_fields):
                    continue
            
            swap_requests.append(request_data)
        
        # Sort by creation date (newest first)
        swap_requests.sort(key=lambda x: parse_timestamp_for_sort(x.get('createdAt_formatted', '')), reverse=True)
        
        # Calculate statistics
        stats = {
            'total': len(swap_requests),
            'pending': len([r for r in swap_requests if r['status'].lower() == 'pending']),
            'accepted': len([r for r in swap_requests if r['status'].lower() == 'accepted']),
            'completed': len([r for r in swap_requests if r['status'].lower() == 'completed']),
            'rejected': len([r for r in swap_requests if r['status'].lower() == 'rejected'])
        }
        
        return render_template(
            'seeRequest.html',
            swap_requests=swap_requests,
            selected_status=status_filter,
            current_user_data=current_user_data,
            view_type=view_type,
            stats=stats,
            search_query=search_query
        )
        
    except Exception as e:
        print(f"Error in see_request: {str(e)}")
        import traceback
        traceback.print_exc()
        
        # Return empty but functional page
        return render_template(
            'seeRequest.html',
            swap_requests=[],
            selected_status='all',
            current_user_data={'name': 'User', 'photo_url': '/static/default-profile.png'},
            view_type=view_type if 'view_type' in locals() else 'invitations',
            stats={'total': 0, 'pending': 0, 'accepted': 0, 'completed': 0, 'rejected': 0}
        )

def parse_timestamp_for_sort(timestamp_str):
    """Parse timestamp string for sorting"""
    try:
        # Try to parse the formatted string
        return datetime.strptime(timestamp_str, '%b %d, %Y at %I:%M %p')
    except:
        return datetime.min

# ------------------ Update Status Route (FIXED) ------------------
@main.route('/update-status/<swap_id>', methods=['POST'])
def update_status(swap_id):
    """Update swap status - FIXED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        action = request.form.get('action', '').lower()
        
        # Find swap by swapId
        swap_ref = None
        swap_data = None
        
        # First try to find by custom swapId
        swap_query = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        for doc in swap_query:
            swap_ref = doc.reference
            swap_data = doc.to_dict()
            break
        
        # If not found, try as firestore document ID
        if not swap_ref:
            try:
                swap_ref = db.collection('swaps').document(swap_id)
                swap_doc = swap_ref.get()
                if swap_doc.exists:
                    swap_data = swap_doc.to_dict()
                else:
                    return jsonify({'status': 'error', 'message': 'Swap not found'}), 404
            except:
                return jsonify({'status': 'error', 'message': 'Swap not found'}), 404
        
        if not swap_data:
            return jsonify({'status': 'error', 'message': 'Swap not found'}), 404
        
        # Verify permissions
        is_receiver = swap_data.get('toUserId') == current_user_id
        is_sender = swap_data.get('fromUserId') == current_user_id
        
        # Define allowed actions
        allowed_actions = {
            'accepted': is_receiver and swap_data.get('status') == 'pending',
            'rejected': is_receiver and swap_data.get('status') == 'pending',
            'completed': (is_sender or is_receiver) and swap_data.get('status') == 'accepted',
            'cancelled': is_sender and swap_data.get('status') == 'pending'
        }
        
        if not allowed_actions.get(action, False):
            return jsonify({'status': 'error', 'message': 'Not authorized for this action'}), 403
        
        # Update the swap
        update_data = {
            'status': action,
            'updatedAt': firestore.SERVER_TIMESTAMP
        }
        
        swap_ref.update(update_data)
        
        # Create notifications for status changes using centralized module
        if action == 'accepted':
            notify_swap_accepted(swap_data, current_user_id)

            # Auto-create Private Skill Room
            from . import skill_room as sr
            existing_room = sr.get_room_by_swap(swap_id)
            if not existing_room:
                room_id = sr.create_skill_room(
                    swap_id=swap_id,
                    user_a_id=swap_data.get('fromUserId'),
                    user_b_id=swap_data.get('toUserId'),
                    offered_skill=swap_data.get('offeredSkill', ''),
                    requested_skill=swap_data.get('requestedSkill', ''),
                )
                if room_id:
                    # Notify both users about the new room
                    from .notifications import _get_user_name
                    for uid_notify in [swap_data.get('fromUserId'), swap_data.get('toUserId')]:
                        create_notification(
                            uid_notify,
                            'skillroom_created',
                            'Skill Room Created',
                            f'Your skill room is ready! Start collaborating with {_get_user_name(uid_notify)}.',
                            {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
                        )
        elif action == 'rejected':
            notify_swap_rejected(swap_data)
        elif action == 'cancelled':
            notify_swap_cancelled(swap_data, current_user_id)
        elif action == 'completed':
            notify_swap_completed(swap_data)
            # Mark the skill room as completed
            from . import skill_room as sr
            room = sr.get_room_by_swap(swap_id)
            if room:
                sr.mark_room_completed(room['roomId'])
        
        # Update user stats if needed
        if action == 'accepted':
            # Decrease pending count for receiver
            receiver_ref = db.collection('users').document(swap_data['toUserId'])
            receiver_ref.update({
                'pendingSwapCount': firestore.Increment(-1),
                'activeSwapCount': firestore.Increment(1),
                'updatedAt': firestore.SERVER_TIMESTAMP
            })
        elif action == 'completed':
            # Increase completed count for both users
            from_user_ref = db.collection('users').document(swap_data['fromUserId'])
            to_user_ref = db.collection('users').document(swap_data['toUserId'])
            
            from_user_ref.update({
                'completedSwapCount': firestore.Increment(1),
                'activeSwapCount': firestore.Increment(-1),
                'updatedAt': firestore.SERVER_TIMESTAMP
            })
            
            to_user_ref.update({
                'completedSwapCount': firestore.Increment(1),
                'activeSwapCount': firestore.Increment(-1),
                'updatedAt': firestore.SERVER_TIMESTAMP
            })
        
        return jsonify({
            'status': 'success', 
            'message': f'Swap {action} successfully',
            'redirect': url_for('main.see_request')
        })
        
    except Exception as e:
        print(f"Error updating swap: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ------------------ API Endpoints ------------------
@main.route('/api/swaps/<swap_id>', methods=['GET'])
def get_swap_details(swap_id):
    """Get detailed swap information"""
    try:
        swap_doc = db.collection('swaps').where('swapId', '==', swap_id).limit(1).stream()
        
        for doc in swap_doc:
            swap_data = doc.to_dict()
            swap_data['id'] = doc.id
            
            # Get user details
            from_user = db.collection('users').document(swap_data['fromUserId']).get()
            to_user = db.collection('users').document(swap_data['toUserId']).get()
            
            swap_data['fromUser'] = from_user.to_dict() if from_user.exists else {}
            swap_data['toUser'] = to_user.to_dict() if to_user.exists else {}
            
            return jsonify({'status': 'success', 'data': swap_data})
        
        return jsonify({'status': 'error', 'message': 'Swap not found'}), 404
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ------------------ Enhanced Search ------------------
@main.route('/api/enhanced-search', methods=['GET'])
def enhanced_search():
    """Enhanced search across all user fields"""
    try:
        query = request.args.get('q', '').strip().lower()
        users_ref = db.collection('users').stream()
        
        search_results = []
        
        for doc in users_ref:
            user = doc.to_dict()
            user_id = doc.id

            if user.get('profileVisibility', 'Public') != 'Public':
                continue

            # Search across multiple fields
            search_fields = [
                user.get('name', '').lower(),
                user.get('headline', '').lower(),
                user.get('about', '').lower(),
                ' '.join(user.get('offeredSkill', [])).lower(),
                ' '.join(user.get('requestedSkill', [])).lower(),
            ]
            
            # Check if query exists in any search field
            matches = False
            if not query:
                matches = True
            else:
                for field in search_fields:
                    if query in field:
                        matches = True
                        break
            
            if matches:
                # Get location
                city = user.get('city', '')
                state = user.get('state', '')
                if city and state:
                    display_location = f"{city}, {state}"
                elif city:
                    display_location = city
                else:
                    display_location = user.get('location', 'Location not specified')
                
                result = {
                    'name': user.get('name', 'Anonymous'),
                    'headline': user.get('headline', ''),
                    'photo_url': user.get('photo_url', '/static/default-profile.png'),
                    'offeredSkill': user.get('offeredSkill', []),
                    'requestedSkill': user.get('requestedSkill', []),
                    'rating': generate_random_rating(),
                    'user_id': user_id,
                    'display_location': display_location
                }
                
                search_results.append(result)
        
        return jsonify({
            'status': 'success',
            'count': len(search_results),
            'results': search_results[:20]  # Limit to 20 results
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

# ------------------ Indian Colleges API ------------------
@main.route('/api/indian-colleges', methods=['GET'])
def get_indian_colleges():
    """API endpoint to fetch Indian colleges"""
    try:
        query = request.args.get('q', '').strip().lower()
        
        # Sample list of Indian colleges
        indian_colleges = [
            "Indian Institute of Technology Bombay",
            "Indian Institute of Technology Delhi",
            "Indian Institute of Technology Madras",
            "Indian Institute of Technology Kanpur",
            "Indian Institute of Technology Kharagpur",
            "Indian Institute of Technology Roorkee",
            "University of Delhi",
            "University of Mumbai",
            "University of Calcutta",
            "University of Madras",
            "Anna University",
            "Jawaharlal Nehru University",
            "Banaras Hindu University",
            "University of Hyderabad",
            "University of Pune",
            "National Institute of Technology Trichy",
            "Birla Institute of Technology and Science",
            "Indian Institute of Science",
            "All India Institute of Medical Sciences",
            "Indian Statistical Institute",
            "Indian Institute of Management Ahmedabad",
            "Indian Institute of Management Bangalore",
            "Indian Institute of Management Calcutta",
            "Indian Institute of Management Lucknow",
            "Indian Institute of Management Kozhikode",
            "Indian Institute of Management Indore",
            "Delhi Technological University",
            "Netaji Subhas University of Technology",
            "Jadavpur University",
            "University of Rajasthan",
            "University of Mysore",
            "University of Kerala",
            "University of Jammu",
            "University of Kashmir",
            "Guru Nanak Dev University",
            "Panjab University",
            "University of Calcutta",
            "University of Madras",
            "University of Mumbai",
            "University of Delhi"
        ]
        
        if query:
            filtered_colleges = [college for college in indian_colleges 
                               if query in college.lower()]
        else:
            filtered_colleges = indian_colleges[:20]
        
        return jsonify({
            'status': 'success',
            'colleges': filtered_colleges[:20]
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

# ------------------ Save Profile ------------------
@main.route('/save-profile', methods=['POST'])
def save_profile():
    """Save profile data including enhanced project links"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
        
        data = request.get_json()
        
        # Process project links if they exist
        if 'projects' in data:
            for project in data['projects']:
                # Ensure links are properly formatted
                if 'links' in project:
                    # Filter out empty links
                    project['links'] = [link for link in project['links'] 
                                      if link.get('name') and link.get('url')]
        
        # Update in Firestore
        db.collection('users').document(user_id).set(data, merge=True)
        
        return jsonify({
            'status': 'success', 
            'message': 'Profile updated successfully'
        })
        
    except Exception as e:
        print(f"Error saving profile: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# User Profile Redirect 
@main.route('/user/<user_id>')
def view_user_profile(user_id):
    """Redirect to user profile page"""
    return redirect(url_for('main.view_swap_profile', user_id=user_id))

# ------------------ Message Routes ------------------
@main.route('/messages')
def messages():
    """Messages inbox page"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return redirect(url_for('main.login'))
    
    # Get current user data
    current_user_doc = db.collection('users').document(current_user_id).get()
    current_user_data = current_user_doc.to_dict() if current_user_doc.exists else {
        'name': 'User',
        'photo_url': '/static/default-profile.png'
    }
    
    return render_template(
        'messages.html',
        current_user_data=current_user_data,
        current_user_id=current_user_id
    )

@main.route('/chat/<user_id>')
def chat(user_id):
    """Individual chat page"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return redirect(url_for('main.login'))
    
    # Get current user data
    current_user_doc = db.collection('users').document(current_user_id).get()
    current_user_data = current_user_doc.to_dict() if current_user_doc.exists else {
        'name': 'User',
        'photo_url': '/static/default-profile.png'
    }
    
    # Get target user data
    target_user_doc = db.collection('users').document(user_id).get()
    target_user_data = target_user_doc.to_dict() if target_user_doc.exists else None
    
    if not target_user_data:
        return "<h2>User not found</h2>", 404
    
    return render_template(
        'chat.html',
        current_user_data=current_user_data,
        target_user_data=target_user_data,
        target_user_id=user_id,
        current_user_id=current_user_id
    )

@main.route('/api/mark-read/<message_id>', methods=['POST'])
def api_mark_read(message_id):
    """Mark a message as read"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        message_ref = db.collection('messages').document(message_id)
        message_doc = message_ref.get()
        
        if not message_doc.exists:
            return jsonify({'status': 'error', 'message': 'Message not found'}), 404
        
        message_data = message_doc.to_dict()
        
        # Only mark as read if current user is the receiver
        if message_data.get('receiverId') == current_user_id:
            from datetime import datetime
            message_ref.update({
                'read': True,
                'readAt': datetime.utcnow().isoformat()
            })
        
        return jsonify({'status': 'success', 'message': 'Message marked as read'})
        
    except Exception as e:
        print(f"Error marking message as read: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@main.route('/api/delete-message/<message_id>', methods=['DELETE'])
def api_delete_message(message_id):
    """Delete a message"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        message_ref = db.collection('messages').document(message_id)
        message_doc = message_ref.get()
        
        if not message_doc.exists:
            return jsonify({'status': 'error', 'message': 'Message not found'}), 404
        
        message_data = message_doc.to_dict()
        
        # Only allow deletion if current user is the sender
        if message_data.get('senderId') != current_user_id:
            return jsonify({'status': 'error', 'message': 'Unauthorized to delete this message'}), 403
        
        # Delete the message
        message_ref.delete()
        
        return jsonify({'status': 'success', 'message': 'Message deleted successfully'})
        
    except Exception as e:
        print(f"Error deleting message: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@main.route('/api/clear-chat/<user_id>', methods=['POST'])
def api_clear_chat(user_id):
    """Clear chat history with a user"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        # Delete all messages between current user and target user
        # Use two separate queries to avoid composite index issues
        batch = db.batch()
        message_count = 0

        # Sent messages
        for doc in db.collection('messages').where('senderId', '==', current_user_id).stream():
            d = doc.to_dict()
            if d.get('receiverId') == user_id:
                batch.delete(doc.reference)
                message_count += 1
                if message_count >= 450:
                    batch.commit()
                    batch = db.batch()

        # Received messages
        for doc in db.collection('messages').where('receiverId', '==', current_user_id).stream():
            d = doc.to_dict()
            if d.get('senderId') == user_id:
                batch.delete(doc.reference)
                message_count += 1
                if message_count >= 450:
                    batch.commit()
                    batch = db.batch()

        if message_count > 0:
            batch.commit()

        return jsonify({
            'status': 'success',
            'message': f'Chat cleared successfully. Deleted {message_count} messages.'
        })
        
    except Exception as e:
        print(f"Error clearing chat: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ------------------ Get Unread Count ------------------
@main.route('/api/unread-count')
def api_unread_count():
    """Get total unread message count"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        # Simple query - just filter by receiver and read status (no composite index needed)
        unread_query = db.collection('messages')\
            .where('receiverId', '==', current_user_id)\
            .where('read', '==', False)\
            .stream()

        count = sum(1 for _ in unread_query)
        
        return jsonify({
            'status': 'success',
            'count': count
        })
        
    except Exception as e:
        print(f"Error getting unread count: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500



# ------------------ Message Routes - FIXED VERSION ------------------

@main.route('/api/conversations')
def api_conversations():
    """Get all conversations for current user - OPTIMIZED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401

    try:
        from datetime import datetime

        # Get ALL messages for this user in two queries (no composite index needed)
        conversations_dict = {}

        # Sent messages
        for msg in db.collection('messages').where('senderId', '==', current_user_id).stream():
            msg_data = msg.to_dict()
            other_id = msg_data.get('receiverId')
            if not other_id or other_id == current_user_id:
                continue
            _update_conversation(conversations_dict, other_id, msg_data, current_user_id, is_sent=True)

        # Received messages
        for msg in db.collection('messages').where('receiverId', '==', current_user_id).stream():
            msg_data = msg.to_dict()
            other_id = msg_data.get('senderId')
            if not other_id or other_id == current_user_id:
                continue
            _update_conversation(conversations_dict, other_id, msg_data, current_user_id, is_sent=False)

        # Batch-fetch all user docs and unread counts
        user_cache = {}
        for uid in conversations_dict:
            if uid not in user_cache:
                doc = db.collection('users').document(uid).get()
                user_cache[uid] = doc.to_dict() if doc.exists else {}

        # Count unread per user (single pass through all unread messages)
        unread_counts = {}
        try:
            for doc in db.collection('messages').where('receiverId', '==', current_user_id).where('read', '==', False).stream():
                d = doc.to_dict()
                sender = d.get('senderId')
                if sender:
                    unread_counts[sender] = unread_counts.get(sender, 0) + 1
        except Exception:
            pass

        # Build final list
        conversations_list = []
        for uid, conv in conversations_dict.items():
            udata = user_cache.get(uid, {})
            conv['user_name'] = udata.get('name', 'Unknown')
            conv['user_photo'] = udata.get('photo_url', udata.get('photoUrl', '/static/default-profile.png'))
            conv['unread_count'] = unread_counts.get(uid, 0)

            # Format timestamp
            ts = conv.get('timestamp')
            if ts:
                dt = _parse_timestamp(ts)
                if dt:
                    now = datetime.utcnow()
                    diff = now - dt
                    if diff.days == 0:
                        conv['timestamp_formatted'] = dt.strftime('%I:%M %p')
                    elif diff.days == 1:
                        conv['timestamp_formatted'] = 'Yesterday'
                    elif diff.days < 7:
                        conv['timestamp_formatted'] = dt.strftime('%A')
                    else:
                        conv['timestamp_formatted'] = dt.strftime('%b %d')
                    conv['_sort_key'] = dt.timestamp()
                else:
                    conv['timestamp_formatted'] = 'Recently'
                    conv['_sort_key'] = 0
            else:
                conv['timestamp_formatted'] = 'Recently'
                conv['_sort_key'] = 0

            conversations_list.append(conv)

        # Sort by latest first
        conversations_list.sort(key=lambda x: x.get('_sort_key', 0), reverse=True)

        # Remove internal sort key
        for c in conversations_list:
            c.pop('_sort_key', None)

        return jsonify({
            'status': 'success',
            'conversations': conversations_list
        })

    except Exception as e:
        print(f"Error fetching conversations: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500


def _parse_timestamp(ts):
    """Parse various timestamp formats into a datetime."""
    from datetime import datetime
    if hasattr(ts, 'to_date'):
        return ts.to_date()
    if hasattr(ts, 'seconds'):
        return datetime.utcfromtimestamp(ts.seconds)
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts.replace('Z', '+00:00'))
        except Exception:
            try:
                return datetime.strptime(ts, '%Y-%m-%dT%H:%M:%S.%f')
            except Exception:
                pass
    return None


def _update_conversation(conversations_dict, other_id, msg_data, current_user_id, is_sent):
    """Update or create a conversation entry."""
    msg_time = msg_data.get('timestamp')

    if other_id not in conversations_dict:
        conversations_dict[other_id] = {
            'user_id': other_id,
            'last_message': msg_data.get('content', ''),
            'timestamp': msg_time,
            'is_sent_by_me': is_sent,
        }
    else:
        conv = conversations_dict[other_id]
        current_best = conv.get('timestamp')
        if msg_time and current_best:
            dt_new = _parse_timestamp(msg_time)
            dt_old = _parse_timestamp(current_best)
            if dt_new and dt_old and dt_new > dt_old:
                conv['last_message'] = msg_data.get('content', '')
                conv['timestamp'] = msg_time
                conv['is_sent_by_me'] = is_sent
        elif msg_time and not current_best:
            conv['last_message'] = msg_data.get('content', '')
            conv['timestamp'] = msg_time
            conv['is_sent_by_me'] = is_sent

@main.route('/api/messages/<user_id>')
def api_messages(user_id):
    """Get messages between current user and target user - FIXED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        # Get messages using two separate queries (no composite index needed)
        messages = []

        # Get messages where current user is sender and target is receiver
        for doc in db.collection('messages').where('senderId', '==', current_user_id).stream():
            msg_data = doc.to_dict()
            if msg_data.get('receiverId') == user_id:
                msg_data['id'] = doc.id
                messages.append(msg_data)

        # Get messages where current user is receiver and target is sender
        for doc in db.collection('messages').where('receiverId', '==', current_user_id).stream():
            msg_data = doc.to_dict()
            if msg_data.get('senderId') == user_id:
                msg_data['id'] = doc.id
                messages.append(msg_data)

        # Sort all messages by timestamp in Python
        def _ts_sort_key(m):
            ts = m.get('timestamp')
            if hasattr(ts, 'seconds'):
                return ts.seconds
            if isinstance(ts, str):
                try:
                    return datetime.fromisoformat(ts.replace('Z', '+00:00')).timestamp()
                except Exception:
                    pass
            return 0
        messages.sort(key=_ts_sort_key)
        
        # Format messages for frontend
        def _safe_serializable(val):
            """Convert Firestore types to JSON-serializable values."""
            if hasattr(val, 'seconds'):
                return datetime.fromtimestamp(val.seconds).isoformat()
            if hasattr(val, 'to_dict'):
                return val.to_dict()
            if hasattr(val, 'strftime'):
                return val.isoformat()
            if isinstance(val, bytes):
                return val.decode('utf-8', errors='replace')
            return val

        formatted_messages = []
        for msg in messages:
            formatted_msg = {}
            for k, v in msg.items():
                formatted_msg[k] = _safe_serializable(v)
            
            # Convert timestamp
            timestamp = msg.get('timestamp')
            if timestamp:
                if hasattr(timestamp, 'to_date'):
                    dt = timestamp.to_date()
                elif hasattr(timestamp, 'seconds'):
                    dt = datetime.fromtimestamp(timestamp.seconds)
                else:
                    dt = datetime.now()
                
                formatted_msg['datetime'] = dt.isoformat()
                formatted_msg['timestamp'] = dt.isoformat()
            
            formatted_messages.append(formatted_msg)
        
        # Mark received messages as read (filter in Python to avoid composite index)
        try:
            all_received = db.collection('messages')\
                .where('receiverId', '==', current_user_id)\
                .where('read', '==', False)\
                .stream()

            batch = db.batch()
            count = 0
            for doc in all_received:
                d = doc.to_dict()
                if d.get('senderId') == user_id:
                    batch.update(doc.reference, {
                        'read': True,
                        'readAt': datetime.utcnow().isoformat()
                    })
                    count += 1
                    if count >= 450:
                        batch.commit()
                        batch = db.batch()
            if count > 0:
                batch.commit()
        except Exception as mark_err:
            print(f"Error marking read: {mark_err}")
        
        # Get user info
        user_doc = db.collection('users').document(user_id).get()
        user_data = user_doc.to_dict() if user_doc.exists else {}
        
        return jsonify({
            'status': 'success',
            'messages': formatted_messages,
            'user_info': {
                'name': user_data.get('name', 'User'),
                'photo_url': user_data.get('photo_url', '/static/default-profile.png'),
                'user_id': user_id
            }
        })
        
    except Exception as e:
        print(f"Error fetching messages: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@main.route('/api/send-message', methods=['POST'])
def api_send_message():
    """Send a new message - FIXED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        receiver_id = data.get('receiverId')
        content = data.get('content', '').strip()
        
        if not receiver_id:
            return jsonify({'status': 'error', 'message': 'Receiver ID is required'}), 400
        
        if not content:
            return jsonify({'status': 'error', 'message': 'Message content is required'}), 400
        
        # Get sender info
        sender_doc = db.collection('users').document(current_user_id).get()
        sender_data = sender_doc.to_dict() if sender_doc.exists else {}
        
        # Get receiver info
        receiver_doc = db.collection('users').document(receiver_id).get()
        receiver_data = receiver_doc.to_dict() if receiver_doc.exists else {}
        
        # Create message document
        from datetime import datetime
        message_data = {
            'senderId': current_user_id,
            'receiverId': receiver_id,
            'content': content,
            'timestamp': datetime.utcnow().isoformat(),
            'read': False,
            'type': 'text',
            'senderName': sender_data.get('name', 'Unknown'),
            'receiverName': receiver_data.get('name', 'Unknown')
        }
        
        # Add to Firestore
        message_ref = db.collection('messages').document()
        message_ref.set(message_data)

        # Notify receiver
        try:
            create_notification(
                receiver_id, 'message',
                f'New message from {sender_data.get("name", "Someone")}',
                content[:100],
                {'link': f'/chat/{current_user_id}'}
            )
        except Exception:
            pass

        return jsonify({
            'status': 'success',
            'message': 'Message sent successfully',
            'messageId': message_ref.id
        })
        
    except Exception as e:
        print(f"Error sending message: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@main.route('/api/search-users', methods=['GET'])
def api_search_users_for_messages():
    """Search users for starting new conversations - FIXED VERSION"""
    current_user_id = session.get('user_id')
    if not current_user_id:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    
    try:
        query = request.args.get('q', '').strip().lower()
        
        # Get all users
        users_ref = db.collection('users')
        users_query = users_ref.where('profileVisibility', '==', 'Public').stream()
        
        search_results = []
        
        for doc in users_query:
            user = doc.to_dict()
            user_id = doc.id
            
            # Skip current user
            if user_id == current_user_id:
                continue
            
            # Get user data for search
            user_name = user.get('name', '').lower()
            user_headline = user.get('headline', '').lower()
            offered_skills = [skill.lower() for skill in user.get('offeredSkill', [])]
            
            # Check if matches search query
            matches = False
            if not query:
                matches = True  # Show all users if no query
            else:
                # Search in name
                if query in user_name:
                    matches = True
                # Search in headline
                elif query in user_headline:
                    matches = True
                # Search in skills
                elif any(query in skill for skill in offered_skills):
                    matches = True
            
            if matches:
                search_results.append({
                    'user_id': user_id,
                    'name': user.get('name', 'Anonymous'),
                    'headline': user.get('headline', ''),
                    'photo_url': user.get('photo_url', '/static/default-profile.png'),
                    'offeredSkills': user.get('offeredSkill', [])[:3]
                })
        
        # Sort by name
        search_results.sort(key=lambda x: x['name'].lower())
        
        return jsonify({
            'status': 'success',
            'count': len(search_results),
            'results': search_results[:20]
        })
        
    except Exception as e:
        print(f"Error searching users: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ==================== SKILL ROOM PAGES ====================

@main.route('/skill-rooms')
def skill_rooms_page():
    """My Skill Rooms list page."""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('skill_rooms.html')


@main.route('/skill-room/<room_id>')
def skill_room_page(room_id):
    """Private Skill Room page."""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))

    from . import skill_room as sr
    if not sr.user_in_room(user_id, room_id):
        return render_template('errors/403.html'), 403

    return render_template('skill_room.html', room_id=room_id)


@main.route('/skill-room/find/<swap_id>')
def find_skill_room(swap_id):
    """Find skill room by swap ID and redirect."""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))

    from . import skill_room as sr
    room = sr.get_room_by_swap(swap_id)
    if room and sr.user_in_room(user_id, room['roomId']):
        return redirect(url_for('main.skill_room_page', room_id=room['roomId']))
    return render_template('errors/403.html'), 403


# ==================== NEW FEATURE PAGES ====================

@main.route('/leaderboard')
def leaderboard():
    """Leaderboard page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('leaderboard.html')

@main.route('/wallet')
def wallet():
    """Skill Wallet / Coins page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('wallet.html')

@main.route('/achievements')
def achievements_page():
    """Achievements / Badges page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('achievements.html')

@main.route('/notifications-page')
def notifications_page():
    """Notifications center page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('notifications.html')

@main.route('/chatbot')
def chatbot_page():
    """AI Chatbot assistant page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('chatbot.html')

@main.route('/roadmap')
def roadmap_page():
    """Learning Roadmap page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('roadmap.html')

@main.route('/certificates')
def certificates_page():
    """My Certificates page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('certificates.html')

# ============================================================
# ACCOUNT MANAGEMENT
# ============================================================

@main.route('/api/account/check-status')
def account_check_status():
    """Check if current user's account is deactivated."""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'authenticated': False}), 200
        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'authenticated': True, 'active': False}), 200
        data = user_doc.to_dict()
        return jsonify({
            'authenticated': True,
            'active': not data.get('deactivated', False),
            'deactivated': data.get('deactivated', False)
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main.route('/api/account/deactivate', methods=['POST'])
def account_deactivate():
    """Soft-deactivate the current user's account."""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401

        if is_admin():
            return jsonify({'error': 'Admin accounts cannot be deactivated through this interface.'}), 403

        db.collection('users').document(user_id).set({
            'deactivated': True,
            'deactivatedAt': firestore.SERVER_TIMESTAMP,
            'updatedAt': firestore.SERVER_TIMESTAMP
        }, merge=True)

        return jsonify({'status': 'success', 'message': 'Account deactivated successfully.'})
    except Exception as e:
        print(f"Account deactivation error: {e}")
        return jsonify({'error': str(e)}), 500


@main.route('/api/account/reactivate', methods=['POST'])
def account_reactivate():
    """Reactivate a deactivated account."""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401

        db.collection('users').document(user_id).set({
            'deactivated': False,
            'reactivatedAt': firestore.SERVER_TIMESTAMP,
            'updatedAt': firestore.SERVER_TIMESTAMP
        }, merge=True)

        return jsonify({'status': 'success', 'message': 'Account reactivated successfully.'})
    except Exception as e:
        print(f"Account reactivation error: {e}")
        return jsonify({'error': str(e)}), 500


def _handle_related_data(user_id):
    """Safely handle all related data when deleting a user account.
    Anonymizes swaps, deletes personal data, removes messages/notifications.
    """
    errors = []

    # 1. Swaps — anonymize (don't delete to preserve platform integrity)
    try:
        for col_name in ['swaps', 'user_swaps']:
            for doc in db.collection(col_name).where('fromUserId', '==', user_id).stream():
                db.collection(col_name).document(doc.id).set({
                    'fromUserName': '[Deleted User]',
                    'fromUserDeleted': True,
                    'updatedAt': datetime.utcnow().isoformat()
                }, merge=True)
            for doc in db.collection(col_name).where('toUserId', '==', user_id).stream():
                db.collection(col_name).document(doc.id).set({
                    'toUserName': '[Deleted User]',
                    'toUserDeleted': True,
                    'updatedAt': datetime.utcnow().isoformat()
                }, merge=True)
    except Exception as e:
        errors.append(f'swaps: {e}')

    # 2. Messages — anonymize sender info
    try:
        for doc in db.collection('messages').where('senderId', '==', user_id).stream():
            db.collection('messages').document(doc.id).set({
                'senderName': '[Deleted User]',
                'senderDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
        for doc in db.collection('messages').where('receiverId', '==', user_id).stream():
            db.collection('messages').document(doc.id).set({
                'receiverName': '[Deleted User]',
                'receiverDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
    except Exception as e:
        errors.append(f'messages: {e}')

    # 3. Notifications — delete user's notifications
    try:
        for doc in db.collection('notifications').where('userId', '==', user_id).stream():
            db.collection('notifications').document(doc.id).delete()
    except Exception as e:
        errors.append(f'notifications: {e}')

    # 4. Reviews — anonymize
    try:
        for doc in db.collection('reviews').where('reviewerId', '==', user_id).stream():
            db.collection('reviews').document(doc.id).set({
                'reviewerName': '[Deleted User]',
                'reviewerDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
        for doc in db.collection('reviews').where('revieweeId', '==', user_id).stream():
            db.collection('reviews').document(doc.id).set({
                'revieweeName': '[Deleted User]',
                'revieweeDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
    except Exception as e:
        errors.append(f'reviews: {e}')

    # 5. Skill rooms — anonymize
    try:
        for doc in db.collection('skillrooms').where('userA', '==', user_id).stream():
            db.collection('skillrooms').document(doc.id).set({
                'userAName': '[Deleted User]',
                'userADeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
        for doc in db.collection('skillrooms').where('userB', '==', user_id).stream():
            db.collection('skillrooms').document(doc.id).set({
                'userBName': '[Deleted User]',
                'userBDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
    except Exception as e:
        errors.append(f'skillrooms: {e}')

    # 6. Coin transactions — anonymize
    try:
        for doc in db.collection('coin_transactions').where('userId', '==', user_id).stream():
            db.collection('coin_transactions').document(doc.id).set({
                'userName': '[Deleted User]',
                'userDeleted': True
            }, merge=True)
    except Exception as e:
        errors.append(f'coin_transactions: {e}')

    # 7. Bookings — anonymize
    try:
        for doc in db.collection('bookings').where('userId', '==', user_id).stream():
            db.collection('bookings').document(doc.id).set({
                'userName': '[Deleted User]',
                'userDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
        for doc in db.collection('bookings').where('teacherId', '==', user_id).stream():
            db.collection('bookings').document(doc.id).set({
                'teacherName': '[Deleted User]',
                'teacherDeleted': True,
                'updatedAt': datetime.utcnow().isoformat()
            }, merge=True)
    except Exception as e:
        errors.append(f'bookings: {e}')

    # 8. Availability — delete
    try:
        avail_doc = db.collection('availability').document(user_id).get()
        if avail_doc.exists:
            db.collection('availability').document(user_id).delete()
    except Exception as e:
        errors.append(f'availability: {e}')

    # 9. Certificates — anonymize
    try:
        for doc in db.collection('certificates').where('recipientId', '==', user_id).stream():
            db.collection('certificates').document(doc.id).set({
                'recipientName': '[Deleted User]',
                'recipientDeleted': True
            }, merge=True)
        for doc in db.collection('certificates').where('teacherId', '==', user_id).stream():
            db.collection('certificates').document(doc.id).set({
                'teacherName': '[Deleted User]',
                'teacherDeleted': True
            }, merge=True)
    except Exception as e:
        errors.append(f'certificates: {e}')

    # 10. Contact messages — delete messages from user
    try:
        for doc in db.collection('contact_messages').where('userId', '==', user_id).stream():
            db.collection('contact_messages').document(doc.id).delete()
    except Exception as e:
        errors.append(f'contact_messages: {e}')

    return errors


@main.route('/api/account/download-data')
def account_download_data():
    """Download all user data as a JSON file."""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401

        user_doc = db.collection('users').document(user_id).get()
        user_data = user_doc.to_dict() if user_doc.exists else {}
        user_data['id'] = user_id

        # Remove sensitive fields
        for field in ['role', 'banned', 'bannedReason', 'bannedAt', 'bannedBy']:
            user_data.pop(field, None)

        # Gather related data
        swaps = []
        for doc in db.collection('swaps').where('fromUserId', '==', user_id).stream():
            swaps.append({**doc.to_dict(), 'id': doc.id})
        for doc in db.collection('swaps').where('toUserId', '==', user_id).stream():
            d = doc.to_dict()
            d['id'] = doc.id
            if doc.id not in [s.get('id') for s in swaps]:
                swaps.append(d)

        notifications = []
        for doc in db.collection('notifications').where('userId', '==', user_id).stream():
            notifications.append({**doc.to_dict(), 'id': doc.id})

        reviews = []
        for doc in db.collection('reviews').where('reviewerId', '==', user_id).stream():
            reviews.append({**doc.to_dict(), 'id': doc.id})
        for doc in db.collection('reviews').where('revieweeId', '==', user_id).stream():
            d = doc.to_dict()
            d['id'] = doc.id
            if doc.id not in [r.get('id') for r in reviews]:
                reviews.append(d)

        export_data = {
            'profile': user_data,
            'swaps': swaps,
            'notifications': notifications,
            'reviews': reviews,
            'exportedAt': datetime.utcnow().isoformat(),
            'platform': 'SkillSwap'
        }

        from flask import Response
        import json
        return Response(
            json.dumps(export_data, indent=2, default=str),
            mimetype='application/json',
            headers={'Content-Disposition': f'attachment; filename=skillswap_data_{user_id[:8]}.json'}
        )
    except Exception as e:
        print(f"Data export error: {e}")
        return jsonify({'error': str(e)}), 500


@main.route('/api/account/delete', methods=['POST'])
def account_delete():
    """Permanently delete the user's account and all related data.
    Requires password verification via client-side reauthentication.
    """
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401

        if is_admin():
            return jsonify({'error': 'Admin accounts cannot be deleted through this interface. Contact the platform administrator.'}), 403

        user_doc = db.collection('users').document(user_id).get()
        if not user_doc.exists:
            return jsonify({'error': 'User not found'}), 404

        user_data = user_doc.to_dict()

        # Handle all related data first
        data_errors = _handle_related_data(user_id)

        # Delete the user document itself
        db.collection('users').document(user_id).delete()

        # Clear Flask session
        session.clear()

        if data_errors:
            print(f"Account deletion completed with some data cleanup warnings: {data_errors}")

        return jsonify({
            'status': 'success',
            'message': 'Your account has been permanently deleted. We\'re sorry to see you go.'
        })
    except Exception as e:
        print(f"Account deletion error: {e}")
        return jsonify({'error': str(e)}), 500


@main.route('/resume')
def resume_page():
    """AI Resume Generator page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('resume.html')

@main.route('/portfolio')
def portfolio_page():
    """AI Portfolio Generator page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('portfolio.html')

@main.route('/booking/<target_user_id>')
def booking_page(target_user_id):
    """Booking calendar page for scheduling with a teacher"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    
    target_user_doc = db.collection('users').document(target_user_id).get()
    target_user_data = target_user_doc.to_dict() if target_user_doc.exists else None
    
    if not target_user_data:
        return redirect(url_for('main.app'))
    
    return render_template('booking.html', 
                         target_user_data=target_user_data,
                         target_user_id=target_user_id)

@main.route('/verify-certificate/<cert_id>')
def verify_certificate_page(cert_id):
    """Public certificate verification page"""
    return render_template('verify_certificate.html', cert_id=cert_id)

@main.route('/my-bookings')
def my_bookings_page():
    """My Bookings page"""
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('main.login'))
    return render_template('my_bookings.html')

# ============================================================
# INFORMATION PAGES
# ============================================================

@main.route('/about')
def about_page():
    return render_template('about.html', config=site_cfg)

@main.route('/success-stories')
def success_stories_page():
    return render_template('success_stories.html', config=site_cfg)

@main.route('/community-guidelines')
def community_guidelines_page():
    return render_template('community_guidelines.html', config=site_cfg)

@main.route('/help-center')
def help_center_page():
    return render_template('help_center.html', config=site_cfg)

@main.route('/contact', methods=['GET', 'POST'])
def contact_page():
    if request.method == 'POST':
        name = request.form.get('name', '')
        email = request.form.get('email', '')
        subject = request.form.get('subject', '')
        message = request.form.get('message', '')
        try:
            db.collection('contact_messages').add({
                'name': name, 'email': email, 'subject': subject,
                'message': message, 'createdAt': firestore.SERVER_TIMESTAMP,
                'read': False,
            })
        except Exception:
            pass
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'status': 'success', 'message': 'Message sent successfully!'})
        return redirect(url_for('main.contact_page'))
    return render_template('contact.html', config=site_cfg)

@main.route('/safety-tips')
def safety_tips_page():
    return render_template('safety_tips.html', config=site_cfg)

@main.route('/blog')
def blog_page():
    return render_template('blog.html', config=site_cfg)

@main.route('/careers')
def careers_page():
    return render_template('careers.html', config=site_cfg)