"""
咨询师日历同步服务
用于管理咨询师的个人日程和休息时间，自动屏蔽冲突时段
"""
from datetime import date, time, datetime, timedelta
from typing import List, Optional, Tuple, Dict, Any
from models import db, CalendarEvent, CalendarEventType, Counselor, TimeSlot, Appointment, AppointmentStatus
from config import config


class CalendarService:
    """日历服务类"""
    
    @classmethod
    def create_event(cls, counselor_id: int, event_type: str, title: str,
                    event_date: date, start_time: time, end_time: time,
                    description: str = None, is_recurring: bool = False,
                    recurrence_rule: str = None, recurrence_end_date: date = None) -> Tuple[Optional[CalendarEvent], Optional[str]]:
        """创建日历事件"""
        counselor = Counselor.query.get(counselor_id)
        if not counselor:
            return None, "咨询师不存在"
        
        if start_time >= end_time:
            return None, "开始时间必须早于结束时间"
        
        try:
            event_type_enum = CalendarEventType(event_type)
        except ValueError:
            return None, f"无效的事件类型，可选：{[e.value for e in CalendarEventType]}"
        
        overlapping = cls._check_overlapping_events(
            counselor_id, event_date, start_time, end_time
        )
        
        if overlapping:
            return None, f"时段与已有事件冲突: {overlapping.title}"
        
        overlapping_appointments = cls._check_overlapping_appointments(
            counselor_id, event_date, start_time, end_time
        )
        
        if overlapping_appointments:
            return None, "时段与已有预约冲突，无法创建事件"
        
        event = CalendarEvent(
            counselor_id=counselor_id,
            event_type=event_type_enum,
            title=title,
            description=description,
            date=event_date,
            start_time=start_time,
            end_time=end_time,
            is_recurring=is_recurring,
            recurrence_rule=recurrence_rule,
            recurrence_end_date=recurrence_end_date
        )
        
        db.session.add(event)
        
        cls._block_conflicting_slots(counselor_id, event_date, start_time, end_time)
        
        db.session.commit()
        
        return event, None
    
    @classmethod
    def _check_overlapping_events(cls, counselor_id: int, check_date: date,
                                   start: time, end: time) -> Optional[CalendarEvent]:
        """检查是否有重叠的日历事件"""
        events = CalendarEvent.query.filter_by(
            counselor_id=counselor_id,
            date=check_date,
            is_active=True
        ).all()
        
        for event in events:
            if event.overlaps_with(check_date, start, end):
                return event
        
        return None
    
    @classmethod
    def _check_overlapping_appointments(cls, counselor_id: int, check_date: date,
                                          start: time, end: time) -> List[Appointment]:
        """检查是否有重叠的预约"""
        overlapping_slots = TimeSlot.query.filter(
            TimeSlot.counselor_id == counselor_id,
            TimeSlot.date == check_date,
            TimeSlot.start_time < end,
            TimeSlot.end_time > start
        ).all()
        
        if not overlapping_slots:
            return []
        
        slot_ids = [s.id for s in overlapping_slots]
        
        appointments = Appointment.query.filter(
            Appointment.counselor_id == counselor_id,
            Appointment.time_slot_id.in_(slot_ids),
            Appointment.status.in_([AppointmentStatus.LOCKED, AppointmentStatus.CONFIRMED])
        ).all()
        
        return appointments
    
    @classmethod
    def _block_conflicting_slots(cls, counselor_id: int, event_date: date,
                                  start: time, end: time):
        """屏蔽冲突的可约时段"""
        overlapping_slots = TimeSlot.query.filter(
            TimeSlot.counselor_id == counselor_id,
            TimeSlot.date == event_date,
            TimeSlot.start_time < end,
            TimeSlot.end_time > start,
            TimeSlot.is_available == True
        ).all()
        
        for slot in overlapping_slots:
            slot.is_available = False
    
    @classmethod
    def get_counselor_events(cls, counselor_id: int, start_date: date = None,
                              end_date: date = None) -> List[CalendarEvent]:
        """获取咨询师的日历事件"""
        query = CalendarEvent.query.filter_by(
            counselor_id=counselor_id,
            is_active=True
        )
        
        if start_date:
            query = query.filter(CalendarEvent.date >= start_date)
        if end_date:
            query = query.filter(CalendarEvent.date <= end_date)
        
        return query.order_by(CalendarEvent.date, CalendarEvent.start_time).all()
    
    @classmethod
    def get_event(cls, event_id: int) -> Optional[CalendarEvent]:
        """获取日历事件详情"""
        return CalendarEvent.query.get(event_id)
    
    @classmethod
    def update_event(cls, event_id: int, **kwargs) -> Tuple[Optional[CalendarEvent], Optional[str]]:
        """更新日历事件"""
        event = CalendarEvent.query.get(event_id)
        if not event:
            return None, "事件不存在"
        
        counselor_id = event.counselor_id
        check_date = kwargs.get('date', event.date)
        check_start = kwargs.get('start_time', event.start_time)
        check_end = kwargs.get('end_time', event.end_time)
        
        if 'start_time' in kwargs or 'end_time' in kwargs or 'date' in kwargs:
            overlapping = cls._check_overlapping_events(
                counselor_id, check_date, check_start, check_end
            )
            if overlapping and overlapping.id != event_id:
                return None, f"时段与已有事件冲突: {overlapping.title}"
            
            overlapping_appointments = cls._check_overlapping_appointments(
                counselor_id, check_date, check_start, check_end
            )
            if overlapping_appointments:
                return None, "时段与已有预约冲突"
        
        allowed_fields = ['title', 'description', 'date', 'start_time', 'end_time',
                        'is_recurring', 'recurrence_rule', 'recurrence_end_date']
        
        if 'event_type' in kwargs:
            try:
                event.event_type = CalendarEventType(kwargs['event_type'])
            except ValueError:
                return None, "无效的事件类型"
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(event, key, value)
        
        db.session.commit()
        
        return event, None
    
    @classmethod
    def delete_event(cls, event_id: int) -> Tuple[bool, Optional[str]]:
        """删除日历事件（软删除）"""
        event = CalendarEvent.query.get(event_id)
        if not event:
            return False, "事件不存在"
        
        event.is_active = False
        db.session.commit()
        
        return True, None
    
    @classmethod
    def check_slot_available(cls, counselor_id: int, check_date: date,
                            start: time, end: time) -> Tuple[bool, Optional[str]]:
        """检查时段是否可用（无日历事件冲突）"""
        overlapping_event = cls._check_overlapping_events(
            counselor_id, check_date, start, end
        )
        
        if overlapping_event:
            return False, f"时段被日历事件占用: {overlapping_event.title}"
        
        return True, None
    
    @classmethod
    def get_available_slots_with_calendar_check(cls, counselor_id: int, target_date: date = None) -> List[Dict[str, Any]]:
        """获取可用时段（同时检查日历事件）"""
        from services.counselors import CounselorsService
        from services.appointments import AppointmentsService
        
        base_slots = CounselorsService.get_available_slots(counselor_id, target_date)
        
        available_slots = []
        for slot in base_slots:
            is_available, reason = cls.check_slot_available(
                counselor_id, slot.date, slot.start_time, slot.end_time
            )
            
            if is_available:
                slot_dict = slot.to_dict()
                slot_dict['blocked_by_calendar'] = False
                available_slots.append(slot_dict)
        
        return available_slots
    
    @classmethod
    def create_vacation(cls, counselor_id: int, start_date: date, end_date: date,
                         title: str = "休假", description: str = None) -> Tuple[int, Optional[str]]:
        """创建整段休假（每天创建全天事件）"""
        if start_date > end_date:
            return 0, "开始日期不能晚于结束日期"
        
        from datetime import timedelta
        
        created_count = 0
        current_date = start_date
        
        while current_date <= end_date:
            event, error = cls.create_event(
                counselor_id=counselor_id,
                event_type=CalendarEventType.VACATION.value,
                title=title,
                event_date=current_date,
                start_time=time(0, 0),
                end_time=time(23, 59),
                description=description
            )
            
            if event:
                created_count += 1
            
            current_date += timedelta(days=1)
        
        return created_count, None if created_count > 0 else "没有创建任何事件"
