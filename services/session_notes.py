"""
会话记录与安全笔记服务
允许用户私密记录咨询收获和下一步计划
"""
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any
import base64
import hashlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend

from models import db, SessionNote, User, Appointment, AppointmentStatus, Counselor
from config import config


class SessionNoteService:
    """会话笔记服务类"""
    
    @staticmethod
    def _generate_key(password: str, salt: bytes = None) -> Tuple[bytes, bytes]:
        """生成加密密钥"""
        if salt is None:
            salt = os.urandom(16)
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend()
        )
        
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return key, salt
    
    @staticmethod
    def _encrypt_text(text: str, key: bytes) -> str:
        """加密文本"""
        f = Fernet(key)
        encrypted = f.encrypt(text.encode())
        return base64.urlsafe_b64encode(encrypted).decode()
    
    @staticmethod
    def _decrypt_text(encrypted_text: str, key: bytes) -> str:
        """解密文本"""
        f = Fernet(key)
        encrypted = base64.urlsafe_b64decode(encrypted_text.encode())
        decrypted = f.decrypt(encrypted)
        return decrypted.decode()
    
    @classmethod
    def create_note(cls, user_id: int, appointment_id: int = None,
                    key_insights: str = None, action_items: str = None,
                    next_session_goals: str = None, personal_reflections: str = None,
                    mood_before: int = None, mood_after: int = None,
                    is_private: bool = True, encrypt: bool = False) -> Tuple[Optional[SessionNote], Optional[str]]:
        """创建会话笔记"""
        user = User.query.get(user_id)
        if not user:
            return None, "用户不存在"
        
        counselor_id = None
        if appointment_id:
            appointment = Appointment.query.get(appointment_id)
            if not appointment:
                return None, "预约不存在"
            
            if appointment.user_id != user_id:
                return None, "无权访问此预约"
            
            if appointment.status not in [AppointmentStatus.COMPLETED, AppointmentStatus.CONFIRMED]:
                return None, "只能为已确认或已完成的预约创建笔记"
            
            counselor_id = appointment.counselor_id
            
            existing_note = SessionNote.query.filter_by(
                appointment_id=appointment_id,
                user_id=user_id
            ).first()
            
            if existing_note:
                return None, "该预约已存在笔记，请使用更新功能"
        
        if mood_before is not None and (mood_before < 1 or mood_before > 10):
            return None, "心情评分应在1-10之间"
        
        if mood_after is not None and (mood_after < 1 or mood_after > 10):
            return None, "心情评分应在1-10之间"
        
        note = SessionNote(
            user_id=user_id,
            appointment_id=appointment_id,
            counselor_id=counselor_id,
            key_insights=key_insights,
            action_items=action_items,
            next_session_goals=next_session_goals,
            personal_reflections=personal_reflections,
            mood_before=mood_before,
            mood_after=mood_after,
            is_private=is_private,
            is_encrypted=False
        )
        
        db.session.add(note)
        db.session.commit()
        
        return note, None
    
    @classmethod
    def get_note(cls, note_id: int, user_id: int) -> Tuple[Optional[SessionNote], Optional[str]]:
        """获取笔记详情"""
        note = SessionNote.query.get(note_id)
        if not note:
            return None, "笔记不存在"
        
        if note.user_id != user_id:
            return None, "无权访问此笔记"
        
        return note, None
    
    @classmethod
    def get_user_notes(cls, user_id: int, counselor_id: int = None,
                        include_private: bool = True) -> List[SessionNote]:
        """获取用户的笔记列表"""
        query = SessionNote.query.filter_by(user_id=user_id)
        
        if counselor_id:
            query = query.filter_by(counselor_id=counselor_id)
        
        if not include_private:
            query = query.filter_by(is_private=False)
        
        return query.order_by(SessionNote.created_at.desc()).all()
    
    @classmethod
    def get_appointment_note(cls, appointment_id: int, user_id: int) -> Tuple[Optional[SessionNote], Optional[str]]:
        """获取预约对应的笔记"""
        note = SessionNote.query.filter_by(
            appointment_id=appointment_id,
            user_id=user_id
        ).first()
        
        if not note:
            return None, "该预约没有笔记"
        
        return note, None
    
    @classmethod
    def update_note(cls, note_id: int, user_id: int, **kwargs) -> Tuple[Optional[SessionNote], Optional[str]]:
        """更新笔记"""
        note, error = cls.get_note(note_id, user_id)
        if error:
            return None, error
        
        allowed_fields = [
            'key_insights', 'action_items', 'next_session_goals',
            'personal_reflections', 'mood_before', 'mood_after', 'is_private'
        ]
        
        if 'mood_before' in kwargs:
            mood = kwargs['mood_before']
            if mood is not None and (mood < 1 or mood > 10):
                return None, "心情评分应在1-10之间"
        
        if 'mood_after' in kwargs:
            mood = kwargs['mood_after']
            if mood is not None and (mood < 1 or mood > 10):
                return None, "心情评分应在1-10之间"
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(note, key, value)
        
        db.session.commit()
        
        return note, None
    
    @classmethod
    def delete_note(cls, note_id: int, user_id: int) -> Tuple[bool, Optional[str]]:
        """删除笔记"""
        note, error = cls.get_note(note_id, user_id)
        if error:
            return False, error
        
        db.session.delete(note)
        db.session.commit()
        
        return True, None
    
    @classmethod
    def get_notes_summary(cls, user_id: int, days: int = 90) -> Dict[str, Any]:
        """获取笔记统计摘要"""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        notes = SessionNote.query.filter(
            SessionNote.user_id == user_id,
            SessionNote.created_at >= cutoff_date
        ).all()
        
        if not notes:
            return {
                'total_notes': 0,
                'avg_mood_before': None,
                'avg_mood_after': None,
                'mood_improvement': None,
                'period_days': days
            }
        
        mood_before_values = [n.mood_before for n in notes if n.mood_before]
        mood_after_values = [n.mood_after for n in notes if n.mood_after]
        
        avg_mood_before = sum(mood_before_values) / len(mood_before_values) if mood_before_values else None
        avg_mood_after = sum(mood_after_values) / len(mood_after_values) if mood_after_values else None
        
        mood_improvement = None
        if avg_mood_before and avg_mood_after:
            mood_improvement = avg_mood_after - avg_mood_before
        
        return {
            'total_notes': len(notes),
            'avg_mood_before': round(avg_mood_before, 1) if avg_mood_before else None,
            'avg_mood_after': round(avg_mood_after, 1) if avg_mood_after else None,
            'mood_improvement': round(mood_improvement, 1) if mood_improvement else None,
            'period_days': days,
            'mood_trend': cls._analyze_mood_trend(notes)
        }
    
    @staticmethod
    def _analyze_mood_trend(notes: List[SessionNote]) -> str:
        """分析心情趋势"""
        sorted_notes = sorted(notes, key=lambda n: n.created_at)
        
        mood_pairs = [(n.mood_before, n.mood_after) for n in sorted_notes 
                       if n.mood_before and n.mood_after]
        
        if len(mood_pairs) < 2:
            return 'insufficient_data'
        
        improvements = [after - before for before, after in mood_pairs]
        
        positive_count = sum(1 for i in improvements if i > 0)
        negative_count = sum(1 for i in improvements if i < 0)
        
        total_improvement = sum(improvements)
        
        if total_improvement > 2:
            return 'improving'
        elif total_improvement < -2:
            return 'declining'
        else:
            return 'stable'
    
    @classmethod
    def get_action_items_todo(cls, user_id: int) -> List[Dict[str, Any]]:
        """获取待完成的行动项"""
        from datetime import timedelta
        
        recent_notes = SessionNote.query.filter(
            SessionNote.user_id == user_id,
            SessionNote.action_items.isnot(None),
            SessionNote.action_items != ''
        ).order_by(SessionNote.created_at.desc()).limit(5).all()
        
        todos = []
        for note in recent_notes:
            if note.appointment_id:
                appointment = Appointment.query.get(note.appointment_id)
                if appointment and appointment.counselor:
                    counselor_name = appointment.counselor.name
                else:
                    counselor_name = '未知咨询师'
            else:
                counselor_name = '独立笔记'
            
            todos.append({
                'note_id': note.id,
                'counselor_name': counselor_name,
                'action_items': note.action_items,
                'next_goals': note.next_session_goals,
                'created_at': note.created_at.isoformat()
            })
        
        return todos


import os
