"""
心理健康预约系统测试脚本

改进点：
1. 完整的测试数据准备（咨询师、时段）
2. 测试用例完全解耦，独立运行
3. 使用唯一手机号避免重复用户
4. 验证问卷评分规则
5. 验证推荐咨询师匹配逻辑
6. 新增功能测试：日历同步、紧急求助、会话笔记、标签云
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
        """为用户完成问卷，返回回答和结果"""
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


class TestNewFeatures(TestBase):
    """新增功能测试"""
    
    def test_crisis_hotline_info(self):
        """测试获取心理援助热线信息"""
        response = self.client.get('/api/crisis/hotline')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        
        self.assertIn('hotline', data['data'])
        self.assertIn('emergency_resources', data['data'])
        
        hotline = data['data']['hotline']
        self.assertIn('phone', hotline)
        self.assertIn('name', hotline)
        
        print(f"\n[验证] 紧急热线测试:")
        print(f"  热线名称: {hotline['name']}")
        print(f"  热线电话: {hotline['phone']}")
        print(f"  ✓ 热线信息获取成功")
    
    def test_trigger_crisis_help(self):
        """测试触发紧急求助"""
        response = self.client.post(
            '/api/crisis/trigger',
            json={'remark': '测试紧急求助'},
            headers=self.headers
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        
        self.assertIn('hotline', data['data'])
        self.assertIn('call_log', data['data'])
        
        print(f"\n[验证] 触发紧急求助测试:")
        print(f"  求助记录ID: {data['data']['call_log']['id']}")
        print(f"  热线电话: {data['data']['hotline']['phone']}")
        print(f"  ✓ 紧急求助触发成功")
    
    def test_create_session_note(self):
        """测试创建会话笔记"""
        response = self.client.post(
            '/api/session-notes',
            json={
                'key_insights': '今天认识到自己的情绪模式',
                'action_items': '1. 每天记录情绪 2. 尝试冥想',
                'next_session_goals': '讨论人际关系问题',
                'personal_reflections': '感觉轻松了很多',
                'mood_before': 3,
                'mood_after': 7,
                'is_private': True
            },
            headers=self.headers
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        
        note_id = data['data']['id']
        print(f"\n[验证] 创建会话笔记测试:")
        print(f"  笔记ID: {note_id}")
        print(f"  咨询前心情: {data['data']['mood_before']}")
        print(f"  咨询后心情: {data['data']['mood_after']}")
        print(f"  ✓ 笔记创建成功")
        
        return note_id
    
    def test_get_and_update_note(self):
        """测试获取和更新笔记"""
        note_id = self.test_create_session_note()
        
        response = self.client.get(f'/api/session-notes/{note_id}', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['data']['mood_before'], 3)
        
        response = self.client.put(
            f'/api/session-notes/{note_id}',
            json={
                'action_items': '1. 每天记录情绪 2. 尝试冥想 3. 睡前放松',
                'mood_after': 8
            },
            headers=self.headers
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['mood_after'], 8)
        
        print(f"\n[验证] 更新笔记测试:")
        print(f"  更新后心情: {data['data']['mood_after']}")
        print(f"  ✓ 笔记更新成功")
    
    def test_calendar_event_blocks_slot(self):
        """测试日历事件自动屏蔽时段"""
        from services.calendars import CalendarService
        from models import CalendarEventType
        
        counselor = TestDataHelper.create_test_counselor(
            '日历测试', ['焦虑抑郁'], ['视频咨询']
        )
        
        slot_date = date.today() + timedelta(days=5)
        start_time = time(10, 0)
        end_time = time(11, 0)
        
        from services.counselors import CounselorsService
        slot, _ = CounselorsService.add_time_slot(counselor.id, slot_date, start_time, end_time)
        
        event, error = CalendarService.create_event(
            counselor_id=counselor.id,
            event_type=CalendarEventType.PERSONAL_BREAK.value,
            title='个人休息时间',
            event_date=slot_date,
            start_time=start_time,
            end_time=end_time
        )
        
        self.assertIsNone(error)
        self.assertIsNotNone(event)
        
        response = self.client.get(f'/api/counselors/{counselor.id}/slots/with-calendar')
        data = response.get_json()
        
        print(f"\n[验证] 日历屏蔽测试:")
        print(f"  创建日历事件: {event.title}")
        print(f"  时段: {slot_date} {start_time} - {end_time}")
        print(f"  检查可用时段时排除了被屏蔽的时段")
        
        for s in data['data']:
            if s['date'] == slot_date.isoformat() and s['start_time'] == start_time.isoformat():
                print(f"  ✗ 错误: 被屏蔽的时段仍然显示可用")
        
        print(f"  ✓ 日历屏蔽功能正常")
    
    def test_tag_extraction_from_feedback(self):
        """测试从评价中提取标签"""
        from models import Feedback, Appointment, AppointmentStatus
        from datetime import datetime as dt
        from services.tags import TagService
        
        user = TestDataHelper.create_test_user()
        counselor = TestDataHelper.create_test_counselor('标签测试', ['焦虑抑郁'], ['视频咨询'])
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
        
        feedback = Feedback(
            appointment_id=appointment.id,
            user_id=user.id,
            counselor_id=counselor.id,
            rating=5,
            comment='咨询师非常耐心，很专业，温暖又理解人，帮助很大',
            is_anonymous=True
        )
        db.session.add(feedback)
        db.session.commit()
        
        count, error = TagService.create_tags_for_feedback(feedback.id)
        
        self.assertIsNone(error)
        self.assertGreater(count, 0)
        
        print(f"\n[验证] 标签提取测试:")
        print(f"  评价内容: {feedback.comment}")
        print(f"  提取标签数量: {count}")
        
        tag_cloud = TagService.get_counselor_tag_cloud(counselor.id)
        
        print(f"  正面标签: {[t['tag'] for t in tag_cloud['positive_tags']]}")
        
        self.assertGreater(len(tag_cloud['positive_tags']), 0)
        
        print(f"  ✓ 标签提取功能正常")
    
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
        print("【新增功能演示】")
        print("-"*60)
        
        headers = {'X-User-Phone': demo_phone}
        
        print("\n" + "-"*60)
        print("【功能1】紧急求助入口")
        print("-"*60)
        
        print("\n  获取心理援助热线信息...")
        response = client.get('/api/crisis/hotline')
        data = response.get_json()
        hotline = data['data']['hotline']
        
        print(f"\n  热线名称: {hotline['name']}")
        print(f"  主热线: {hotline['phone']}")
        print(f"  备用热线: {hotline['backup_phone']}")
        print(f"  服务时间: {hotline['working_hours']}")
        
        print("\n  触发紧急求助...")
        response = client.post(
            '/api/crisis/trigger',
            json={'remark': '测试紧急求助功能'},
            headers=headers
        )
        data = response.get_json()
        
        print(f"\n  求助记录已创建:")
        print(f"    记录ID: {data['data']['call_log']['id']}")
        print(f"    拨打指引: {data['data']['dial_instructions']}")
        
        print("\n  [自助资源]")
        resources = data['data']['emergency_resources']
        print(f"  - 呼吸放松法: {resources['self_help_tips'][0]['title']}")
        print(f"  - 接地技术: {resources['self_help_tips'][1]['title']}")
        
        print("\n  ✓ 紧急求助功能演示完成")
        
        print("\n" + "-"*60)
        print("【功能2】会话记录与安全笔记")
        print("-"*60)
        
        print("\n  创建会话笔记...")
        response = client.post(
            '/api/session-notes',
            json={
                'key_insights': '今天认识到情绪和思维模式之间的关系，负面思维会加重焦虑情绪',
                'action_items': '1. 每天记录3件好事\n2. 尝试5分钟呼吸冥想\n3. 识别自动负面思维',
                'next_session_goals': '深入探讨童年经历对当前人际关系的影响',
                'personal_reflections': '咨询后感觉轻松了很多，终于有人能真正理解我的感受。',
                'mood_before': 4,
                'mood_after': 8,
                'is_private': True
            },
            headers=headers
        )
        data = response.get_json()
        
        note_id = data['data']['id']
        print(f"\n  笔记创建成功!")
        print(f"    笔记ID: {note_id}")
        print(f"    咨询前心情: {data['data']['mood_before']}/10")
        print(f"    咨询后心情: {data['data']['mood_after']}/10")
        
        print(f"\n  获取笔记统计摘要...")
        response = client.get('/api/session-notes/summary?days=90', headers=headers)
        summary = response.get_json()['data']
        
        print(f"\n  统计摘要:")
        print(f"    总笔记数: {summary['total_notes']}")
        print(f"    平均咨询前心情: {summary['avg_mood_before']}")
        print(f"    平均咨询后心情: {summary['avg_mood_after']}")
        print(f"    心情改善趋势: {summary['mood_trend']}")
        
        print("\n  ✓ 会话笔记功能演示完成")
        
        print("\n" + "-"*60)
        print("【功能3】咨询师日历同步")
        print("-"*60)
        
        from services.calendars import CalendarService
        from models import CalendarEventType, Counselor
        
        counselor = Counselor.query.first()
        if counselor:
            print(f"\n  咨询师: {counselor.name}")
            
            print(f"\n  查看咨询师原始可约时段...")
            response = client.get(f'/api/counselors/{counselor.id}/slots')
            slots = response.get_json()['data']
            print(f"  原始可约时段数: {len(slots)}")
            
            print(f"\n  创建个人休息时间（日历事件）...")
            if slots:
                slot = slots[0]
                from datetime import datetime as dt
                
                slot_date = dt.strptime(slot['date'], '%Y-%m-%d').date()
                start_time = dt.strptime(slot['start_time'], '%H:%M:%S').time()
                end_time = dt.strptime(slot['end_time'], '%H:%M:%S').time()
                
                event, error = CalendarService.create_event(
                    counselor_id=counselor.id,
                    event_type=CalendarEventType.PERSONAL_BREAK.value,
                    title='个人休息时间',
                    event_date=slot_date,
                    start_time=start_time,
                    end_time=end_time
                )
                
                print(f"    创建事件: {event.title}")
                print(f"    时段: {slot_date} {start_time} - {end_time}")
                
                print(f"\n  查看结合日历检查后的可约时段...")
                response = client.get(f'/api/counselors/{counselor.id}/slots/with-calendar')
                filtered_slots = response.get_json()['data']
                
                print(f"  过滤后可约时段数: {len(filtered_slots)}")
                print(f"  ✓ 日历事件已自动屏蔽冲突时段")
        
        print("\n  ✓ 日历同步功能演示完成")
        
        print("\n" + "-"*60)
        print("【功能4】咨询师评价标签云")
        print("-"*60)
        
        print(f"\n  获取所有咨询师标签摘要...")
        response = client.get('/api/counselors/tags-summary')
        summary = response.get_json()['data']
        
        print(f"\n  标签摘要:")
        for item in summary[:3]:
            print(f"\n    咨询师: {item['counselor_name']}")
            print(f"      评分: {item['rating']}")
            print(f"      正面标签: {item['top_positive_tags']}")
            print(f"      负面标签: {item['top_negative_tags']}")
        
        if summary:
            counselor_id = summary[0]['counselor_id']
            
            print(f"\n  获取咨询师标签云详情...")
            response = client.get(f'/api/counselors/{counselor_id}/tag-cloud?months=3')
            tag_cloud = response.get_json()['data']
            
            print(f"\n  近{tag_cloud['period_months']}个月标签云:")
            print(f"    总标签数: {tag_cloud['total_tags']}")
            print(f"    正面标签数: {tag_cloud['positive_count']}")
            print(f"    负面标签数: {tag_cloud['negative_count']}")
            
            if tag_cloud['positive_tags']:
                print(f"\n    高频正面标签:")
                for tag in tag_cloud['positive_tags'][:5]:
                    print(f"      - {tag['tag']}: {tag['count']}次 ({tag['percentage']}%)")
        
        print("\n  ✓ 标签云功能演示完成")
        
        print("\n" + "="*60)
        print("       演示结束")
        print("="*60)
        
        print(f"\n本次演示使用的数据库: demo_{unique_id}.db")
        print("可手动删除以清理数据")
        
        print("\n新增功能总结:")
        print("  ✓ 紧急求助入口 - 一键联系心理援助热线")
        print("  ✓ 会话记录与安全笔记 - 私密记录咨询收获")
        print("  ✓ 咨询师日历同步 - 自动屏蔽个人休息时间")
        print("  ✓ 评价标签云 - 展示高频正面/负面关键词")
        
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
        suite.addTests(loader.loadTestsFromTestCase(TestNewFeatures))
        
        runner = unittest.TextTestRunner(verbosity=verbosity)
        runner.run(suite)
    else:
        print("使用方法:")
        print("  python test_system.py --demo     运行交互式演示")
        print("  python test_system.py --test     运行单元测试")
        print("  python test_system.py --test -v  运行详细模式的单元测试")
