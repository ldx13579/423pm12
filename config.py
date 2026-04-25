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
