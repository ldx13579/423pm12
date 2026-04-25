"""
预约服务
"""
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from models import db, Appointment, AppointmentStatus, TimeSlot, User, Counselor
from config import config


class AppointmentsService:
    """预约服务类"""
    
    _locked_slots: Dict[int, Dict[str, Any]] = {}
    
    @classmethod
    def lock_slot(cls, user_id: int, slot_id: int) -> tuple:
        """锁定预约时段"""
        from models import TimeSlot
        
        slot = TimeSlot.query.get(slot_id)
        if not slot:
            return None, "时段不存在"
        
        if not slot.is_available:
            return None, "时段不可用"
        
        if cls.is_slot_locked(slot_id):
            return None, "时段已被锁定"
        
        existing_lock = Appointment.query.filter_by(
            user_id=user_id,
            time_slot_id=slot_id,
            status=AppointmentStatus.LOCKED
        ).first()
        
        if existing_lock and not existing_lock.is_lock_expired():
            return existing_lock, "您已锁定该时段"
        
        locked_at = datetime.utcnow()
        lock_expires_at = locked_at + timedelta(minutes=config.LOCK_DURATION_MINUTES)
        
        appointment = Appointment(
            user_id=user_id,
            counselor_id=slot.counselor_id,
            time_slot_id=slot_id,
            status=AppointmentStatus.LOCKED,
            consultation_type='',
            locked_at=locked_at,
            lock_expires_at=lock_expires_at
        )
        
        db.session.add(appointment)
        db.session.commit()
        
        cls._locked_slots[slot_id] = {
            'appointment_id': appointment.id,
            'user_id': user_id,
            'locked_at': locked_at,
            'expires_at': lock_expires_at
        }
        
        return appointment, None
    
    @classmethod
    def is_slot_locked(cls, slot_id: int) -> bool:
        """检查时段是否被锁定"""
        if slot_id in cls._locked_slots:
            lock_info = cls._locked_slots[slot_id]
            if datetime.utcnow() < lock_info['expires_at']:
                return True
            else:
                del cls._locked_slots[slot_id]
        
        from models import Appointment, AppointmentStatus
        active_lock = Appointment.query.filter_by(
            time_slot_id=slot_id,
            status=AppointmentStatus.LOCKED
        ).first()
        
        if active_lock and not active_lock.is_lock_expired():
            cls._locked_slots[slot_id] = {
                'appointment_id': active_lock.id,
                'user_id': active_lock.user_id,
                'locked_at': active_lock.locked_at,
                'expires_at': active_lock.lock_expires_at
            }
            return True
        
        return False
    
    @classmethod
    def confirm_appointment(cls, appointment_id: int, consultation_type: str, 
                            problem_description: str = '') -> tuple:
        """确认预约"""
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return None, "预约不存在"
        
        if not appointment.can_be_confirmed():
            return None, "预约已过期或已确认"
        
        if consultation_type not in config.CONSULTATION_TYPES:
            return None, f"无效的咨询方式，可选：{', '.join(config.CONSULTATION_TYPES)}"
        
        counselor = Counselor.query.get(appointment.counselor_id)
        if counselor and consultation_type not in counselor.get_consultation_types_list():
            return None, "该咨询师不支持此咨询方式"
        
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.consultation_type = consultation_type
        appointment.problem_description = problem_description
        appointment.confirmed_at = datetime.utcnow()
        
        if appointment.time_slot_id:
            slot = TimeSlot.query.get(appointment.time_slot_id)
            if slot:
                slot.is_available = False
        
        db.session.commit()
        
        if appointment.time_slot_id in cls._locked_slots:
            del cls._locked_slots[appointment.time_slot_id]
        
        return appointment, None
    
    @classmethod
    def cancel_appointment(cls, appointment_id: int, cancel_reason: str = '') -> tuple:
        """取消预约"""
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return None, "预约不存在"
        
        if appointment.status not in [AppointmentStatus.LOCKED, AppointmentStatus.CONFIRMED]:
            return None, "预约状态不可取消"
        
        if appointment.status == AppointmentStatus.LOCKED:
            appointment.status = AppointmentStatus.CANCELLED
            appointment.cancelled_at = datetime.utcnow()
            appointment.cancel_reason = cancel_reason
            appointment.is_free_cancellation = True
            
            if appointment.time_slot_id:
                slot = TimeSlot.query.get(appointment.time_slot_id)
                if slot:
                    slot.is_available = True
            
            db.session.commit()
            
            if appointment.time_slot_id in cls._locked_slots:
                del cls._locked_slots[appointment.time_slot_id]
            
            return appointment, None
        
        is_free = appointment.can_cancel_free()
        
        if not is_free:
            user = User.query.get(appointment.user_id)
            if user and user.appointment_quota > 0:
                user.appointment_quota -= 1
            else:
                return None, "预约额度不足，请先充值"
        
        appointment.status = AppointmentStatus.CANCELLED
        appointment.cancelled_at = datetime.utcnow()
        appointment.cancel_reason = cancel_reason
        appointment.is_free_cancellation = is_free
        
        if appointment.time_slot_id:
            slot = TimeSlot.query.get(appointment.time_slot_id)
            if slot:
                slot.is_available = True
        
        db.session.commit()
        
        return appointment, None
    
    @classmethod
    def get_user_appointments(cls, user_id: int, status: str = None) -> List[Appointment]:
        """获取用户预约列表"""
        query = Appointment.query.filter_by(user_id=user_id)
        
        if status:
            try:
                status_enum = AppointmentStatus(status)
                query = query.filter_by(status=status_enum)
            except ValueError:
                pass
        
        return query.order_by(Appointment.created_at.desc()).all()
    
    @classmethod
    def get_appointment(cls, appointment_id: int) -> Optional[Appointment]:
        """获取预约详情"""
        return Appointment.query.get(appointment_id)
    
    @classmethod
    def check_expired_locks(cls) -> int:
        """检查并清理过期的锁定"""
        from models import Appointment, AppointmentStatus, TimeSlot
        
        expired_count = 0
        now = datetime.utcnow()
        
        expired_locks = Appointment.query.filter(
            Appointment.status == AppointmentStatus.LOCKED,
            Appointment.lock_expires_at < now
        ).all()
        
        for appointment in expired_locks:
            appointment.status = AppointmentStatus.CANCELLED
            appointment.cancelled_at = now
            appointment.cancel_reason = "锁定超时自动取消"
            
            if appointment.time_slot_id:
                slot = TimeSlot.query.get(appointment.time_slot_id)
                if slot:
                    slot.is_available = True
                
                if appointment.time_slot_id in cls._locked_slots:
                    del cls._locked_slots[appointment.time_slot_id]
            
            expired_count += 1
        
        if expired_count > 0:
            db.session.commit()
        
        return expired_count
