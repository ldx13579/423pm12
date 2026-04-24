"""
数据库模型定义
"""
from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Enum as SQLEnum
from enum import Enum
from config import config

db = SQLAlchemy()


class AppointmentStatus(Enum):
    LOCKED = 'locked'
    CONFIRMED = 'confirmed'
    CANCELLED = 'cancelled'
    COMPLETED = 'completed'
    NO_SHOW = 'no_show'


class Counselor(db.Model):
    """咨询师模型"""
    __tablename__ = 'counselors'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=True)
    license_number = db.Column(db.String(50), unique=True, nullable=False)
    bio = db.Column(db.Text, nullable=True)
    experience_years = db.Column(db.Integer, default=0)
    specialties = db.Column(db.Text, nullable=False)
    consultation_types = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    rating = db.Column(db.Float, default=5.0)
    review_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    slots = db.relationship('TimeSlot', backref='counselor', lazy=True, cascade='all, delete-orphan')
    appointments = db.relationship('Appointment', backref='counselor', lazy=True)
    
    def get_specialties_list(self):
        return [s.strip() for s in self.specialties.split(',')] if self.specialties else []
    
    def get_consultation_types_list(self):
        return [t.strip() for t in self.consultation_types.split(',')] if self.consultation_types else []
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'phone': self.phone,
            'email': self.email,
            'license_number': self.license_number,
            'bio': self.bio,
            'experience_years': self.experience_years,
            'specialties': self.get_specialties_list(),
            'consultation_types': self.get_consultation_types_list(),
            'is_active': self.is_active,
            'rating': self.rating,
            'review_count': self.review_count
        }


class TimeSlot(db.Model):
    """咨询时段模型"""
    __tablename__ = 'time_slots'
    
    id = db.Column(db.Integer, primary_key=True)
    counselor_id = db.Column(db.Integer, db.ForeignKey('counselors.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    is_recurring = db.Column(db.Boolean, default=False)
    recurrence_rule = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def is_locked(self):
        return AppointmentsService.is_slot_locked(self.id)
    
    def to_dict(self):
        return {
            'id': self.id,
            'counselor_id': self.counselor_id,
            'counselor_name': self.counselor.name,
            'date': self.date.isoformat(),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'is_available': self.is_available,
            'is_locked': self.is_locked()
        }


class User(db.Model):
    """用户模型"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(100), unique=True, nullable=True)
    has_completed_questionnaire = db.Column(db.Boolean, default=False)
    last_questionnaire_completed = db.Column(db.DateTime, nullable=True)
    appointment_quota = db.Column(db.Integer, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    questionnaires = db.relationship('QuestionnaireResponse', backref='user', lazy=True)
    appointments = db.relationship('Appointment', backref='user', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'phone': self.phone,
            'name': self.name,
            'email': self.email,
            'has_completed_questionnaire': self.has_completed_questionnaire,
            'last_questionnaire_completed': self.last_questionnaire_completed.isoformat() if self.last_questionnaire_completed else None,
            'appointment_quota': self.appointment_quota
        }


class QuestionnaireResponse(db.Model):
    """心理自评问卷回答模型"""
    __tablename__ = 'questionnaire_responses'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    answers = db.Column(db.Text, nullable=False)
    total_score = db.Column(db.Integer, default=0)
    severity_level = db.Column(db.String(50), nullable=True)
    recommended_specialties = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_answers_dict(self):
        import json
        return json.loads(self.answers) if self.answers else {}
    
    def get_recommended_specialties_list(self):
        return [s.strip() for s in self.recommended_specialties.split(',')] if self.recommended_specialties else []
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'answers': self.get_answers_dict(),
            'total_score': self.total_score,
            'severity_level': self.severity_level,
            'recommended_specialties': self.get_recommended_specialties_list(),
            'created_at': self.created_at.isoformat()
        }


class Appointment(db.Model):
    """预约模型"""
    __tablename__ = 'appointments'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    counselor_id = db.Column(db.Integer, db.ForeignKey('counselors.id'), nullable=False)
    time_slot_id = db.Column(db.Integer, db.ForeignKey('time_slots.id'), nullable=True)
    status = db.Column(SQLEnum(AppointmentStatus), default=AppointmentStatus.LOCKED)
    
    consultation_type = db.Column(db.String(50), nullable=False)
    problem_description = db.Column(db.Text, nullable=True)
    cancel_reason = db.Column(db.Text, nullable=True)
    is_free_cancellation = db.Column(db.Boolean, default=True)
    locked_at = db.Column(db.DateTime, nullable=True)
    lock_expires_at = db.Column(db.DateTime, nullable=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    feedback = db.relationship('Feedback', backref='appointment', uselist=False, lazy=True)
    time_slot = db.relationship('TimeSlot', backref='appointments', lazy=True)
    
    def is_lock_expired(self):
        if self.lock_expires_at:
            return datetime.utcnow() > self.lock_expires_at
        return False
    
    def can_be_confirmed(self):
        return self.status == AppointmentStatus.LOCKED and not self.is_lock_expired()
    
    def can_cancel_free(self):
        if self.time_slot:
            appointment_datetime = datetime.combine(self.time_slot.date, self.time_slot.start_time)
            hours_before = (appointment_datetime - datetime.utcnow()).total_seconds() / 3600
            return hours_before > config.FREE_CANCEL_HOURS_BEFORE
        return True
    
    def get_cancellation_deadline(self):
        if self.time_slot:
            appointment_datetime = datetime.combine(self.time_slot.date, self.time_slot.start_time)
            return appointment_datetime - timedelta(hours=config.FREE_CANCEL_HOURS_BEFORE)
        return None
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'counselor_id': self.counselor_id,
            'counselor_name': self.counselor.name,
            'time_slot_id': self.time_slot_id,
            'status': self.status.value,
            'consultation_type': self.consultation_type,
            'problem_description': self.problem_description,
            'cancel_reason': self.cancel_reason,
            'is_free_cancellation': self.is_free_cancellation,
            'locked_at': self.locked_at.isoformat() if self.locked_at else None,
            'lock_expires_at': self.lock_expires_at.isoformat() if self.lock_expires_at else None,
            'confirmed_at': self.confirmed_at.isoformat() if self.confirmed_at else None,
            'cancelled_at': self.cancelled_at.isoformat() if self.cancelled_at else None,
            'is_lock_expired': self.is_lock_expired()
        }


class Feedback(db.Model):
    """反馈模型"""
    __tablename__ = 'feedbacks'
    
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    counselor_id = db.Column(db.Integer, db.ForeignKey('counselors.id'), nullable=False)
    
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=True)
    is_anonymous = db.Column(db.Boolean, default=True)
    needs_review = db.Column(db.Boolean, default=False)
    is_reviewed = db.Column(db.Boolean, default=False)
    reviewer_note = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'appointment_id': self.appointment_id,
            'rating': self.rating,
            'comment': self.comment,
            'is_anonymous': self.is_anonymous,
            'needs_review': self.needs_review,
            'is_reviewed': self.is_reviewed,
            'created_at': self.created_at.isoformat()
        }


class Notification(db.Model):
    """通知模型"""
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=True)
    
    notification_type = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_sent = db.Column(db.Boolean, default=False)
    sent_at = db.Column(db.DateTime, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'appointment_id': self.appointment_id,
            'notification_type': self.notification_type,
            'phone': self.phone,
            'message': self.message,
            'is_sent': self.is_sent,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None
        }


from services.appointments import AppointmentsService
