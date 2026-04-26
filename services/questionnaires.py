"""
心理自评问卷服务
"""
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from models import db, QuestionnaireResponse, User, Counselor
from config import config
from services.users import UsersService


class QuestionnairesService:
    """心理自评问卷服务类"""
    
    @staticmethod
    def get_questions() -> List[Dict[str, Any]]:
        """获取问卷问题"""
        return config.QUESTIONNAIRE_QUESTIONS
    
    @staticmethod
    def _calculate_score(answers: Dict[int, int]) -> int:
        """计算总分"""
        return sum(answers.values())
    
    @staticmethod
    def _determine_severity(score: int) -> str:
        """确定严重程度"""
        if score <= 10:
            return '轻度'
        elif score <= 20:
            return '中度'
        else:
            return '重度'
    
    @staticmethod
    def _recommend_specialties(answers: Dict[int, int], score: int) -> List[str]:
        """根据回答推荐咨询师专长"""
        recommended = []
        
        depression_questions = [1, 2, 5, 6, 10]
        depression_score = sum(answers.get(q, 0) for q in depression_questions)
        if depression_score >= 6:
            recommended.append('焦虑抑郁')
        
        anxiety_questions = [3, 4, 7, 8, 9]
        anxiety_score = sum(answers.get(q, 0) for q in anxiety_questions)
        if anxiety_score >= 6:
            recommended.append('焦虑抑郁')
        
        sleep_questions = [3, 4]
        sleep_score = sum(answers.get(q, 0) for q in sleep_questions)
        if sleep_score >= 4:
            recommended.append('睡眠障碍')
        
        if score >= 15:
            recommended.append('自我成长')
        
        if not recommended:
            recommended.append('自我成长')
        
        return list(set(recommended))
    
    @classmethod
    def submit_response(cls, user_id: int, answers: Dict[int, int]) -> Tuple[Optional[QuestionnaireResponse], Optional[str]]:
        """提交问卷回答"""
        questions = cls.get_questions()
        question_ids = [q['id'] for q in questions]
        
        for qid in question_ids:
            if qid not in answers:
                return None, f"缺少问题 {qid} 的回答"
            
            answer_value = answers[qid]
            if answer_value < 0 or answer_value >= 4:
                return None, f"问题 {qid} 的回答值无效，应为 0-3"
        
        total_score = cls._calculate_score(answers)
        severity = cls._determine_severity(total_score)
        recommended_specialties = cls._recommend_specialties(answers, total_score)
        
        response = QuestionnaireResponse(
            user_id=user_id,
            answers=json.dumps(answers),
            total_score=total_score,
            severity_level=severity,
            recommended_specialties=','.join(recommended_specialties)
        )
        
        db.session.add(response)
        
        user = User.query.get(user_id)
        if user:
            user.has_completed_questionnaire = True
            user.last_questionnaire_completed = datetime.utcnow()
        
        db.session.commit()
        
        return response, None
    
    @classmethod
    def get_user_responses(cls, user_id: int) -> List[QuestionnaireResponse]:
        """获取用户的问卷记录"""
        return QuestionnaireResponse.query.filter_by(
            user_id=user_id
        ).order_by(QuestionnaireResponse.created_at.desc()).all()
    
    @classmethod
    def get_latest_response(cls, user_id: int) -> Optional[QuestionnaireResponse]:
        """获取用户最新的问卷回答"""
        return QuestionnaireResponse.query.filter_by(
            user_id=user_id
        ).order_by(QuestionnaireResponse.created_at.desc()).first()
    
    @classmethod
    def get_recommended_counselors(cls, user_id: int, limit: int = 10) -> List[Counselor]:
        """根据问卷结果推荐咨询师"""
        latest_response = cls.get_latest_response(user_id)
        
        if not latest_response:
            return Counselor.query.filter_by(
                is_active=True
            ).order_by(Counselor.rating.desc()).limit(limit).all()
        
        recommended_specialties = latest_response.get_recommended_specialties_list()
        
        if not recommended_specialties:
            return Counselor.query.filter_by(
                is_active=True
            ).order_by(Counselor.rating.desc()).limit(limit).all()
        
        from sqlalchemy import or_
        
        conditions = []
        for specialty in recommended_specialties:
            conditions.append(Counselor.specialties.like(f'%{specialty}%'))
        
        counselors = Counselor.query.filter(
            Counselor.is_active == True,
            or_(*conditions)
        ).order_by(Counselor.rating.desc()).limit(limit).all()
        
        return counselors
    
    @classmethod
    def get_response(cls, response_id: int) -> Optional[QuestionnaireResponse]:
        """获取问卷回答详情"""
        return QuestionnaireResponse.query.get(response_id)
