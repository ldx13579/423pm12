"""
心理健康预约程序配置文件
"""
import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'mental-health-app-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///mental_health.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    LOCK_DURATION_MINUTES = 30
    FREE_CANCEL_HOURS_BEFORE = 2
    
    SMS_API_KEY = os.environ.get('SMS_API_KEY') or 'demo-sms-key'
    SMS_API_SECRET = os.environ.get('SMS_API_SECRET') or 'demo-sms-secret'
    
    SCORE_THRESHOLD_FOR_REVIEW = 3
    
    COUNSELOR_SPECIALTIES = [
        '焦虑抑郁',
        '情感关系',
        '职业压力',
        '青少年心理',
        '家庭咨询',
        '创伤修复',
        '成瘾问题',
        '睡眠障碍',
        '自我成长',
        'LGBTQ+支持'
    ]
    
    CONSULTATION_TYPES = [
        '线下面谈',
        '视频咨询',
        '语音咨询',
        '文字咨询'
    ]
    
    CRISIS_HOTLINE = {
        'phone': '400-161-9995',
        'backup_phone': '010-82951332',
        'name': '全国心理援助热线',
        'description': '24小时心理援助热线，如有紧急情况请立即拨打',
        'working_hours': '24小时全天候服务'
    }
    
    SESSION_NOTE_ENCRYPTION_KEY = os.environ.get('NOTE_KEY') or 'session-note-encryption-key-2024'
    
    TAG_CLOUD_MONTHS = 3
    MIN_TAG_FREQUENCY = 2
    
    POSITIVE_KEYWORDS = {
        '耐心': ['耐心', '有耐心', '很耐心', '耐心倾听'],
        '专业': ['专业', '很专业', '专业水平高', '专业能力强'],
        '温暖': ['温暖', '很温暖', '温暖的', '温暖人心'],
        '理解': ['理解', '很理解', '善解人意', '同理心强'],
        '帮助大': ['帮助大', '很有帮助', '帮助很大', '收获很大'],
        '负责任': ['负责任', '认真负责', '很负责', '责任心强'],
        '亲切': ['亲切', '很亲切', '亲和力强', '和蔼可亲'],
        '倾听': ['倾听', '认真倾听', '善于倾听', '耐心倾听']
    }
    
    NEGATIVE_KEYWORDS = {
        '不耐烦': ['不耐烦', '没耐心', '敷衍', '敷衍了事'],
        '不专业': ['不专业', '水平差', '能力差', '不够专业'],
        '冷漠': ['冷漠', '冷淡', '不热情', '态度差'],
        '没帮助': ['没帮助', '帮助不大', '没什么用', '没用'],
        '不负责': ['不负责', '不负责任', '敷衍', '随便'],
        '迟到': ['迟到', '不准时', '晚到', '不守时'],
        '打断': ['打断', '经常打断', '不让说话', '抢话']
    }
    
    QUESTIONNAIRE_QUESTIONS = [
        {
            'id': 1,
            'question': '最近两周，您是否感到情绪低落、沮丧或绝望？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 2,
            'question': '最近两周，您是否对平时喜欢的事情失去了兴趣或乐趣？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 3,
            'question': '您是否有入睡困难、易醒或睡眠过多的问题？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 4,
            'question': '您是否感到疲劳或没有精力？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 5,
            'question': '您是否有食欲不振或进食过多的情况？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 6,
            'question': '您是否对自己有负面评价，或觉得自己很失败？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 7,
            'question': '您是否难以集中注意力，例如看报纸或看电视？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 8,
            'question': '您是否有紧张、焦虑或总是担心的感觉？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 9,
            'question': '您是否感到烦躁不安，难以安静下来？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        },
        {
            'id': 10,
            'question': '您是否觉得生活没有意义或有不如死掉的想法？',
            'options': ['完全不会', '几天', '一半以上的天数', '几乎每天']
        }
    ]

config = Config()
