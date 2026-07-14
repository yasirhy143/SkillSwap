"""
Private Skill Room — core module.
Manages room lifecycle, access control, messaging, file sharing,
notes, sessions, progress tracking, and meeting links.
"""
import uuid
import os
from datetime import datetime
from flask import request, jsonify
from .firebase_config import db, bucket
from firebase_admin import firestore

# ──────────────────────────────────────────────
#  ROOM LIFECYCLE
# ──────────────────────────────────────────────

def create_skill_room(swap_id, user_a_id, user_b_id, offered_skill, requested_skill):
    """
    Create a Private Skill Room when a swap is accepted.
    Returns the room_id or None on error.
    """
    try:
        room_id = f"room_{str(uuid.uuid4())[:12]}"
        room_doc = {
            'roomId': room_id,
            'swapId': swap_id,
            'userA': user_a_id,
            'userB': user_b_id,
            'offeredSkill': offered_skill,
            'requestedSkill': requested_skill,
            'status': 'active',
            'meetingLink': '',
            'meetingPlatform': '',
            'createdAt': firestore.SERVER_TIMESTAMP,
            'lastActivity': firestore.SERVER_TIMESTAMP,
        }
        db.collection('skillrooms').document(room_id).set(room_doc)

        # Initialise progress items for both skills
        _init_progress(room_id, offered_skill, requested_skill)

        # System message
        _add_system_message(room_id, 'Skill Room created. Start learning together!')

        return room_id
    except Exception as e:
        print(f"[SkillRoom] create error: {e}")
        return None


def get_room(room_id):
    """Return room document dict or None."""
    try:
        doc = db.collection('skillrooms').document(room_id).get()
        if doc.exists:
            data = doc.to_dict()
            data['id'] = doc.id
            return data
    except Exception:
        pass
    return None


def get_room_by_swap(swap_id):
    """Find a room by its swapId."""
    try:
        q = db.collection('skillrooms').where('swapId', '==', swap_id).limit(1).stream()
        for doc in q:
            data = doc.to_dict()
            data['id'] = doc.id
            return data
    except Exception:
        pass
    return None


def get_user_rooms(user_id):
    """Return all active rooms for a user."""
    rooms = []
    try:
        q_a = db.collection('skillrooms').where('userA', '==', user_id).stream()
        q_b = db.collection('skillrooms').where('userB', '==', user_id).stream()
        seen = set()
        for doc in list(q_a) + list(q_b):
            if doc.id not in seen:
                seen.add(doc.id)
                data = doc.to_dict()
                data['id'] = doc.id
                if data.get('status') in ('active', 'completed'):
                    rooms.append(data)
    except Exception:
        pass
    return rooms


def mark_room_completed(room_id):
    """Mark a room as completed."""
    try:
        db.collection('skillrooms').document(room_id).update({
            'status': 'completed',
            'completedAt': firestore.SERVER_TIMESTAMP,
        })
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  ACCESS CONTROL
# ──────────────────────────────────────────────

def user_in_room(user_id, room_id):
    """Check if user is a member of the room."""
    room = get_room(room_id)
    if not room:
        return False
    return user_id in (room.get('userA'), room.get('userB'))


def get_partner_id(room_id, user_id):
    """Return the other user's ID in the room."""
    room = get_room(room_id)
    if not room:
        return None
    if user_id == room.get('userA'):
        return room.get('userB')
    elif user_id == room.get('userB'):
        return room.get('userA')
    return None


def _touch_room(room_id):
    """Update lastActivity timestamp."""
    try:
        db.collection('skillrooms').document(room_id).update({
            'lastActivity': firestore.SERVER_TIMESTAMP,
        })
    except Exception:
        pass


# ──────────────────────────────────────────────
#  MESSAGES
# ──────────────────────────────────────────────

def send_room_message(room_id, sender_id, content, msg_type='text'):
    """Send a message inside a skill room."""
    try:
        msg_id = f"msg_{str(uuid.uuid4())[:12]}"
        doc = {
            'messageId': msg_id,
            'roomId': room_id,
            'senderId': sender_id,
            'content': content,
            'type': msg_type,
            'read': False,
            'createdAt': firestore.SERVER_TIMESTAMP,
        }
        db.collection('skillroom_messages').document(msg_id).set(doc)
        _touch_room(room_id)
        return msg_id
    except Exception as e:
        print(f"[SkillRoom] message error: {e}")
        return None


def get_room_messages(room_id, limit=100):
    """Return recent messages for a room."""
    messages = []
    try:
        q = (db.collection('skillroom_messages')
             .where('roomId', '==', room_id)
             .limit(limit)
             .stream())
        for doc in q:
            data = doc.to_dict()
            data['id'] = doc.id
            messages.append(data)
        # Sort by createdAt in Python (avoids needing composite index)
        def _sort_key(m):
            ts = m.get('createdAt')
            if ts and hasattr(ts, 'timestamp'):
                return ts.timestamp()
            elif ts and hasattr(ts, 'seconds'):
                return ts.seconds
            return 0
        messages.sort(key=_sort_key)
    except Exception as e:
        print(f"[SkillRoom] get_messages error: {e}")
    return messages


def mark_messages_read(room_id, user_id):
    """Mark all messages from the partner as read."""
    try:
        # First get all unread messages, then filter in Python (Firestore != filter is limited)
        q = (db.collection('skillroom_messages')
             .where('roomId', '==', room_id)
             .where('read', '==', False)
             .stream())
        batch = db.batch()
        count = 0
        for doc in q:
            data = doc.to_dict()
            if data.get('senderId') != user_id:
                batch.update(doc.reference, {'read': True})
                count += 1
                if count % 500 == 0:
                    batch.commit()
                    batch = db.batch()
        if count > 0:
            batch.commit()
        return count
    except Exception as e:
        print(f"[SkillRoom] mark_read error: {e}")
        return 0


def set_typing(room_id, user_id, is_typing=True):
    """Set typing status."""
    try:
        db.collection('skillroom_typing').document(f"{room_id}_{user_id}").set({
            'roomId': room_id,
            'userId': user_id,
            'typing': is_typing,
            'timestamp': firestore.SERVER_TIMESTAMP,
        }, merge=True)
    except Exception:
        pass


def get_typing_status(room_id, exclude_user):
    """Check if the other user is typing."""
    try:
        q = (db.collection('skillroom_typing')
             .where('roomId', '==', room_id)
             .where('userId', '==', exclude_user)
             .limit(1)
             .stream())
        for doc in q:
            data = doc.to_dict()
            return data.get('typing', False)
    except Exception:
        pass
    return False


def _add_system_message(room_id, text):
    """Add a system message to the room."""
    try:
        msg_id = f"sys_{str(uuid.uuid4())[:12]}"
        db.collection('skillroom_messages').document(msg_id).set({
            'messageId': msg_id,
            'roomId': room_id,
            'senderId': 'system',
            'content': text,
            'type': 'system',
            'read': True,
            'createdAt': firestore.SERVER_TIMESTAMP,
        })
    except Exception:
        pass


# ──────────────────────────────────────────────
#  FILE SHARING
# ──────────────────────────────────────────────

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc', 'png', 'jpg', 'jpeg', 'gif', 'mp4', 'zip', 'txt', 'pptx', 'xlsx'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

def _allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def upload_room_file(room_id, user_id, file_storage):
    """Upload a file to the skill room (stored in Firebase Storage)."""
    try:
        content_length = request.content_length
        if content_length and content_length > MAX_FILE_SIZE:
            return None, 'File too large. Maximum size is 10MB.'

        if not _allowed_file(file_storage.filename):
            return None, 'File type not allowed'

        ext = file_storage.filename.rsplit('.', 1)[1].lower()
        file_id = f"file_{str(uuid.uuid4())[:12]}"
        storage_path = f"skillrooms/{room_id}/{file_id}.{ext}"

        blob = bucket.blob(storage_path)
        blob.upload_from_file(file_storage, content_type=file_storage.content_type)

        file_doc = {
            'fileId': file_id,
            'roomId': room_id,
            'uploadedBy': user_id,
            'originalName': file_storage.filename,
            'storagePath': storage_path,
            'contentType': file_storage.content_type or 'application/octet-stream',
            'size': file_storage.content_length or 0,
            'createdAt': firestore.SERVER_TIMESTAMP,
        }
        db.collection('skillroom_files').document(file_id).set(file_doc)
        _touch_room(room_id)

        _add_system_message(room_id, f"File shared: {file_storage.filename}")
        return file_doc, None
    except Exception as e:
        print(f"[SkillRoom] file upload error: {e}")
        return None, str(e)


def get_room_files(room_id):
    """Return all files in a room."""
    files = []
    try:
        q = (db.collection('skillroom_files')
             .where('roomId', '==', room_id)
             .stream())
        for doc in q:
            data = doc.to_dict()
            data['id'] = doc.id
            files.append(data)
        files.sort(key=lambda x: x.get('createdAt', ''), reverse=True)
    except Exception:
        pass
    return files


def get_file_download_url(storage_path):
    """Generate a signed download URL for a file."""
    try:
        blob = bucket.blob(storage_path)
        url = blob.generate_signed_url(expiration=3600, method='GET')
        return url
    except Exception as e:
        print(f"[SkillRoom] signed URL error: {e}")
        return None


def delete_room_file(file_id):
    """Delete a file from the room."""
    try:
        doc = db.collection('skillroom_files').document(file_id).get()
        if doc.exists:
            data = doc.to_dict()
            blob = bucket.blob(data.get('storagePath', ''))
            if blob.exists():
                blob.delete()
            db.collection('skillroom_files').document(file_id).delete()
            return True
    except Exception:
        pass
    return False


# ──────────────────────────────────────────────
#  SHARED NOTES
# ──────────────────────────────────────────────

def get_or_create_notes(room_id):
    """Get or create the shared notes document for a room."""
    try:
        ref = db.collection('skillroom_notes').document(room_id)
        doc = ref.get()
        if doc.exists:
            data = doc.to_dict()
            # Convert Firestore timestamps to strings for JSON serialization
            for key in ('createdAt', 'updatedAt'):
                val = data.get(key)
                if val and hasattr(val, 'isoformat'):
                    data[key] = val.isoformat()
                elif val and hasattr(val, 'seconds'):
                    data[key] = datetime.fromtimestamp(val.seconds).isoformat()
            return data
        notes = {
            'roomId': room_id,
            'content': '',
            'lastEditedBy': '',
            'createdAt': datetime.utcnow().isoformat(),
            'updatedAt': datetime.utcnow().isoformat(),
        }
        ref.set(notes)
        return notes
    except Exception:
        return {'roomId': room_id, 'content': ''}


def update_notes(room_id, user_id, content):
    """Update shared notes (auto-save)."""
    try:
        db.collection('skillroom_notes').document(room_id).update({
            'content': content,
            'lastEditedBy': user_id,
            'updatedAt': datetime.utcnow().isoformat(),
        })
        _touch_room(room_id)
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  SESSION SCHEDULING
# ──────────────────────────────────────────────

def create_session(room_id, user_id, title, date_str, time_str, duration_minutes, notes=''):
    """Schedule a learning session."""
    try:
        session_id = f"sess_{str(uuid.uuid4())[:12]}"
        now = datetime.utcnow().isoformat()
        doc = {
            'sessionId': session_id,
            'roomId': room_id,
            'createdBy': user_id,
            'title': title,
            'date': date_str,
            'time': time_str,
            'duration': int(duration_minutes),
            'notes': notes,
            'status': 'upcoming',
            'createdAt': now,
        }
        db.collection('skillroom_sessions').document(session_id).set(doc)
        _touch_room(room_id)

        _add_system_message(room_id, f"Session scheduled: {title} on {date_str} at {time_str}")
        return doc
    except Exception as e:
        print(f"[SkillRoom] session error: {e}")
        return None


def get_room_sessions(room_id):
    """Return all sessions for a room."""
    sessions = []
    try:
        q = (db.collection('skillroom_sessions')
             .where('roomId', '==', room_id)
             .stream())
        for doc in q:
            data = doc.to_dict()
            data['id'] = doc.id
            sessions.append(data)
        sessions.sort(key=lambda x: x.get('date', ''), reverse=False)
    except Exception:
        pass
    return sessions


def cancel_session(session_id):
    """Cancel a scheduled session."""
    try:
        db.collection('skillroom_sessions').document(session_id).update({
            'status': 'cancelled',
        })
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  PROGRESS TRACKING
# ──────────────────────────────────────────────

def _init_progress(room_id, offered_skill, requested_skill):
    """Initialize progress items for both skills."""
    for skill_name in [offered_skill, requested_skill]:
        if not skill_name:
            continue
        prog_id = f"{room_id}_{skill_name.replace(' ', '_').lower()}"
        db.collection('skillroom_progress').document(prog_id).set({
            'progressId': prog_id,
            'roomId': room_id,
            'skillName': skill_name,
            'status': 'in_progress',
            'updatedAt': firestore.SERVER_TIMESTAMP,
        }, merge=True)


def get_room_progress(room_id):
    """Return progress items for a room."""
    items = []
    try:
        q = db.collection('skillroom_progress').where('roomId', '==', room_id).stream()
        for doc in q:
            data = doc.to_dict()
            data['id'] = doc.id
            items.append(data)
    except Exception:
        pass
    return items


def update_progress(progress_id, status):
    """Update a single progress item's status."""
    if status not in ('in_progress', 'completed'):
        return False
    try:
        db.collection('skillroom_progress').document(progress_id).update({
            'status': status,
            'updatedAt': firestore.SERVER_TIMESTAMP,
        })
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  MEETING LINK
# ──────────────────────────────────────────────

def set_meeting_link(room_id, link, platform=''):
    """Set or update the meeting link for a room."""
    try:
        db.collection('skillrooms').document(room_id).update({
            'meetingLink': link,
            'meetingPlatform': platform,
        })
        _add_system_message(room_id, f"Meeting link added ({platform})")
        return True
    except Exception:
        return False


def clear_meeting_link(room_id):
    """Remove the meeting link."""
    try:
        db.collection('skillrooms').document(room_id).update({
            'meetingLink': '',
            'meetingPlatform': '',
        })
        return True
    except Exception:
        return False
