"""
心理健康预约程序 - 主应用入口
"""
from flask import Flask, request, jsonify, g
from datetime import datetime, date, time, timedelta
from functools import wraps
import os

from config import config
from models import db, AppointmentStatus
from services.counselors import CounselorsService
from services.users import UsersService
from services.questionnaires import QuestionnairesService
from services.appointments import AppointmentsService
from services.feedbacks import FeedbacksService
from services.notifications import NotificationService
from services.calendars import CalendarService
from services.crisis import CrisisService
from services.session_notes import SessionNoteService
from services.tags import TagService


def create_app():
    """创建Flask应用"""
    app = Flask(__name__)
    app.config.from_object(config)
    
    db.init_app(app)
    
    with app.app_context():
        db.create_all()
        _init_sample_data()
    
    return app


def _init_sample_data():
    """初始化示例数据"""
    from models import Counselor
    
    existing = Counselor.query.first()
    if existing:
        return
    
    print("初始化示例数据...")
    
    counselors_data = [
        {
            'name': '张医生',
            'phone': '13800138001',
            'license_number': 'LIC-2020-001',
            'specialties': ['焦虑抑郁', '情感关系'],
            'consultation_types': ['线下面谈', '视频咨询'],
            'bio': '国家二级心理咨询师，从业8年，擅长情绪管理和关系咨询',
            'experience_years': 8
        },
        {
            'name': '李医生',
            'phone': '13800138002',
            'license_number': 'LIC-2020-002',
            'specialties': ['职业压力', '青少年心理'],
            'consultation_types': ['视频咨询', '语音咨询'],
            'bio': '心理学博士，擅长职场压力管理和青少年成长辅导',
            'experience_years': 12
        },
        {
            'name': '王医生',
            'phone': '13800138003',
            'license_number': 'LIC-2020-003',
            'specialties': ['家庭咨询', '创伤修复', '自我成长'],
            'consultation_types': ['线下面谈', '视频咨询', '文字咨询'],
            'bio': '婚姻家庭咨询师，专注于家庭关系和创伤疗愈',
            'experience_years': 15
        }
    ]
    
    for data in counselors_data:
        counselor, error = CounselorsService.create_counselor(**data)
        if counselor:
            print(f"创建咨询师: {counselor.name}")
            
            tomorrow = date.today() + timedelta(days=1)
            day_after = date.today() + timedelta(days=2)
            
            time_slots = [
                (tomorrow, time(9, 0), time(10, 0)),
                (tomorrow, time(10, 30), time(11, 30)),
                (tomorrow, time(14, 0), time(15, 0)),
                (day_after, time(9, 0), time(10, 0)),
                (day_after, time(15, 30), time(16, 30)),
            ]
            
            for slot_date, start, end in time_slots:
                CounselorsService.add_time_slot(counselor.id, slot_date, start, end)
            
            print(f"  添加了预约时段")
    
    print("示例数据初始化完成\n")


app = create_app()


def require_user(f):
    """用户身份验证装饰器"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user_phone = request.headers.get('X-User-Phone')
        if not user_phone:
            return jsonify({
                'success': False,
                'error': '请提供用户手机号'
            }), 401
        
        user, error = UsersService.get_or_create_user(user_phone)
        if error:
            return jsonify({
                'success': False,
                'error': error
            }), 400
        
        g.user = user
        return f(*args, **kwargs)
    return decorated


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        'success': True,
        'message': '心理健康预约系统运行正常',
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/api/me', methods=['GET'])
@require_user
def get_current_user():
    """获取当前用户信息"""
    return jsonify({
        'success': True,
        'data': g.user.to_dict()
    })


@app.route('/api/counselors', methods=['GET'])
def get_counselors():
    """获取咨询师列表（支持筛选）"""
    specialty = request.args.get('specialty')
    consultation_type = request.args.get('consultation_type')
    available_date_str = request.args.get('available_date')
    min_rating = request.args.get('min_rating', type=float)
    
    available_date = None
    if available_date_str:
        try:
            available_date = date.fromisoformat(available_date_str)
        except ValueError:
            return jsonify({
                'success': False,
                'error': '日期格式错误，请使用 YYYY-MM-DD'
            }), 400
    
    counselors = CounselorsService.search_counselors(
        specialty=specialty,
        consultation_type=consultation_type,
        available_date=available_date,
        min_rating=min_rating
    )
    
    return jsonify({
        'success': True,
        'data': [c.to_dict() for c in counselors]
    })


@app.route('/api/counselors/<int:counselor_id>', methods=['GET'])
def get_counselor_detail(counselor_id):
    """获取咨询师详情"""
    counselor = CounselorsService.get_counselor(counselor_id)
    if not counselor:
        return jsonify({
            'success': False,
            'error': '咨询师不存在'
        }), 404
    
    return jsonify({
        'success': True,
        'data': counselor.to_dict()
    })


@app.route('/api/counselors/<int:counselor_id>/slots', methods=['GET'])
def get_counselor_slots(counselor_id):
    """获取咨询师可约时段"""
    date_str = request.args.get('date')
    
    target_date = None
    if date_str:
        try:
            target_date = date.fromisoformat(date_str)
        except ValueError:
            return jsonify({
                'success': False,
                'error': '日期格式错误，请使用 YYYY-MM-DD'
            }), 400
    
    slots = CounselorsService.get_available_slots(counselor_id, target_date)
    
    return jsonify({
        'success': True,
        'data': [s.to_dict() for s in slots]
    })


@app.route('/api/questionnaire', methods=['GET'])
def get_questionnaire():
    """获取心理自评问卷"""
    questions = QuestionnairesService.get_questions()
    return jsonify({
        'success': True,
        'data': {
            'questions': questions,
            'instructions': '请根据最近两周的真实感受回答以下问题，0=完全不会，1=几天，2=一半以上的天数，3=几乎每天'
        }
    })


@app.route('/api/questionnaire', methods=['POST'])
@require_user
def submit_questionnaire():
    """提交心理自评问卷"""
    data = request.get_json()
    if not data or 'answers' not in data:
        return jsonify({
            'success': False,
            'error': '请提供问卷答案'
        }), 400
    
    try:
        answers = {int(k): int(v) for k, v in data['answers'].items()}
    except (ValueError, TypeError):
        return jsonify({
            'success': False,
            'error': '答案格式错误'
        }), 400
    
    response, error = QuestionnairesService.submit_response(g.user.id, answers)
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    recommended = QuestionnairesService.get_recommended_counselors(g.user.id)
    
    return jsonify({
        'success': True,
        'data': {
            'response': response.to_dict(),
            'recommended_counselors': [c.to_dict() for c in recommended]
        },
        'message': '问卷提交成功，已为您推荐适合的咨询师'
    })


@app.route('/api/recommended', methods=['GET'])
@require_user
def get_recommended_counselors():
    """获取推荐咨询师"""
    counselors = QuestionnairesService.get_recommended_counselors(g.user.id)
    
    has_completed = UsersService.check_questionnaire_required(g.user.id)
    
    return jsonify({
        'success': True,
        'data': {
            'has_completed_questionnaire': not has_completed,
            'counselors': [c.to_dict() for c in counselors]
        }
    })


@app.route('/api/appointments/lock', methods=['POST'])
@require_user
def lock_appointment():
    """锁定预约时段"""
    if UsersService.check_questionnaire_required(g.user.id):
        return jsonify({
            'success': False,
            'error': '首次预约前请先完成心理自评问卷',
            'action_required': 'complete_questionnaire'
        }), 400
    
    data = request.get_json()
    if not data or 'slot_id' not in data:
        return jsonify({
            'success': False,
            'error': '请提供时段ID'
        }), 400
    
    slot_id = data['slot_id']
    
    appointment, error = AppointmentsService.lock_slot(g.user.id, slot_id)
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'data': appointment.to_dict(),
        'message': f'时段已锁定，请在 {config.LOCK_DURATION_MINUTES} 分钟内完成预约确认'
    })


@app.route('/api/appointments/<int:appointment_id>/confirm', methods=['POST'])
@require_user
def confirm_appointment(appointment_id):
    """确认预约"""
    appointment = AppointmentsService.get_appointment(appointment_id)
    if not appointment:
        return jsonify({
            'success': False,
            'error': '预约不存在'
        }), 404
    
    if appointment.user_id != g.user.id:
        return jsonify({
            'success': False,
            'error': '无权操作此预约'
        }), 403
    
    data = request.get_json()
    if not data or 'consultation_type' not in data:
        return jsonify({
            'success': False,
            'error': '请提供咨询方式'
        }), 400
    
    consultation_type = data['consultation_type']
    problem_description = data.get('problem_description', '')
    
    appointment, error = AppointmentsService.confirm_appointment(
        appointment_id, consultation_type, problem_description
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    NotificationService.send_appointment_confirmation(appointment)
    
    return jsonify({
        'success': True,
        'data': appointment.to_dict(),
        'message': '预约确认成功，确认短信已发送到您的手机'
    })


@app.route('/api/appointments/<int:appointment_id>/cancel', methods=['POST'])
@require_user
def cancel_appointment(appointment_id):
    """取消预约"""
    appointment = AppointmentsService.get_appointment(appointment_id)
    if not appointment:
        return jsonify({
            'success': False,
            'error': '预约不存在'
        }), 404
    
    if appointment.user_id != g.user.id:
        return jsonify({
            'success': False,
            'error': '无权操作此预约'
        }), 403
    
    data = request.get_json() or {}
    cancel_reason = data.get('cancel_reason', '')
    
    can_free = appointment.can_cancel_free()
    if not can_free and g.user.appointment_quota <= 0:
        return jsonify({
            'success': False,
            'error': '预约额度不足，无法取消。请联系客服处理。'
        }), 400
    
    appointment, error = AppointmentsService.cancel_appointment(
        appointment_id, cancel_reason
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    NotificationService.send_cancellation_notification(appointment)
    
    return jsonify({
        'success': True,
        'data': appointment.to_dict(),
        'message': '预约已取消，取消通知已发送'
    })


@app.route('/api/appointments', methods=['GET'])
@require_user
def get_user_appointments():
    """获取用户预约列表"""
    status = request.args.get('status')
    
    appointments = AppointmentsService.get_user_appointments(g.user.id, status)
    
    return jsonify({
        'success': True,
        'data': [a.to_dict() for a in appointments]
    })


@app.route('/api/appointments/<int:appointment_id>', methods=['GET'])
@require_user
def get_appointment_detail(appointment_id):
    """获取预约详情"""
    appointment = AppointmentsService.get_appointment(appointment_id)
    if not appointment:
        return jsonify({
            'success': False,
            'error': '预约不存在'
        }), 404
    
    if appointment.user_id != g.user.id:
        return jsonify({
            'success': False,
            'error': '无权查看此预约'
        }), 403
    
    return jsonify({
        'success': True,
        'data': appointment.to_dict()
    })


@app.route('/api/appointments/<int:appointment_id>/feedback', methods=['POST'])
@require_user
def submit_feedback(appointment_id):
    """提交反馈"""
    appointment = AppointmentsService.get_appointment(appointment_id)
    if not appointment:
        return jsonify({
            'success': False,
            'error': '预约不存在'
        }), 404
    
    if appointment.user_id != g.user.id:
        return jsonify({
            'success': False,
            'error': '无权操作此预约'
        }), 403
    
    data = request.get_json()
    if not data or 'rating' not in data:
        return jsonify({
            'success': False,
            'error': '请提供评分'
        }), 400
    
    rating = data['rating']
    comment = data.get('comment')
    is_anonymous = data.get('is_anonymous', True)
    
    feedback, error = FeedbacksService.submit_feedback(
        appointment_id, rating, comment, is_anonymous
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'data': feedback.to_dict(),
        'message': '反馈提交成功，感谢您的评价'
    })


@app.route('/api/feedbacks', methods=['GET'])
@require_user
def get_user_feedbacks():
    """获取用户的反馈列表"""
    feedbacks = FeedbacksService.get_user_feedbacks(g.user.id)
    
    return jsonify({
        'success': True,
        'data': [f.to_dict() for f in feedbacks]
    })


@app.route('/api/config/specialties', methods=['GET'])
def get_specialties():
    """获取所有专长列表"""
    return jsonify({
        'success': True,
        'data': config.COUNSELOR_SPECIALTIES
    })


@app.route('/api/config/consultation-types', methods=['GET'])
def get_consultation_types():
    """获取所有咨询方式"""
    return jsonify({
        'success': True,
        'data': config.CONSULTATION_TYPES
    })


@app.route('/api/crisis/hotline', methods=['GET'])
def get_crisis_hotline():
    """获取心理援助热线信息"""
    hotline_info = CrisisService.get_hotline_info()
    emergency_resources = CrisisService.get_emergency_resources()
    
    return jsonify({
        'success': True,
        'data': {
            'hotline': hotline_info,
            'emergency_resources': emergency_resources
        }
    })


@app.route('/api/crisis/trigger', methods=['POST'])
@require_user
def trigger_crisis_help():
    """触发紧急求助（一键联系）"""
    data = request.get_json() or {}
    user_remark = data.get('remark')
    
    result, error = CrisisService.trigger_emergency_help(
        user_id=g.user.id,
        phone=g.user.phone,
        user_remark=user_remark
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'data': result,
        'message': '紧急求助已触发，请立即拨打援助热线'
    })


@app.route('/api/crisis/history', methods=['GET'])
@require_user
def get_crisis_history():
    """获取用户的求助记录"""
    history = CrisisService.get_user_call_history(g.user.id)
    
    return jsonify({
        'success': True,
        'data': history
    })


@app.route('/api/session-notes', methods=['POST'])
@require_user
def create_session_note():
    """创建会话笔记"""
    data = request.get_json()
    if not data:
        return jsonify({
            'success': False,
            'error': '请提供笔记内容'
        }), 400
    
    appointment_id = data.get('appointment_id')
    key_insights = data.get('key_insights')
    action_items = data.get('action_items')
    next_session_goals = data.get('next_session_goals')
    personal_reflections = data.get('personal_reflections')
    mood_before = data.get('mood_before')
    mood_after = data.get('mood_after')
    is_private = data.get('is_private', True)
    
    note, error = SessionNoteService.create_note(
        user_id=g.user.id,
        appointment_id=appointment_id,
        key_insights=key_insights,
        action_items=action_items,
        next_session_goals=next_session_goals,
        personal_reflections=personal_reflections,
        mood_before=mood_before,
        mood_after=mood_after,
        is_private=is_private
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'data': note.to_dict(),
        'message': '笔记创建成功'
    })


@app.route('/api/session-notes', methods=['GET'])
@require_user
def get_user_notes():
    """获取用户的笔记列表"""
    counselor_id = request.args.get('counselor_id', type=int)
    
    notes = SessionNoteService.get_user_notes(
        user_id=g.user.id,
        counselor_id=counselor_id
    )
    
    return jsonify({
        'success': True,
        'data': [n.to_dict() for n in notes]
    })


@app.route('/api/session-notes/<int:note_id>', methods=['GET'])
@require_user
def get_note_detail(note_id):
    """获取笔记详情"""
    note, error = SessionNoteService.get_note(note_id, g.user.id)
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 404
    
    return jsonify({
        'success': True,
        'data': note.to_dict()
    })


@app.route('/api/session-notes/<int:note_id>', methods=['PUT'])
@require_user
def update_session_note(note_id):
    """更新会话笔记"""
    data = request.get_json()
    if not data:
        return jsonify({
            'success': False,
            'error': '请提供更新内容'
        }), 400
    
    note, error = SessionNoteService.update_note(
        note_id=note_id,
        user_id=g.user.id,
        **data
    )
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'data': note.to_dict(),
        'message': '笔记更新成功'
    })


@app.route('/api/session-notes/<int:note_id>', methods=['DELETE'])
@require_user
def delete_session_note(note_id):
    """删除笔记"""
    success, error = SessionNoteService.delete_note(note_id, g.user.id)
    
    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 400
    
    return jsonify({
        'success': True,
        'message': '笔记已删除'
    })


@app.route('/api/session-notes/summary', methods=['GET'])
@require_user
def get_notes_summary():
    """获取笔记统计摘要"""
    days = request.args.get('days', 90, type=int)
    
    summary = SessionNoteService.get_notes_summary(g.user.id, days)
    
    return jsonify({
        'success': True,
        'data': summary
    })


@app.route('/api/session-notes/action-items', methods=['GET'])
@require_user
def get_action_items():
    """获取待完成的行动项"""
    todos = SessionNoteService.get_action_items_todo(g.user.id)
    
    return jsonify({
        'success': True,
        'data': todos
    })


@app.route('/api/counselors/<int:counselor_id>/calendar', methods=['GET'])
def get_counselor_calendar(counselor_id):
    """获取咨询师的日历事件"""
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = date.fromisoformat(start_date_str)
        except ValueError:
            return jsonify({
                'success': False,
                'error': '开始日期格式错误'
            }), 400
    
    if end_date_str:
        try:
            end_date = date.fromisoformat(end_date_str)
        except ValueError:
            return jsonify({
                'success': False,
                'error': '结束日期格式错误'
            }), 400
    
    events = CalendarService.get_counselor_events(
        counselor_id, start_date, end_date
    )
    
    return jsonify({
        'success': True,
        'data': [e.to_dict() for e in events]
    })


@app.route('/api/counselors/<int:counselor_id>/slots/with-calendar', methods=['GET'])
def get_slots_with_calendar_check(counselor_id):
    """获取可用时段（同时检查日历事件）"""
    date_str = request.args.get('date')
    
    target_date = None
    if date_str:
        try:
            target_date = date.fromisoformat(date_str)
        except ValueError:
            return jsonify({
                'success': False,
                'error': '日期格式错误'
            }), 400
    
    slots = CalendarService.get_available_slots_with_calendar_check(
        counselor_id, target_date
    )
    
    return jsonify({
        'success': True,
        'data': slots
    })


@app.route('/api/counselors/<int:counselor_id>/tag-cloud', methods=['GET'])
def get_counselor_tag_cloud(counselor_id):
    """获取咨询师的标签云"""
    months = request.args.get('months', config.TAG_CLOUD_MONTHS, type=int)
    
    tag_cloud = TagService.get_counselor_tag_cloud(counselor_id, months)
    
    return jsonify({
        'success': True,
        'data': tag_cloud
    })


@app.route('/api/counselors/tags-summary', methods=['GET'])
def get_all_counselors_tags():
    """获取所有咨询师的标签摘要"""
    summary = TagService.get_all_counselors_tag_summary()
    
    return jsonify({
        'success': True,
        'data': summary
    })


@app.route('/api/counselors/<int:counselor_id>/tag-trend', methods=['GET'])
def get_counselor_tag_trend(counselor_id):
    """获取咨询师标签趋势"""
    months = request.args.get('months', 6, type=int)
    
    trend = TagService.get_tag_trend(counselor_id, months)
    
    return jsonify({
        'success': True,
        'data': trend
    })


@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'success': False,
        'error': '接口不存在'
    }), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({
        'success': False,
        'error': '服务器内部错误'
    }), 500


if __name__ == '__main__':
    print("\n" + "="*60)
    print("       心理健康预约系统")
    print("="*60)
    print("\n系统功能:")
    print("  - 按专长、时段、咨询方式筛选咨询师")
    print("  - 首次预约强制完成匿名心理自评问卷")
    print("  - 预约时段锁定30分钟")
    print("  - 2小时外免费取消，2小时内扣除额度")
    print("  - 咨询后匿名反馈与满意度评分")
    print("  - 自动发送预约提醒和通知")
    print("\n启动服务器...")
    app.run(debug=True, host='0.0.0.0', port=5000)
