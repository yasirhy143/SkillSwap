"""
Skill Room API Blueprint — REST endpoints for all room features.
Mounted at /api/skillroom.
"""
from flask import Blueprint, request, jsonify, session, send_file
from .firebase_config import db
from . import skill_room as sr
from .notifications import create_notification, _get_user_name
from firebase_admin import firestore
from datetime import datetime
import io

skillroom_api = Blueprint('skillroom_api', __name__, url_prefix='/api/skillroom')


def _uid():
    return session.get('user_id')


def _require_auth():
    uid = _uid()
    if not uid:
        return None
    return uid


def _json_error(msg, code=401):
    return jsonify({'status': 'error', 'message': msg}), code


# ──────────────────────────────────────────────
#  ROOM INFO
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>', methods=['GET'])
def get_room_info(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    room = sr.get_room(room_id)
    if not room:
        return _json_error('Room not found', 404)

    # Attach partner info
    partner_id = sr.get_partner_id(room_id, uid)
    partner_doc = db.collection('users').document(partner_id).get() if partner_id else None
    partner = {}
    if partner_doc and partner_doc.exists:
        pd = partner_doc.to_dict()
        partner = {
            'id': partner_id,
            'name': pd.get('name', 'User'),
            'photo_url': pd.get('photo_url', '/static/default-profile.png'),
        }

    # Current user info
    me_doc = db.collection('users').document(uid).get()
    me = {}
    if me_doc.exists:
        md = me_doc.to_dict()
        me = {
            'id': uid,
            'name': md.get('name', 'User'),
            'photo_url': md.get('photo_url', '/static/default-profile.png'),
        }

    return jsonify({
        'status': 'success',
        'room': {
            'roomId': room.get('roomId'),
            'swapId': room.get('swapId'),
            'offeredSkill': room.get('offeredSkill'),
            'requestedSkill': room.get('requestedSkill'),
            'status': room.get('status'),
            'meetingLink': room.get('meetingLink', ''),
            'meetingPlatform': room.get('meetingPlatform', ''),
        },
        'partner': partner,
        'currentUser': me,
    })


@skillroom_api.route('/my-rooms', methods=['GET'])
def my_rooms():
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')

    rooms = sr.get_user_rooms(uid)
    enriched = []
    for r in rooms:
        partner_id = sr.get_partner_id(r['roomId'], uid)
        partner_doc = db.collection('users').document(partner_id).get() if partner_id else None
        partner_name = 'User'
        partner_photo = '/static/default-profile.png'
        if partner_doc and partner_doc.exists:
            pd = partner_doc.to_dict()
            partner_name = pd.get('name', 'User')
            partner_photo = pd.get('photo_url', '/static/default-profile.png')
        enriched.append({
            'roomId': r.get('roomId'),
            'swapId': r.get('swapId'),
            'offeredSkill': r.get('offeredSkill'),
            'requestedSkill': r.get('requestedSkill'),
            'status': r.get('status'),
            'partnerName': partner_name,
            'partnerPhoto': partner_photo,
            'partnerId': partner_id,
        })

    return jsonify({'status': 'success', 'rooms': enriched})


# ──────────────────────────────────────────────
#  MESSAGES
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/messages', methods=['GET'])
def get_messages(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    messages = sr.get_room_messages(room_id, limit=200)

    # Enrich with sender names
    cache = {}
    for m in messages:
        sid = m.get('senderId')
        if sid and sid != 'system' and sid not in cache:
            doc = db.collection('users').document(sid).get()
            if doc.exists:
                d = doc.to_dict()
                cache[sid] = {'name': d.get('name', 'User'), 'photo_url': d.get('photo_url', '/static/default-profile.png')}
            else:
                cache[sid] = {'name': 'User', 'photo_url': '/static/default-profile.png'}
        if sid and sid != 'system':
            m['senderName'] = cache.get(sid, {}).get('name', 'User')
            m['senderPhoto'] = cache.get(sid, {}).get('photo_url', '/static/default-profile.png')
        else:
            m['senderName'] = 'System'
            m['senderPhoto'] = ''

    # Mark messages as read
    sr.mark_messages_read(room_id, uid)

    return jsonify({'status': 'success', 'messages': messages})


@skillroom_api.route('/<room_id>/messages', methods=['POST'])
def send_message(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    content = (data.get('content') or '').strip()
    if not content:
        return _json_error('Message cannot be empty', 400)

    msg_id = sr.send_room_message(room_id, uid, content)
    if not msg_id:
        return _json_error('Failed to send message', 500)

    # Notify partner
    partner_id = sr.get_partner_id(room_id, uid)
    if partner_id:
        sender_name = _get_user_name(uid)
        create_notification(
            partner_id, 'skillroom_message',
            'New Message in Skill Room',
            f'{sender_name} sent a message',
            {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
        )

    return jsonify({'status': 'success', 'messageId': msg_id})


@skillroom_api.route('/<room_id>/typing', methods=['POST'])
def typing(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    sr.set_typing(room_id, uid, data.get('typing', True))
    return jsonify({'status': 'success'})


@skillroom_api.route('/<room_id>/typing-status', methods=['GET'])
def typing_status(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    partner_id = sr.get_partner_id(room_id, uid)
    is_typing = sr.get_typing_status(room_id, partner_id) if partner_id else False
    return jsonify({'status': 'success', 'typing': is_typing})


@skillroom_api.route('/<room_id>/unread-count', methods=['GET'])
def unread_count(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    try:
        q = (db.collection('skillroom_messages')
             .where('roomId', '==', room_id)
             .where('senderId', '!=', uid)
             .where('read', '==', False)
             .stream())
        count = sum(1 for _ in q)
    except Exception:
        count = 0

    return jsonify({'status': 'success', 'unread': count})


# ──────────────────────────────────────────────
#  FILES
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/files', methods=['GET'])
def list_files(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    files = sr.get_room_files(room_id)

    # Enrich with uploader names
    cache = {}
    for f in files:
        ub = f.get('uploadedBy')
        if ub and ub not in cache:
            doc = db.collection('users').document(ub).get()
            if doc.exists:
                cache[ub] = doc.to_dict().get('name', 'User')
            else:
                cache[ub] = 'User'
        f['uploaderName'] = cache.get(ub, 'User')

    return jsonify({'status': 'success', 'files': files})


@skillroom_api.route('/<room_id>/files/upload', methods=['POST'])
def upload_file(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    if 'file' not in request.files:
        return _json_error('No file provided', 400)

    f = request.files['file']
    if not f.filename:
        return _json_error('No file selected', 400)

    file_doc, err = sr.upload_room_file(room_id, uid, f)
    if err:
        return _json_error(err, 400)

    # Notify partner
    partner_id = sr.get_partner_id(room_id, uid)
    if partner_id:
        sender_name = _get_user_name(uid)
        create_notification(
            partner_id, 'skillroom_file',
            'File Shared in Skill Room',
            f'{sender_name} shared a file: {f.filename}',
            {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
        )

    return jsonify({'status': 'success', 'file': file_doc})


@skillroom_api.route('/<room_id>/files/<file_id>/download', methods=['GET'])
def download_file(room_id, file_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    doc = db.collection('skillroom_files').document(file_id).get()
    if not doc.exists:
        return _json_error('File not found', 404)

    data = doc.to_dict()
    url = sr.get_file_download_url(data.get('storagePath', ''))
    if url:
        return jsonify({'status': 'success', 'url': url})
    return _json_error('Failed to generate download URL', 500)


@skillroom_api.route('/<room_id>/files/<file_id>', methods=['DELETE'])
def delete_file(room_id, file_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    ok = sr.delete_room_file(file_id)
    return jsonify({'status': 'success' if ok else 'error'})


# ──────────────────────────────────────────────
#  NOTES
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/notes', methods=['GET'])
def get_notes(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    notes = sr.get_or_create_notes(room_id)
    return jsonify({'status': 'success', 'notes': notes})


@skillroom_api.route('/<room_id>/notes', methods=['PUT'])
def update_notes(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    content = data.get('content', '')
    ok = sr.update_notes(room_id, uid, content)
    return jsonify({'status': 'success' if ok else 'error'})


# ──────────────────────────────────────────────
#  SESSIONS
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/sessions', methods=['GET'])
def list_sessions(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    sessions = sr.get_room_sessions(room_id)
    return jsonify({'status': 'success', 'sessions': sessions})


@skillroom_api.route('/<room_id>/sessions', methods=['POST'])
def create_sess(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    date_str = (data.get('date') or '').strip()
    time_str = (data.get('time') or '').strip()
    duration = data.get('duration', 60)
    notes = data.get('notes', '')

    if not title or not date_str or not time_str:
        return _json_error('Title, date, and time are required', 400)

    sess = sr.create_session(room_id, uid, title, date_str, time_str, duration, notes)
    if not sess:
        return _json_error('Failed to create session', 500)

    # Notify partner
    partner_id = sr.get_partner_id(room_id, uid)
    if partner_id:
        sender_name = _get_user_name(uid)
        create_notification(
            partner_id, 'skillroom_session',
            'Session Scheduled',
            f'{sender_name} scheduled a session: {title}',
            {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
        )

    return jsonify({'status': 'success', 'session': sess})


@skillroom_api.route('/<room_id>/sessions/<session_id>/cancel', methods=['POST'])
def cancel_sess(room_id, session_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    ok = sr.cancel_session(session_id)
    return jsonify({'status': 'success' if ok else 'error'})


# ──────────────────────────────────────────────
#  PROGRESS
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/progress', methods=['GET'])
def get_progress(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    items = sr.get_room_progress(room_id)
    return jsonify({'status': 'success', 'progress': items})


@skillroom_api.route('/<room_id>/progress/<progress_id>', methods=['PUT'])
def update_prog(room_id, progress_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    status = data.get('status', '')
    ok = sr.update_progress(progress_id, status)
    if ok:
        # Notify partner
        partner_id = sr.get_partner_id(room_id, uid)
        if partner_id:
            prog_doc = db.collection('skillroom_progress').document(progress_id).get()
            skill_name = prog_doc.to_dict().get('skillName', 'Skill') if prog_doc.exists else 'Skill'
            sender_name = _get_user_name(uid)
            label = 'completed' if status == 'completed' else 'started working on'
            create_notification(
                partner_id, 'skillroom_progress',
                'Progress Updated',
                f'{sender_name} {label} "{skill_name}"',
                {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
            )
    return jsonify({'status': 'success' if ok else 'error'})


# ──────────────────────────────────────────────
#  MEETING LINK
# ──────────────────────────────────────────────

@skillroom_api.route('/<room_id>/meeting', methods=['PUT'])
def set_meeting(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    data = request.get_json() or {}
    link = (data.get('link') or '').strip()
    platform = (data.get('platform') or '').strip()

    if not link:
        sr.clear_meeting_link(room_id)
        return jsonify({'status': 'success', 'message': 'Meeting link removed'})

    ok = sr.set_meeting_link(room_id, link, platform)

    # Notify partner
    if ok:
        partner_id = sr.get_partner_id(room_id, uid)
        if partner_id:
            sender_name = _get_user_name(uid)
            create_notification(
                partner_id, 'skillroom_meeting',
                'Meeting Link Added',
                f'{sender_name} added a {platform or "meeting"} link',
                {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
            )

    return jsonify({'status': 'success'})


@skillroom_api.route('/<room_id>/complete', methods=['POST'])
def complete_room(room_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')
    if not sr.user_in_room(uid, room_id):
        return _json_error('Access denied', 403)

    ok = sr.mark_room_completed(room_id)
    if ok:
        partner_id = sr.get_partner_id(room_id, uid)
        sender_name = _get_user_name(uid)
        for notify_id in ([uid, partner_id] if partner_id else [uid]):
            create_notification(
                notify_id, 'skillroom_completed',
                'Skill Room Completed',
                f'The skill room has been completed! Great work!',
                {'roomId': room_id, 'link': '/see-request'}
            )

    return jsonify({'status': 'success' if ok else 'error'})


@skillroom_api.route('/find-by-swap/<swap_id>', methods=['GET'])
def find_by_swap(swap_id):
    uid = _require_auth()
    if not uid:
        return _json_error('Not authenticated')

    room = sr.get_room_by_swap(swap_id)
    if room and sr.user_in_room(uid, room['roomId']):
        return jsonify({'status': 'success', 'roomId': room['roomId']})
    return jsonify({'status': 'error', 'message': 'No room found'}), 404
