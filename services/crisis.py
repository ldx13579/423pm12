"""
紧急求助服务
提供一键联系心理援助热线的功能
"""
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from models import db, CrisisCallLog, User
from config import config


class CrisisService:
    """紧急求助服务类"""
    
    @staticmethod
    def get_hotline_info() -> Dict[str, Any]:
        """获取心理援助热线信息"""
        return {
            'name': config.CRISIS_HOTLINE['name'],
            'phone': config.CRISIS_HOTLINE['phone'],
            'backup_phone': config.CRISIS_HOTLINE['backup_phone'],
            'description': config.CRISIS_HOTLINE['description'],
            'working_hours': config.CRISIS_HOTLINE['working_hours'],
            'emergency_tips': [
                '如果您正处于紧急危险中，请立即拨打110或120',
                '心理援助热线提供24小时免费心理咨询服务',
                '请尽量在安静、私密的环境中拨打电话',
                '热线咨询人员会严格保护您的隐私'
            ]
        }
    
    @classmethod
    def log_crisis_call(cls, user_id: int = None, phone: str = None,
                        user_remark: str = None) -> Tuple[Optional[CrisisCallLog], Optional[str]]:
        """记录紧急求助调用"""
        if not phone and user_id:
            user = User.query.get(user_id)
            if user:
                phone = user.phone
        
        if not phone:
            return None, "无法获取联系电话"
        
        hotline_info = cls.get_hotline_info()
        
        log = CrisisCallLog(
            user_id=user_id,
            phone=phone,
            hotline_name=hotline_info['name'],
            hotline_phone=hotline_info['phone'],
            call_time=datetime.utcnow(),
            user_remark=user_remark
        )
        
        db.session.add(log)
        db.session.commit()
        
        return log, None
    
    @staticmethod
    def get_emergency_resources() -> Dict[str, Any]:
        """获取紧急资源信息"""
        return {
            'hotlines': [
                {
                    'name': '全国心理援助热线',
                    'phone': '400-161-9995',
                    'type': 'national',
                    'hours': '24小时'
                },
                {
                    'name': '北京心理危机研究与干预中心',
                    'phone': '010-82951332',
                    'type': 'professional',
                    'hours': '24小时'
                },
                {
                    'name': '生命热线',
                    'phone': '400-821-1215',
                    'type': 'suicide_prevention',
                    'hours': '24小时'
                },
                {
                    'name': '希望24热线',
                    'phone': '400-161-9995',
                    'type': 'general',
                    'hours': '24小时'
                }
            ],
            'self_help_tips': [
                {
                    'title': '呼吸放松法',
                    'steps': [
                        '找一个安静的地方坐下或躺下',
                        '慢慢吸气，数到4',
                        '屏住呼吸，数到4',
                        '慢慢呼气，数到6',
                        '重复以上步骤，直到感觉放松'
                    ]
                },
                {
                    'title': '5-4-3-2-1接地技术',
                    'steps': [
                        '说出5个你能看到的东西',
                        '说出4个你能摸到的东西',
                        '说出3个你能听到的声音',
                        '说出2个你能闻到的气味',
                        '说出1个你能尝到的味道'
                    ]
                },
                {
                    'title': '安全清单',
                    'steps': [
                        '列出3个让你感到安全的人',
                        '列出3个让你感到平静的地方',
                        '列出3个让你感到快乐的活动',
                        '随时可以查看这个清单'
                    ]
                }
            ],
            'warning_signs': [
                '感到极度绝望或无助',
                '有伤害自己的想法',
                '无法正常饮食或睡眠',
                '远离朋友和家人',
                '对以前喜欢的事情失去兴趣',
                '情绪波动剧烈'
            ],
            'action_steps': [
                '如果有伤害自己的想法，请立即拨打110或120',
                '拨打心理援助热线寻求专业帮助',
                '告诉信任的人你的感受',
                '避免独处，找朋友或家人陪伴',
                '预约心理咨询师进行专业辅导'
            ]
        }
    
    @classmethod
    def get_user_call_history(cls, user_id: int, limit: int = 20) -> list:
        """获取用户的求助记录"""
        logs = CrisisCallLog.query.filter_by(
            user_id=user_id
        ).order_by(
            CrisisCallLog.call_time.desc()
        ).limit(limit).all()
        
        return [log.to_dict() for log in logs]
    
    @classmethod
    def trigger_emergency_help(cls, user_id: int = None, phone: str = None,
                                user_remark: str = None) -> Tuple[Dict[str, Any], Optional[str]]:
        """触发紧急求助（一键联系）"""
        log, error = cls.log_crisis_call(user_id, phone, user_remark)
        
        if error:
            return None, error
        
        hotline_info = cls.get_hotline_info()
        emergency_resources = cls.get_emergency_resources()
        
        result = {
            'hotline': hotline_info,
            'call_log': log.to_dict() if log else None,
            'emergency_resources': emergency_resources,
            'immediate_action': '请立即拨打心理援助热线',
            'dial_instructions': [
                f'1. 拨打电话: {hotline_info["phone"]}',
                f'2. 备用电话: {hotline_info["backup_phone"]}',
                '3. 热线电话完全免费且保密',
                '4. 请准备好描述您的情况'
            ]
        }
        
        return result, None
