"""
通知服务（短信提醒）
"""
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from models import db, Notification, Appointment, AppointmentStatus, User, TimeSlot
from config import config


class NotificationService:
    """通知服务类"""
    
    @staticmethod
    def _generate_appointment_reminder(appointment: Appointment) -> str:
        """生成预约提醒消息"""
        time_slot = appointment.time_slot
        counselor = appointment.counselor
        
        if not time_slot or not counselor:
            return f"您的预约即将开始，请准时参加。"
        
        appointment_date = time_slot.date.strftime('%Y-%m-%d')
        appointment_time = time_slot.start_time.strftime('%H:%M')
        
        message = f"【心理健康中心】预约提醒：\n"
        message += f"您预约了 {counselor.name} 咨询师\n"
        message += f"时间：{appointment_date} {appointment_time}\n"
        message += f"方式：{appointment.consultation_type}\n"
        message += f"请提前做好准备，如需取消请提前操作。"
        
        return message
    
    @staticmethod
    def _generate_confirmation_message(appointment: Appointment) -> str:
        """生成预约确认消息"""
        time_slot = appointment.time_slot
        counselor = appointment.counselor
        
        if not time_slot or not counselor:
            return f"您的预约已确认，请按时参加。"
        
        appointment_date = time_slot.date.strftime('%Y-%m-%d')
        appointment_time = time_slot.start_time.strftime('%H:%M')
        
        message = f"【心理健康中心】预约确认：\n"
        message += f"您已成功预约 {counselor.name} 咨询师\n"
        message += f"时间：{appointment_date} {appointment_time}\n"
        message += f"方式：{appointment.consultation_type}\n"
        message += f"\n咨询前准备指南：\n"
        message += f"1. 请确保环境安静、私密\n"
        message += f"2. 准备好您想咨询的问题清单\n"
        message += f"3. 视频咨询请测试摄像头和麦克风\n"
        message += f"4. 如需取消请在咨询开始2小时前操作\n"
        
        return message
    
    @staticmethod
    def _generate_cancellation_message(appointment: Appointment, is_free: bool) -> str:
        """生成取消通知消息"""
        counselor = appointment.counselor
        counselor_name = counselor.name if counselor else "咨询师"
        
        message = f"【心理健康中心】预约已取消：\n"
        message += f"您与 {counselor_name} 的预约已取消\n"
        
        if is_free:
            message += f"本次取消为免费取消，不扣除预约额度。"
        else:
            message += f"您在咨询开始2小时内取消，已扣除1次预约额度。"
        
        return message
    
    @staticmethod
    def _generate_feedback_invitation(appointment: Appointment) -> str:
        """生成反馈邀请消息"""
        counselor = appointment.counselor
        counselor_name = counselor.name if counselor else "咨询师"
        
        message = f"【心理健康中心】邀请评价：\n"
        message += f"感谢您完成与 {counselor_name} 的咨询\n"
        message += f"请对本次咨询进行匿名评价，帮助我们改进服务：\n"
        message += f"评分（1-5星）+ 可选评价内容\n"
        message += f"回复直接评价即可。"
        
        return message
    
    @classmethod
    def _send_sms_demo(cls, phone: str, message: str) -> Tuple[bool, Optional[str]]:
        """演示版短信发送（实际项目中替换为真实SMS API）"""
        print(f"\n{'='*60}")
        print(f"发送短信到: {phone}")
        print(f"{'='*60}")
        print(f"{message}")
        print(f"{'='*60}\n")
        
        return True, None
    
    @classmethod
    def _send_sms_real(cls, phone: str, message: str) -> Tuple[bool, Optional[str]]:
        """真实短信发送（示例代码，需要配置API）"""
        try:
            cls._send_sms_demo(phone, message)
            return True, None
        except Exception as e:
            return False, str(e)
    
    @classmethod
    def send_sms(cls, phone: str, message: str, user_id: int = None,
                 appointment_id: int = None, notification_type: str = 'general') -> Tuple[Optional[Notification], Optional[str]]:
        """发送短信通知"""
        notification = Notification(
            user_id=user_id,
            appointment_id=appointment_id,
            notification_type=notification_type,
            phone=phone,
            message=message
        )
        
        db.session.add(notification)
        db.session.commit()
        
        success, error = cls._send_sms_real(phone, message)
        
        if success:
            notification.is_sent = True
            notification.sent_at = datetime.utcnow()
        else:
            notification.error_message = error
        
        db.session.commit()
        
        if success:
            return notification, None
        else:
            return notification, error
    
    @classmethod
    def send_appointment_confirmation(cls, appointment: Appointment) -> Tuple[Optional[Notification], Optional[str]]:
        """发送预约确认通知"""
        user = User.query.get(appointment.user_id)
        if not user:
            return None, "用户不存在"
        
        message = cls._generate_confirmation_message(appointment)
        
        return cls.send_sms(
            phone=user.phone,
            message=message,
            user_id=user.id,
            appointment_id=appointment.id,
            notification_type='confirmation'
        )
    
    @classmethod
    def send_appointment_reminder(cls, appointment: Appointment, hours_before: int = 24) -> Tuple[Optional[Notification], Optional[str]]:
        """发送预约提醒通知"""
        user = User.query.get(appointment.user_id)
        if not user:
            return None, "用户不存在"
        
        existing = Notification.query.filter_by(
            appointment_id=appointment.id,
            notification_type='reminder'
        ).first()
        
        if existing:
            return None, "提醒已发送过"
        
        message = cls._generate_appointment_reminder(appointment)
        
        return cls.send_sms(
            phone=user.phone,
            message=message,
            user_id=user.id,
            appointment_id=appointment.id,
            notification_type='reminder'
        )
    
    @classmethod
    def send_cancellation_notification(cls, appointment: Appointment) -> Tuple[Optional[Notification], Optional[str]]:
        """发送取消通知"""
        user = User.query.get(appointment.user_id)
        if not user:
            return None, "用户不存在"
        
        message = cls._generate_cancellation_message(
            appointment, appointment.is_free_cancellation
        )
        
        return cls.send_sms(
            phone=user.phone,
            message=message,
            user_id=user.id,
            appointment_id=appointment.id,
            notification_type='cancellation'
        )
    
    @classmethod
    def send_feedback_invitation(cls, appointment: Appointment) -> Tuple[Optional[Notification], Optional[str]]:
        """发送反馈邀请"""
        user = User.query.get(appointment.user_id)
        if not user:
            return None, "用户不存在"
        
        existing = Notification.query.filter_by(
            appointment_id=appointment.id,
            notification_type='feedback_invitation'
        ).first()
        
        if existing:
            return None, "邀请已发送过"
        
        message = cls._generate_feedback_invitation(appointment)
        
        return cls.send_sms(
            phone=user.phone,
            message=message,
            user_id=user.id,
            appointment_id=appointment.id,
            notification_type='feedback_invitation'
        )
    
    @classmethod
    def check_and_send_reminders(cls) -> int:
        """检查并发送即将到来的预约提醒"""
        from datetime import date, time
        
        now = datetime.utcnow()
        reminder_window_start = now + timedelta(hours=23)
        reminder_window_end = now + timedelta(hours=25)
        
        upcoming_appointments = db.session.query(Appointment).join(TimeSlot).filter(
            Appointment.status == AppointmentStatus.CONFIRMED,
            TimeSlot.date >= date.today()
        ).all()
        
        sent_count = 0
        
        for appointment in upcoming_appointments:
            if not appointment.time_slot:
                continue
            
            appointment_dt = datetime.combine(
                appointment.time_slot.date,
                appointment.time_slot.start_time
            )
            
            if reminder_window_start <= appointment_dt <= reminder_window_end:
                existing = Notification.query.filter_by(
                    appointment_id=appointment.id,
                    notification_type='reminder'
                ).first()
                
                if not existing:
                    notification, error = cls.send_appointment_reminder(appointment)
                    if notification and notification.is_sent:
                        sent_count += 1
        
        return sent_count
    
    @classmethod
    def get_pending_notifications(cls) -> List[Notification]:
        """获取待发送的通知"""
        return Notification.query.filter_by(is_sent=False).all()
    
    @classmethod
    def retry_failed_notifications(cls) -> int:
        """重试发送失败的通知"""
        pending = cls.get_pending_notifications()
        retry_count = 0
        
        for notification in pending:
            success, error = cls._send_sms_real(notification.phone, notification.message)
            if success:
                notification.is_sent = True
                notification.sent_at = datetime.utcnow()
                retry_count += 1
        
        if retry_count > 0:
            db.session.commit()
        
        return retry_count
