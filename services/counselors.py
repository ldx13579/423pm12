"""
咨询师服务
"""
from datetime import datetime, date, time
from typing import List, Optional, Dict, Any
from models import db, Counselor, TimeSlot
from config import config


class CounselorsService:
    """咨询师服务类"""
    
    @classmethod
    def create_counselor(cls, name: str, phone: str, license_number: str,
                         specialties: List[str], consultation_types: List[str],
                         email: str = None, bio: str = None, 
                         experience_years: int = 0) -> tuple:
        """创建咨询师"""
        existing = Counselor.query.filter_by(phone=phone).first()
        if existing:
            return None, "该手机号已被注册"
        
        existing = Counselor.query.filter_by(license_number=license_number).first()
        if existing:
            return None, "该执业证号已被注册"
        
        for specialty in specialties:
            if specialty not in config.COUNSELOR_SPECIALTIES:
                return None, f"不支持的专长: {specialty}，可选：{', '.join(config.COUNSELOR_SPECIALTIES)}"
        
        for ct in consultation_types:
            if ct not in config.CONSULTATION_TYPES:
                return None, f"不支持的咨询方式: {ct}，可选：{', '.join(config.CONSULTATION_TYPES)}"
        
        counselor = Counselor(
            name=name,
            phone=phone,
            email=email,
            license_number=license_number,
            bio=bio,
            experience_years=experience_years,
            specialties=','.join(specialties),
            consultation_types=','.join(consultation_types)
        )
        
        db.session.add(counselor)
        db.session.commit()
        
        return counselor, None
    
    @classmethod
    def get_counselor(cls, counselor_id: int) -> Optional[Counselor]:
        """获取咨询师详情"""
        return Counselor.query.get(counselor_id)
    
    @classmethod
    def search_counselors(cls, specialty: str = None, consultation_type: str = None,
                          available_date: date = None, min_rating: float = None) -> List[Counselor]:
        """筛选咨询师"""
        query = Counselor.query.filter_by(is_active=True)
        
        if specialty:
            query = query.filter(Counselor.specialties.like(f'%{specialty}%'))
        
        if consultation_type:
            query = query.filter(Counselor.consultation_types.like(f'%{consultation_type}%'))
        
        if min_rating:
            query = query.filter(Counselor.rating >= min_rating)
        
        if available_date:
            counselor_ids = db.session.query(TimeSlot.counselor_id).filter(
                TimeSlot.date == available_date,
                TimeSlot.is_available == True
            ).distinct().all()
            counselor_ids = [cid[0] for cid in counselor_ids]
            if counselor_ids:
                query = query.filter(Counselor.id.in_(counselor_ids))
            else:
                return []
        
        return query.order_by(Counselor.rating.desc()).all()
    
    @classmethod
    def get_available_slots(cls, counselor_id: int, target_date: date = None) -> List[TimeSlot]:
        """获取咨询师可约时段"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return []
        
        query = TimeSlot.query.filter_by(
            counselor_id=counselor_id,
            is_available=True
        )
        
        if target_date:
            query = query.filter_by(date=target_date)
        else:
            today = date.today()
            query = query.filter(TimeSlot.date >= today)
        
        slots = query.order_by(TimeSlot.date, TimeSlot.start_time).all()
        
        from services.appointments import AppointmentsService
        available_slots = [slot for slot in slots if not AppointmentsService.is_slot_locked(slot.id)]
        
        return available_slots
    
    @classmethod
    def add_time_slot(cls, counselor_id: int, slot_date: date, 
                      start_time: time, end_time: time) -> tuple:
        """添加可约时段"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return None, "咨询师不存在"
        
        if start_time >= end_time:
            return None, "开始时间必须早于结束时间"
        
        existing = TimeSlot.query.filter_by(
            counselor_id=counselor_id,
            date=slot_date,
            start_time=start_time
        ).first()
        
        if existing:
            return None, "该时段已存在"
        
        overlapping = TimeSlot.query.filter(
            TimeSlot.counselor_id == counselor_id,
            TimeSlot.date == slot_date,
            TimeSlot.start_time < end_time,
            TimeSlot.end_time > start_time
        ).first()
        
        if overlapping:
            return None, "时段与已有安排冲突"
        
        slot = TimeSlot(
            counselor_id=counselor_id,
            date=slot_date,
            start_time=start_time,
            end_time=end_time
        )
        
        db.session.add(slot)
        db.session.commit()
        
        return slot, None
    
    @classmethod
    def add_recurring_slots(cls, counselor_id: int, start_date: date, end_date: date,
                            weekdays: List[int], start_time: time, end_time: time) -> tuple:
        """批量添加重复时段（每周）"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return None, "咨询师不存在"
        
        if start_date > end_date:
            return None, "开始日期不能晚于结束日期"
        
        if not weekdays:
            return None, "请指定星期几"
        
        if start_time >= end_time:
            return None, "开始时间必须早于结束时间"
        
        from datetime import timedelta
        
        added_count = 0
        current_date = start_date
        
        while current_date <= end_date:
            if current_date.weekday() in weekdays:
                slot, error = cls.add_time_slot(
                    counselor_id, current_date, start_time, end_time
                )
                if slot:
                    slot.is_recurring = True
                    added_count += 1
            
            current_date += timedelta(days=1)
        
        db.session.commit()
        
        return added_count, None
    
    @classmethod
    def update_counselor(cls, counselor_id: int, **kwargs) -> tuple:
        """更新咨询师信息"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return None, "咨询师不存在"
        
        allowed_fields = ['name', 'email', 'bio', 'experience_years', 'is_active']
        
        if 'specialties' in kwargs:
            specialties = kwargs['specialties']
            for specialty in specialties:
                if specialty not in config.COUNSELOR_SPECIALTIES:
                    return None, f"不支持的专长: {specialty}"
            counselor.specialties = ','.join(specialties)
        
        if 'consultation_types' in kwargs:
            ct_list = kwargs['consultation_types']
            for ct in ct_list:
                if ct not in config.CONSULTATION_TYPES:
                    return None, f"不支持的咨询方式: {ct}"
            counselor.consultation_types = ','.join(ct_list)
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(counselor, key, value)
        
        db.session.commit()
        
        return counselor, None
