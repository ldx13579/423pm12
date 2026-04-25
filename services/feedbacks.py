"""
反馈服务
"""
from datetime import datetime
from typing import List, Optional, Tuple
from models import db, Feedback, Appointment, AppointmentStatus, Counselor
from config import config


class FeedbacksService:
    """反馈服务类"""
    
    @staticmethod
    def _update_counselor_rating(counselor_id: int):
        """更新咨询师评分"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return
        
        feedbacks = Feedback.query.filter_by(
            counselor_id=counselor_id,
            is_reviewed=False
        ).all()
        
        if not feedbacks:
            return
        
        total_rating = sum(f.rating for f in feedbacks)
        count = len(feedbacks)
        
        if counselor.review_count == 0:
            counselor.rating = total_rating / count
        else:
            old_total = counselor.rating * counselor.review_count
            new_total = old_total + total_rating
            new_count = counselor.review_count + count
            counselor.rating = new_total / new_count
        
        counselor.review_count += count
        
        for f in feedbacks:
            f.is_reviewed = True
        
        db.session.commit()
    
    @classmethod
    def submit_feedback(cls, appointment_id: int, rating: int, 
                        comment: str = None, is_anonymous: bool = True) -> Tuple[Optional[Feedback], Optional[str]]:
        """提交反馈"""
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return None, "预约不存在"
        
        if appointment.status != AppointmentStatus.COMPLETED:
            return None, "只能对已完成的预约提交反馈"
        
        existing_feedback = Feedback.query.filter_by(
            appointment_id=appointment_id
        ).first()
        
        if existing_feedback:
            return None, "该预约已提交过反馈"
        
        if rating < 1 or rating > 5:
            return None, "评分必须在 1-5 之间"
        
        needs_review = rating <= config.SCORE_THRESHOLD_FOR_REVIEW
        
        feedback = Feedback(
            appointment_id=appointment_id,
            user_id=appointment.user_id,
            counselor_id=appointment.counselor_id,
            rating=rating,
            comment=comment,
            is_anonymous=is_anonymous,
            needs_review=needs_review
        )
        
        db.session.add(feedback)
        db.session.commit()
        
        if not needs_review:
            cls._update_counselor_rating(appointment.counselor_id)
        
        return feedback, None
    
    @classmethod
    def get_feedback(cls, feedback_id: int) -> Optional[Feedback]:
        """获取反馈详情"""
        return Feedback.query.get(feedback_id)
    
    @classmethod
    def get_appointment_feedback(cls, appointment_id: int) -> Optional[Feedback]:
        """获取预约的反馈"""
        return Feedback.query.filter_by(appointment_id=appointment_id).first()
    
    @classmethod
    def get_counselor_feedbacks(cls, counselor_id: int, include_anonymous: bool = True) -> List[Feedback]:
        """获取咨询师的反馈列表"""
        query = Feedback.query.filter_by(counselor_id=counselor_id)
        
        if not include_anonymous:
            query = query.filter_by(is_anonymous=False)
        
        return query.order_by(Feedback.created_at.desc()).all()
    
    @classmethod
    def get_user_feedbacks(cls, user_id: int) -> List[Feedback]:
        """获取用户的反馈列表"""
        return Feedback.query.filter_by(
            user_id=user_id
        ).order_by(Feedback.created_at.desc()).all()
    
    @classmethod
    def get_feedbacks_for_review(cls) -> List[Feedback]:
        """获取需要复核的反馈列表"""
        return Feedback.query.filter_by(
            needs_review=True,
            is_reviewed=False
        ).order_by(Feedback.created_at.asc()).all()
    
    @classmethod
    def review_feedback(cls, feedback_id: int, reviewer_note: str = None, 
                        approve_rating: bool = True) -> Tuple[Optional[Feedback], Optional[str]]:
        """复核反馈"""
        feedback = Feedback.query.get(feedback_id)
        if not feedback:
            return None, "反馈不存在"
        
        if not feedback.needs_review:
            return None, "该反馈无需复核"
        
        if feedback.is_reviewed:
            return None, "该反馈已复核"
        
        feedback.is_reviewed = True
        feedback.reviewer_note = reviewer_note
        
        if approve_rating:
            cls._update_counselor_rating(feedback.counselor_id)
        
        db.session.commit()
        
        return feedback, None
    
    @classmethod
    def can_submit_feedback(cls, appointment_id: int) -> Tuple[bool, Optional[str]]:
        """检查是否可以提交反馈"""
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return False, "预约不存在"
        
        if appointment.status != AppointmentStatus.COMPLETED:
            return False, "只能对已完成的预约提交反馈"
        
        existing_feedback = Feedback.query.filter_by(
            appointment_id=appointment_id
        ).first()
        
        if existing_feedback:
            return False, "该预约已提交过反馈"
        
        return True, None
