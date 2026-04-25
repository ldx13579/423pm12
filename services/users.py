"""
用户服务
"""
from datetime import datetime
from typing import Optional
from models import db, User
from config import config


class UsersService:
    """用户服务类"""
    
    @classmethod
    def get_or_create_user(cls, phone: str, name: str = None, email: str = None) -> tuple:
        """获取或创建用户"""
        if not phone:
            return None, "手机号不能为空"
        
        user = User.query.filter_by(phone=phone).first()
        
        if user:
            updated = False
            if name and not user.name:
                user.name = name
                updated = True
            if email and not user.email:
                user.email = email
                updated = True
            if updated:
                db.session.commit()
            return user, None
        
        user = User(
            phone=phone,
            name=name,
            email=email
        )
        
        db.session.add(user)
        db.session.commit()
        
        return user, None
    
    @classmethod
    def get_user(cls, user_id: int) -> Optional[User]:
        """获取用户详情"""
        return User.query.get(user_id)
    
    @classmethod
    def get_user_by_phone(cls, phone: str) -> Optional[User]:
        """通过手机号获取用户"""
        return User.query.filter_by(phone=phone).first()
    
    @classmethod
    def update_user(cls, user_id: int, **kwargs) -> tuple:
        """更新用户信息"""
        user = User.query.get(user_id)
        if not user:
            return None, "用户不存在"
        
        allowed_fields = ['name', 'email']
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(user, key, value)
        
        db.session.commit()
        
        return user, None
    
    @classmethod
    def check_questionnaire_required(cls, user_id: int) -> bool:
        """检查用户是否需要完成问卷"""
        user = User.query.get(user_id)
        if not user:
            return True
        return not user.has_completed_questionnaire
    
    @classmethod
    def mark_questionnaire_completed(cls, user_id: int) -> tuple:
        """标记用户已完成问卷"""
        user = User.query.get(user_id)
        if not user:
            return None, "用户不存在"
        
        user.has_completed_questionnaire = True
        user.last_questionnaire_completed = datetime.utcnow()
        
        db.session.commit()
        
        return user, None
    
    @classmethod
    def add_appointment_quota(cls, user_id: int, amount: int) -> tuple:
        """增加预约额度"""
        if amount <= 0:
            return None, "额度必须为正数"
        
        user = User.query.get(user_id)
        if not user:
            return None, "用户不存在"
        
        user.appointment_quota += amount
        db.session.commit()
        
        return user, None
    
    @classmethod
    def get_appointment_quota(cls, user_id: int) -> Optional[int]:
        """获取用户预约额度"""
        user = User.query.get(user_id)
        if not user:
            return None
        return user.appointment_quota
