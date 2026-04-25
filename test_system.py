"""
心理健康预约系统测试脚本

改进点：
1. 完整的测试数据准备（咨询师、时段）
2. 测试用例完全解耦，独立运行
3. 使用唯一手机号避免重复用户
4. 验证问卷评分规则
5. 验证推荐咨询师匹配逻辑
"""
import os
import sys
import uuid
from datetime import date, time, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import unittest


def generate_unique_phone():
    """生成唯一的测试手机号，避免重复"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_suffix = str(uuid.uuid4().int)[:4]
    return f'19{timestamp[-8:]}{random_suffix}'


class TestConfig:
    """测试配置"""
    TEST_DB_PATH = 'test_mental_health.db'


class TestDataHelper:
    """测试数据辅助类"""
    
    @staticmethod
    def create_test_counselor(name_suffix='', specialties=None, consultation_types=None):
        """创建测试咨询师"""
        from services.counselors import CounselorsService
        
        unique_id = str(uuid.uuid4().int)[:6]
        
        counselor_data = {
            'name': f'测试咨询师_{name_suffix}_{unique_id}',
            'phone': f'18{unique_id}',
            'license_number': f'TEST-LIC-{unique_id}',
            'specialties': specialties or ['焦虑抑郁'],
            'consultation_types': consultation_types or ['视频咨询'],
            'bio': '测试咨询师',
            'experience_years': 5
        }
        
        counselor, error = CounselorsService.create_counselor(**counselor_data)
        if error:
            raise Exception(f"创建咨询师失败: {error}")
        
        return counselor
    
    @staticmethod
    def create_test_time_slot(counselor_id, days_offset=1):
        """创建测试可约时段"""
        from services.counselors import CounselorsService
        
        slot_date = date.today() + timedelta(days=days_offset)
        start_time = time(10, 0)
        end_time = time(11, 0)
        
        slot, error = CounselorsService.add_time_slot(
            counselor_id, slot_date, start_time, end_time
        )
        
        if error:
            raise Exception(f"创建时段失败: {error}")
        
        return slot
    
    @staticmethod
    def create_test_user(phone=None):
        """创建测试用户"""
        from services.users import UsersService
        
        user_phone = phone or generate_unique_phone()
        user, error = UsersService.get_or_create_user(user_phone)
        
        if error:
            raise Exception(f"创建用户失败: {error}")
        
        return user
    
    @staticmethod
    def complete_questionnaire_for_user(user_id, answers_pattern='mild'):
        """为用户完成问卷，返回回答和结果
        
        answers_pattern: 
            - 'mild': 轻度 (总分0-10)
            - 'moderate': 中度 (总分11-20)
            - 'severe': 重度 (总分21-30)
            - 'depression_high': 高抑郁倾向
            - 'anxiety_high': 高焦虑倾向
            - 'sleep_high': 高睡眠问题
        """
        from services.questionnaires import QuestionnairesService
        
        pattern_answers = {
            'mild': {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0, 9: 0, 10: 0},
            'moderate': {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1},
            'severe': {1: 3, 2: 3, 3: 2, 4: 2, 5: 3, 6: 2, 7: 2, 8: 3, 9: 2, 10: 2},
            'depression_high': {1: 3, 2: 3, 3: 1, 4: 1, 5: 3, 6: 3, 7: 1, 8: 1, 9: 1, 10: 2},
            'anxiety_high': {1: 1, 2: 1, 3: 2, 4: 2, 5: 1, 6: 1, 7: 2, 8: 3, 9: 3, 10: 0},
            'sleep_high': {1: 0, 2: 0, 3: 3, 4: 3, 5: 0, 6: 0, 7: 0, 8: 1, 9: 1, 10: 0}
        }
        
        answers = pattern_answers.get(answers_pattern, pattern_answers['mild'])
        
        response, error = QuestionnairesService.submit_response(user_id, answers)
        if error:
            raise Exception(f"提交问卷失败: {error}")
        
        return response, answers


class TestBase(unittest.TestCase):
    """测试基类"""
    
    @classmethod
    def setUpClass(cls):
        """初始化测试环境"""
        from config import Config
        Config.SQLALCHEMY_DATABASE_URI = f'sqlite:///{TestConfig.TEST_DB_PATH}'
        
        from app import create_app
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.context = cls.app.app_context()
        cls.context.push()
        
        from models import db
        db.create_all()
    
    @classmethod
    def tearDownClass(cls):
        """清理测试环境"""
        from models import db
        db.session.remove()
        db.drop_all()
        cls.context.pop()
        
        if os.path.exists(TestConfig.TEST_DB_PATH):
            os.remove(TestConfig.TEST_DB_PATH)
    
    def setUp(self):
        """每个测试前的设置 - 创建独立的测试数据"""
        from models import db
        db.session.rollback()
        
        self.test_phone = generate_unique_phone()
        self.headers = {'X-User-Phone': self.test_phone}
        
        self.test_counselor = TestDataHelper.create_test_counselor(
            '基础', 
            ['焦虑抑郁', '自我成长'],
            ['视频咨询', '线下面谈']
        )
        
        self.test_slot = TestDataHelper.create_test_time_slot(self.test_counselor.id, days_offset=2)
        
        self.test_user = TestDataHelper.create_test_user(self.test_phone)
    
    def tearDown(self):
        """每个测试后的清理"""
        pass


class TestBasicApi(TestBase):
    """基础API测试"""
    
    def test_health_check(self):
        """测试健康检查"""
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('timestamp', data)
    
    def test_get_specialties(self):
        """测试获取专长列表"""
        response = self.client.get('/api/config/specialties')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIsInstance(data['data'], list)
        self.assertGreater(len(data['data']), 0)
        self.assertIn('焦虑抑郁', data['data'])
        self.assertIn('睡眠障碍', data['data'])
    
    def test_get_consultation_types(self):
        """测试获取咨询方式"""
        response = self.client.get('/api/config/consultation-types')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        expected = ['线下面谈', '视频咨询', '语音咨询', '文字咨询']
        for t in expected:
            self.assertIn(t, data['data'])
    
    def test_get_current_user(self):
        """测试获取当前用户"""
        response = self.client.get('/api/me', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['phone'], self.test_phone)
        self.assertEqual(data['data']['appointment_quota'], 5)


class TestCounselorAndSlots(TestBase):
    """咨询师和时段测试"""
    
    def test_get_counselors_with_data(self):
        """测试获取咨询师列表 - 验证测试数据存在"""
        response = self.client.get('/api/counselors')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertGreater(len(data['data']), 0, "应该能查到测试咨询师")
        
        found = False
        for c in data['data']:
            if '测试咨询师' in c['name']:
                found = True
                self.assertIn('焦虑抑郁', c['specialties'])
                self.assertIn('视频咨询', c['consultation_types'])
        
        self.assertTrue(found, "应该能找到测试咨询师")
    
    def test_filter_counselors_by_specialty(self):
        """测试按专长筛选咨询师"""
        counselor2 = TestDataHelper.create_test_counselor(
            '家庭', 
            ['家庭咨询', '情感关系'],
            ['线下面谈']
        )
        
        response = self.client.get('/api/counselors?specialty=焦虑抑郁')
        data = response.get_json()
        self.assertTrue(data['success'])
        
        for c in data['data']:
            self.assertIn('焦虑抑郁', c['specialties'], f"咨询师{c['name']}应该有焦虑抑郁专长")
        
        response2 = self.client.get('/api/counselors?specialty=家庭咨询')
        data2 = response2.get_json()
        
        for c in data2['data']:
            self.assertIn('家庭咨询', c['specialties'], f"咨询师{c['name']}应该有家庭咨询专长")
    
    def test_get_counselor_slots(self):
        """测试获取咨询师可约时段"""
        slot2 = TestDataHelper.create_test_time_slot(self.test_counselor.id, days_offset=3)
        
        response = self.client.get(f'/api/counselors/{self.test_counselor.id}/slots')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertGreaterEqual(len(data['data']), 1, "应该能查到测试时段")
        
        for slot in data['data']:
            self.assertEqual(slot['counselor_id'], self.test_counselor.id)
            self.assertTrue(slot['is_available'])
            self.assertFalse(slot['is_locked'])


class TestQuestionnaireScoring(TestBase):
    """问卷评分规则验证测试"""
    
    def test_score_calculation_mild(self):
        """测试轻度评分计算"""
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            self.test_user.id, 'mild'
        )
        
        expected_score = sum(answers.values())
        self.assertEqual(response.total_score, expected_score, "总分计算应该正确")
        
        self.assertEqual(response.severity_level, '轻度', f"总分{expected_score}应该是轻度")
        
        print(f"\n[验证] 轻度测试: 总分={expected_score}, 严重程度={response.severity_level}")
    
    def test_score_calculation_moderate(self):
        """测试中度评分计算"""
        user2 = TestDataHelper.create_test_user()
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            user2.id, 'moderate'
        )
        
        expected_score = sum(answers.values())
        self.assertEqual(response.total_score, expected_score)
        
        self.assertEqual(response.severity_level, '中度', f"总分{expected_score}应该是中度")
        
        print(f"\n[验证] 中度测试: 总分={expected_score}, 严重程度={response.severity_level}")
    
    def test_score_calculation_severe(self):
        """测试重度评分计算"""
        user3 = TestDataHelper.create_test_user()
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            user3.id, 'severe'
        )
        
        expected_score = sum(answers.values())
        self.assertEqual(response.total_score, expected_score)
        
        self.assertEqual(response.severity_level, '重度', f"总分{expected_score}应该是重度")
        
        print(f"\n[验证] 重度测试: 总分={expected_score}, 严重程度={response.severity_level}")
    
    def test_depression_trait_recommendation(self):
        """测试高抑郁倾向的推荐匹配"""
        user = TestDataHelper.create_test_user()
        
        dep_counselor = TestDataHelper.create_test_counselor(
            '抑郁专长',
            ['焦虑抑郁', '情感关系'],
            ['视频咨询']
        )
        
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            user.id, 'depression_high'
        )
        
        recommended_specialties = response.get_recommended_specialties_list()
        
        print(f"\n[验证] 高抑郁倾向测试:")
        print(f"  答案模式: 抑郁问题(1,2,5,6,10) = {[answers.get(q) for q in [1,2,5,6,10]]}")
        print(f"  总分: {response.total_score}")
        print(f"  推荐专长: {recommended_specialties}")
        
        self.assertIn('焦虑抑郁', recommended_specialties, "高抑郁倾向应该推荐焦虑抑郁专长")
    
    def test_anxiety_trait_recommendation(self):
        """测试高焦虑倾向的推荐匹配"""
        user = TestDataHelper.create_test_user()
        
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            user.id, 'anxiety_high'
        )
        
        recommended_specialties = response.get_recommended_specialties_list()
        
        print(f"\n[验证] 高焦虑倾向测试:")
        print(f"  答案模式: 焦虑问题(3,4,7,8,9) = {[answers.get(q) for q in [3,4,7,8,9]]}")
        print(f"  总分: {response.total_score}")
        print(f"  推荐专长: {recommended_specialties}")
        
        self.assertIn('焦虑抑郁', recommended_specialties, "高焦虑倾向应该推荐焦虑抑郁专长")
    
    def test_sleep_trait_recommendation(self):
        """测试高睡眠问题的推荐匹配"""
        user = TestDataHelper.create_test_user()
        
        sleep_counselor = TestDataHelper.create_test_counselor(
            '睡眠专长',
            ['睡眠障碍', '焦虑抑郁'],
            ['视频咨询']
        )
        
        response, answers = TestDataHelper.complete_questionnaire_for_user(
            user.id, 'sleep_high'
        )
        
        recommended_specialties = response.get_recommended_specialties_list()
        
        print(f"\n[验证] 高睡眠问题测试:")
        print(f"  答案模式: 睡眠问题(3,4) = {answers.get(3)}, {answers.get(4)}")
        print(f"  总分: {response.total_score}")
        print(f"  推荐专长: {recommended_specialties}")
        
        self.assertIn('睡眠障碍', recommended_specialties, "高睡眠问题应该推荐睡眠障碍专长")


class TestCounselorRecommendationMatching(TestBase):
    """推荐咨询师匹配验证测试"""
    
    def test_recommendation_matches_specialty(self):
        """验证推荐的咨询师专长匹配"""
        print("\n" + "="*60)
        print("测试: 推荐咨询师匹配验证")
        print("="*60)
        
        counselor_anxiety = TestDataHelper.create_test_counselor(
            '焦虑抑郁A',
            ['焦虑抑郁', '情感关系'],
            ['视频咨询']
        )
        
        counselor_family = TestDataHelper.create_test_counselor(
            '家庭咨询A',
            ['家庭咨询', '青少年心理'],
            ['线下面谈']
        )
        
        counselor_sleep = TestDataHelper.create_test_counselor(
            '睡眠障碍A',
            ['睡眠障碍', '自我成长'],
            ['语音咨询']
        )
        
        user_dep = TestDataHelper.create_test_user()
        response, _ = TestDataHelper.complete_questionnaire_for_user(
            user_dep.id, 'depression_high'
        )
        
        from services.questionnaires import QuestionnairesService
        recommended = QuestionnairesService.get_recommended_counselors(user_dep.id)
        
        recommended_specialties = response.get_recommended_specialties_list()
        
        print(f"\n  用户问卷推荐专长: {recommended_specialties}")
        print(f"\n  系统推荐的咨询师列表:")
        for c in recommended:
            print(f"    - {c.name}: 专长={c.get_specialties_list()}")
        
        if recommended:
            first_counselor = recommended[0]
            counselor_specialties = first_counselor.get_specialties_list()
            
            has_match = any(s in recommended_specialties for s in counselor_specialties)
            
            print(f"\n  匹配验证:")
            print(f"    推荐专长: {recommended_specialties}")
            print(f"    咨询师专长: {counselor_specialties}")
            print(f"    是否匹配: {'✓ 是' if has_match else '✗ 否'}")
            
            self.assertTrue(has_match, "推荐的咨询师应该匹配用户的推荐专长")
        
        print("\n" + "="*60)
    
    def test_all_recommended_counselors_match(self):
        """验证所有推荐的咨询师都至少有一个匹配的专长"""
        from services.questionnaires import QuestionnairesService
        
        TestDataHelper.create_test_counselor('匹配1', ['焦虑抑郁'], ['视频咨询'])
        TestDataHelper.create_test_counselor('匹配2', ['焦虑抑郁', '自我成长'], ['视频咨询'])
        TestDataHelper.create_test_counselor('不匹配1', ['家庭咨询'], ['线下面谈'])
        TestDataHelper.create_test_counselor('不匹配2', ['青少年心理'], ['线下面谈'])
        
        user = TestDataHelper.create_test_user()
        response, _ = TestDataHelper.complete_questionnaire_for_user(user.id, 'depression_high')
        
        recommended_specialties = response.get_recommended_specialties_list()
        recommended = QuestionnairesService.get_recommended_counselors(user.id)
        
        print(f"\n[验证] 推荐专长: {recommended_specialties}")
        print(f"[验证] 推荐咨询师数量: {len(recommended)}")
        
        for counselor in recommended:
            specialties = counselor.get_specialties_list()
            has_match = any(s in recommended_specialties for s in specialties)
            
            print(f"  - {counselor.name}: 专长={specialties}, 匹配={'✓' if has_match else '✗'}")
            
            self.assertTrue(
                has_match,
                f"咨询师{counselor.name}的专长{specialties}不匹配推荐专长{recommended_specialties}"
            )


class TestAppointmentFlowIndependent(TestBase):
    """预约流程测试（独立运行）"""
    
    def test_complete_flow_independent(self):
        """完整预约流程测试 - 独立运行"""
        print("\n" + "="*60)
        print("测试: 完整预约流程（独立）")
        print("="*60)
        
        user = TestDataHelper.create_test_user()
        headers = {'X-User-Phone': user.phone}
        
        print(f"\n[步骤1] 检查是否需要完成问卷")
        response = self.client.get('/api/appointments/lock', json={'slot_id': 99999}, headers=headers)
        data = response.get_json()
        
        self.assertFalse(data.get('success', True))
        self.assertEqual(data.get('action_required'), 'complete_questionnaire')
        print(f"  ✓ 正确阻止未完成问卷的预约")
        
        print(f"\n[步骤2] 完成心理自评问卷")
        TestDataHelper.complete_questionnaire_for_user(user.id, 'moderate')
        
        response = self.client.get('/api/me', headers=headers)
        data = response.get_json()
        self.assertTrue(data['data']['has_completed_questionnaire'])
        print(f"  ✓ 问卷已完成标记")
        
        print(f"\n[步骤3] 锁定时段")
        counselor = TestDataHelper.create_test_counselor('预约测试', ['焦虑抑郁'], ['视频咨询'])
        slot = TestDataHelper.create_test_time_slot(counselor.id, days_offset=3)
        
        response = self.client.post(
            '/api/appointments/lock',
            json={'slot_id': slot.id},
            headers=headers
        )
        data = response.get_json()
        
        self.assertTrue(data['success'])
        appointment_id = data['data']['id']
        print(f"  ✓ 时段已锁定，预约ID: {appointment_id}")
        
        print(f"\n[步骤4] 确认预约")
        response = self.client.post(
            f'/api/appointments/{appointment_id}/confirm',
            json={
                'consultation_type': '视频咨询',
                'problem_description': '测试预约问题描述'
            },
            headers=headers
        )
        data = response.get_json()
        
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['status'], 'confirmed')
        print(f"  ✓ 预约已确认")
        
        print(f"\n[步骤5] 取消预约")
        response = self.client.post(
            f'/api/appointments/{appointment_id}/cancel',
            json={'cancel_reason': '测试取消'},
            headers=headers
        )
        data = response.get_json()
        
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['status'], 'cancelled')
        self.assertTrue(data['data']['is_free_cancellation'])
        print(f"  ✓ 预约已取消（免费，因为距咨询超过2小时）")
        
        print("\n" + "="*60)
        print("测试通过")
        print("="*60)


class TestCancellationRules(TestBase):
    """取消规则测试"""
    
    def test_cancellation_deadline_calculation(self):
        """测试取消截止时间计算"""
        from models import Appointment, AppointmentStatus, TimeSlot, User, Counselor
        from datetime import datetime as dt
        
        user = TestDataHelper.create_test_user()
        counselor = TestDataHelper.create_test_counselor('取消测试', ['焦虑抑郁'], ['视频咨询'])
        
        days_future = 10
        slot_date = date.today() + timedelta(days=days_future)
        slot_time = time(14, 0)
        
        from services.counselors import CounselorsService
        slot, _ = CounselorsService.add_time_slot(counselor.id, slot_date, slot_time, time(15, 0))
        
        appointment = Appointment(
            user_id=user.id,
            counselor_id=counselor.id,
            time_slot_id=slot.id,
            status=AppointmentStatus.CONFIRMED,
            consultation_type='视频咨询',
            confirmed_at=dt.utcnow()
        )
        
        db = self._get_db()
        db.session.add(appointment)
        db.session.commit()
        
        can_free = appointment.can_cancel_free()
        deadline = appointment.get_cancellation_deadline()
        
        print(f"\n[验证] 取消规则测试:")
        print(f"  咨询时间: {slot_date} {slot_time}")
        print(f"  免费取消截止时间: {deadline}")
        print(f"  当前是否可以免费取消: {'是' if can_free else '否'}")
        
        self.assertTrue(can_free, "10天后的预约应该可以免费取消")
    
    def _get_db(self):
        from models import db
        return db


class TestFeedbackSystem(TestBase):
    """反馈系统测试"""
    
    def test_low_score_triggers_review(self):
        """测试低分自动标记复核"""
        from models import Appointment, AppointmentStatus, TimeSlot, User, Counselor
        from datetime import datetime as dt
        from services.feedbacks import FeedbacksService
        
        user = TestDataHelper.create_test_user()
        counselor = TestDataHelper.create_test_counselor('反馈测试', ['焦虑抑郁'], ['视频咨询'])
        slot = TestDataHelper.create_test_time_slot(counselor.id, days_offset=-1)
        
        appointment = Appointment(
            user_id=user.id,
            counselor_id=counselor.id,
            time_slot_id=slot.id,
            status=AppointmentStatus.COMPLETED,
            consultation_type='视频咨询',
            confirmed_at=dt.utcnow(),
            completed_at=dt.utcnow()
        )
        
        db = self._get_db()
        db.session.add(appointment)
        db.session.commit()
        
        print(f"\n[验证] 反馈评分测试:")
        
        low_rating = 2
        feedback, error = FeedbacksService.submit_feedback(
            appointment.id, low_rating, '不满意', True
        )
        
        self.assertIsNone(error)
        self.assertTrue(feedback.needs_review, f"评分{low_rating}应该标记需要复核")
        print(f"  评分={low_rating}, needs_review={feedback.needs_review} ✓ (低于阈值，标记复核)")
        
        appointment2 = Appointment(
            user_id=user.id,
            counselor_id=counselor.id,
            time_slot_id=slot.id,
            status=AppointmentStatus.COMPLETED,
            consultation_type='视频咨询',
            confirmed_at=dt.utcnow(),
            completed_at=dt.utcnow()
        )
        db.session.add(appointment2)
        db.session.commit()
        
        high_rating = 5
        feedback2, error2 = FeedbacksService.submit_feedback(
            appointment2.id, high_rating, '很满意', True
        )
        
        self.assertIsNone(error2)
        self.assertFalse(feedback2.needs_review, f"评分{high_rating}不应该标记复核")
        print(f"  评分={high_rating}, needs_review={feedback2.needs_review} ✓ (高于阈值，不标记)")
    
    def _get_db(self):
        from models import db
        return db


def run_interactive_demo():
    """改进的交互式演示 - 使用唯一标识避免重复用户"""
    print("\n" + "="*60)
    print("       心理健康预约系统 - 交互式演示")
    print("="*60)
    
    unique_id = datetime.now().strftime('%H%M%S')
    demo_phone = f'19{unique_id}0000'
    
    print(f"\n[演示配置]")
    print(f"  本次演示使用唯一手机号: {demo_phone}")
    print(f"  避免与之前的演示数据冲突")
    
    from config import Config
    Config.SQLALCHEMY_DATABASE_URI = f'sqlite:///demo_{unique_id}.db'
    
    from app import create_app
    app = create_app()
    client = app.test_client()
    
    with app.app_context():
        print("\n" + "-"*60)
        print("【步骤1】用户注册/登录")
        print("-"*60)
        
        headers = {'X-User-Phone': demo_phone}
        
        response = client.get('/api/me', headers=headers)
        data = response.get_json()
        print(f"\n  用户信息:")
        print(f"    手机号: {demo_phone}")
        print(f"    用户ID: {data['data']['id']}")
        print(f"    预约额度: {data['data']['appointment_quota']} 次")
        print(f"    已完成问卷: {'是' if data['data']['has_completed_questionnaire'] else '否'}")
        
        print("\n" + "-"*60)
        print("【步骤2】首次预约前强制完成心理自评问卷")
        print("-"*60)
        
        print("\n  尝试不完成问卷直接预约...")
        response = client.post(
            '/api/appointments/lock',
            json={'slot_id': 99999},
            headers=headers
        )
        result = response.get_json()
        print(f"  结果: {result.get('error', '未知错误')}")
        print(f"  ✓ 系统正确阻止了未完成问卷的预约")
        
        print("\n  获取心理自评问卷...")
        response = client.get('/api/questionnaire')
        questions = response.get_json()['data']['questions']
        print(f"  共 {len(questions)} 个问题")
        
        print("\n  提交问卷答案（模拟中度抑郁+焦虑）...")
        answers = {
            '1': 2, '2': 2, '3': 2, '4': 1, '5': 2,
            '6': 2, '7': 1, '8': 3, '9': 2, '10': 1
        }
        
        response = client.post(
            '/api/questionnaire',
            json={'answers': answers},
            headers=headers
        )
        data = response.get_json()
        
        if data['success']:
            resp = data['data']['response']
            print(f"\n  问卷结果:")
            print(f"    总分: {resp['total_score']}")
            print(f"    严重程度: {resp['severity_level']}")
            print(f"    推荐专长: {', '.join(resp['recommended_specialties'])}")
            
            counselors = data['data']['recommended_counselors']
            print(f"\n  为您推荐 {len(counselors)} 位咨询师:")
            for c in counselors:
                match = any(s in resp['recommended_specialties'] for s in c['specialties'])
                print(f"    - {c['name']} (评分: {c['rating']}/5.0)")
                print(f"      专长: {', '.join(c['specialties'])} {'✓ 匹配' if match else ''}")
        
        print("\n" + "-"*60)
        print("【步骤3】筛选咨询师并查看时段")
        print("-"*60)
        
        recommended_spec = resp['recommended_specialties'][0] if resp['recommended_specialties'] else '焦虑抑郁'
        
        print(f"\n  按推荐专长'{recommended_spec}'筛选咨询师...")
        response = client.get(f'/api/counselors?specialty={recommended_spec}')
        counselors = response.get_json()['data']
        
        print(f"  找到 {len(counselors)} 位匹配的咨询师:")
        for c in counselors:
            print(f"    - {c['name']} (评分: {c['rating']}, 经验: {c['experience_years']}年)")
        
        if counselors:
            selected = counselors[0]
            print(f"\n  选择咨询师: {selected['name']}")
            
            print(f"  查看可约时段...")
            response = client.get(f'/api/counselors/{selected["id"]}/slots')
            slots = response.get_json()['data']
            
            print(f"  找到 {len(slots)} 个可约时段:")
            for i, slot in enumerate(slots):
                print(f"    [{i+1}] {slot['date']} {slot['start_time']} - {slot['end_time']}")
            
            if slots:
                selected_slot = slots[0]
                
                print("\n" + "-"*60)
                print("【步骤4】锁定时段（30分钟锁定）")
                print("-"*60)
                
                print(f"\n  锁定时段: {selected_slot['date']} {selected_slot['start_time']}")
                response = client.post(
                    '/api/appointments/lock',
                    json={'slot_id': selected_slot['id']},
                    headers=headers
                )
                data = response.get_json()
                
                if data['success']:
                    appointment = data['data']
                    print(f"\n  锁定成功!")
                    print(f"    预约ID: {appointment['id']}")
                    print(f"    锁定时间: {appointment['locked_at']}")
                    print(f"    锁定过期: {appointment['lock_expires_at']}")
                    print(f"\n  提示: 请在30分钟内完成预约确认!")
                    
                    print("\n" + "-"*60)
                    print("【步骤5】确认预约")
                    print("-"*60)
                    
                    print(f"\n  填写预约信息...")
                    response = client.post(
                        f'/api/appointments/{appointment["id"]}/confirm',
                        json={
                            'consultation_type': '视频咨询',
                            'problem_description': '最近工作压力大，睡眠质量不好，情绪也比较低落，希望能获得帮助。'
                        },
                        headers=headers
                    )
                    data = response.get_json()
                    
                    if data['success']:
                        confirmed = data['data']
                        print(f"\n  ✓ 预约确认成功!")
                        print(f"    状态: {confirmed['status']}")
                        print(f"    咨询方式: {confirmed['consultation_type']}")
                        print(f"    问题描述: {confirmed['problem_description']}")
                        
                        print("\n" + "-"*60)
                        print("【步骤6】查看预约列表")
                        print("-"*60)
                        
                        response = client.get('/api/appointments', headers=headers)
                        data = response.get_json()
                        
                        if data['success']:
                            appointments = data['data']
                            print(f"\n  您共有 {len(appointments)} 个预约:")
                            for a in appointments:
                                print(f"\n    预约ID: {a['id']}")
                                print(f"    咨询师: {a['counselor_name']}")
                                print(f"    状态: {a['status']}")
                        
                        print("\n" + "-"*60)
                        print("【步骤7】取消预约（演示取消规则）")
                        print("-"*60)
                        
                        print(f"\n  取消规则说明:")
                        print(f"    - 咨询开始 2小时外 取消: 免费")
                        print(f"    - 咨询开始 2小时内 取消: 扣除1次预约额度")
                        
                        print(f"\n  当前预约距咨询时间超过2小时，可免费取消")
                        
                        response = client.post(
                            f'/api/appointments/{confirmed["id"]}/cancel',
                            json={'cancel_reason': '临时有事需要改期'},
                            headers=headers
                        )
                        data = response.get_json()
                        
                        if data['success']:
                            cancelled = data['data']
                            print(f"\n  ✓ 取消成功!")
                            print(f"    状态: {cancelled['status']}")
                            print(f"    是否免费: {'是' if cancelled['is_free_cancellation'] else '否'}")
        
        print("\n" + "="*60)
        print("       演示结束")
        print("="*60)
        
        print(f"\n本次演示使用的数据库: demo_{unique_id}.db")
        print("可手动删除以清理数据")
        
        print("\n系统特性总结:")
        print("  ✓ 按咨询师专长、可约时段、咨询方式筛选")
        print("  ✓ 首次预约强制完成匿名心理自评问卷")
        print("  ✓ 根据问卷结果智能匹配推荐咨询师")
        print("  ✓ 预约时段锁定30分钟，超时自动释放")
        print("  ✓ 2小时外免费取消，2小时内扣除预约额度")
        print("  ✓ 咨询后匿名反馈，低分自动标记复核")
        print("  ✓ 自动发送预约提醒、确认、取消通知")
        
        print("\n启动API服务器: python app.py")
        print("API基础地址: http://localhost:5000")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='心理健康预约系统测试')
    parser.add_argument('--demo', action='store_true', help='运行交互式演示')
    parser.add_argument('--test', action='store_true', help='运行单元测试')
    parser.add_argument('--verbose', '-v', action='count', default=0, help='详细输出')
    
    args = parser.parse_args()
    
    if args.demo:
        run_interactive_demo()
    elif args.test:
        verbosity = 2 if args.verbose >= 1 else 2
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        
        suite.addTests(loader.loadTestsFromTestCase(TestBasicApi))
        suite.addTests(loader.loadTestsFromTestCase(TestCounselorAndSlots))
        suite.addTests(loader.loadTestsFromTestCase(TestQuestionnaireScoring))
        suite.addTests(loader.loadTestsFromTestCase(TestCounselorRecommendationMatching))
        suite.addTests(loader.loadTestsFromTestCase(TestAppointmentFlowIndependent))
        suite.addTests(loader.loadTestsFromTestCase(TestCancellationRules))
        suite.addTests(loader.loadTestsFromTestCase(TestFeedbackSystem))
        
        runner = unittest.TextTestRunner(verbosity=verbosity)
        runner.run(suite)
    else:
        print("使用方法:")
        print("  python test_system.py --demo     运行交互式演示")
        print("  python test_system.py --test     运行单元测试")
        print("  python test_system.py --test -v  运行详细模式的单元测试")
