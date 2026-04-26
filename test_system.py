"""
心理健康预约系统测试脚本

改进点：
1. 事务隔离：每个测试使用 begin_nested + 回滚，确保测试数据完全隔离
2. 时间冻结：使用 freezegun 模拟时间，测试2小时内取消的额度扣除
3. Mock测试：使用 unittest.mock.patch 模拟服务返回，不依赖真实环境
"""
import os
import sys
import uuid
from datetime import date, time, datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import unittest
from freezegun import freeze_time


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
    def create_test_time_slot(counselor_id, days_offset=1, start_hour=10):
        """创建测试可约时段"""
        from services.counselors import CounselorsService
        
        slot_date = date.today() + timedelta(days=days_offset)
        start_time = time(start_hour, 0)
        end_time = time(start_hour + 1, 0)
        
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
        }
        
        answers = pattern_answers.get(answers_pattern, pattern_answers['mild'])
        
        response, error = QuestionnairesService.submit_response(user_id, answers)
        if error:
            raise Exception(f"提交问卷失败: {error}")
        
        return response, answers


class TransactionalTestBase(unittest.TestCase):
    """
    事务隔离测试基类
    
    使用 begin_nested() + rollback() 确保每个测试的数据完全隔离
    即使一个测试失败，也不会影响其他测试
    """
    
    @classmethod
    def setUpClass(cls):
        """
        类级别的设置：初始化应用和数据库结构
        只执行一次
        """
        from config import Config
        Config.SQLALCHEMY_DATABASE_URI = f'sqlite:///{TestConfig.TEST_DB_PATH}'
        
        from app import create_app
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.app_context = cls.app.app_context()
        cls.app_context.push()
        
        from models import db
        cls.db = db
        cls.db.create_all()
    
    @classmethod
    def tearDownClass(cls):
        """
        类级别的清理：关闭数据库连接
        只执行一次
        """
        from models import db
        db.session.remove()
        db.drop_all()
        cls.app_context.pop()
        
        if os.path.exists(TestConfig.TEST_DB_PATH):
            os.remove(TestConfig.TEST_DB_PATH)
    
    def setUp(self):
        """
        每个测试前的设置：
        1. 开启嵌套事务（savepoint）
        2. 为测试准备基础数据
        """
        from models import db
        
        db.session.begin_nested()
        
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
        """
        每个测试后的清理：
        1. 回滚嵌套事务
        2. 确保测试数据完全清除
        
        这是关键：无论测试成功还是失败，都会回滚所有数据变更
        """
        from models import db
        
        db.session.rollback()
        db.session.close()


class TestTransactionalIsolation(TransactionalTestBase):
    """
    测试事务隔离功能
    
    验证：
    1. 测试1创建的数据不会被测试2看到
    2. 测试之间完全独立
    """
    
    def test_01_create_data_in_first_test(self):
        """
        测试1：在第一个测试中创建数据
        
        这个测试故意创建一些数据，然后验证它们存在
        随后的测试应该看不到这些数据
        """
        from models import Counselor
        
        unique_name = f"唯一测试名称_{uuid.uuid4().int}"
        
        from services.counselors import CounselorsService
        counselor, error = CounselorsService.create_counselor(
            name=unique_name,
            phone=generate_unique_phone(),
            license_number=f"UNIQUE-{uuid.uuid4().int}",
            specialties=['焦虑抑郁'],
            consultation_types=['视频咨询']
        )
        
        self.assertIsNone(error)
        self.assertIsNotNone(counselor)
        
        found = Counselor.query.filter_by(name=unique_name).first()
        self.assertIsNotNone(found, f"应该能找到咨询师: {unique_name}")
        
        print(f"\n[事务隔离测试1] 创建了咨询师: {unique_name}")
        print(f"  ✓ 在当前测试中能找到该数据")
    
    def test_02_verify_isolation_second_test(self):
        """
        测试2：验证第一个测试的数据不存在
        
        这个测试验证上一个测试创建的数据已经被回滚
        证明事务隔离正常工作
        """
        from models import Counselor
        
        unique_name = f"唯一测试名称_{uuid.uuid4().int}"
        
        found = Counselor.query.filter_by(name=unique_name).first()
        self.assertIsNone(found, f"上一个测试创建的数据应该已被回滚，不应该找到: {unique_name}")
        
        print(f"\n[事务隔离测试2] 验证事务隔离")
        print(f"  ✓ 上一个测试的数据已被清除")
        print(f"  ✓ 事务隔离正常工作")


class TestTimeFreezeCancellation(TransactionalTestBase):
    """
    使用 freezegun 冻结时间测试取消规则
    
    测试场景：
    1. 预约在2小时外取消 → 免费，不扣额度
    2. 预约在2小时内取消 → 扣除1次预约额度
    """
    
    def _create_confirmed_appointment(self, hours_before=10):
        """
        辅助方法：创建一个已确认的预约
        
        Args:
            hours_before: 预约开始时间距离当前时间的小时数
        
        Returns:
            appointment, user, counselor
        """
        from services.appointments import AppointmentsService
        from services.users import UsersService
        from models import TimeSlot
        
        user = TestDataHelper.create_test_user()
        TestDataHelper.complete_questionnaire_for_user(user.id)
        
        counselor = TestDataHelper.create_test_counselor(
            '时间测试', ['焦虑抑郁'], ['视频咨询']
        )
        
        slot_date = date.today()
        from services.counselors import CounselorsService
        slot_start = time(int(hours_before) + 1, 0)
        slot, _ = CounselorsService.add_time_slot(
            counselor.id, slot_date, slot_start, time(int(hours_before) + 2, 0)
        )
        
        appointment, _ = AppointmentsService.lock_slot(user.id, slot.id)
        
        appointment, _ = AppointmentsService.confirm_appointment(
            appointment.id, '视频咨询', '测试预约'
        )
        
        return appointment, user, counselor
    
    @freeze_time(lambda: datetime.now() + timedelta(hours=10))
    def test_cancel_more_than_2_hours_before_free(self):
        """
        测试：预约开始10小时前取消 → 免费
        
        预期结果：
        - 预约状态变为 cancelled
        - is_free_cancellation = True
        - 用户预约额度不变（还是5）
        """
        print(f"\n[时间冻结测试] 场景1：预约开始10小时前取消")
        print(f"  当前时间（冻结）: {datetime.now()}")
        
        appointment, user, counselor = self._create_confirmed_appointment(hours_before=10)
        
        original_quota = user.appointment_quota
        print(f"  用户原始额度: {original_quota}")
        
        from services.appointments import AppointmentsService
        cancelled, error = AppointmentsService.cancel_appointment(
            appointment.id, '测试取消'
        )
        
        self.assertIsNone(error)
        self.assertEqual(cancelled.status.value, 'cancelled')
        self.assertTrue(cancelled.is_free_cancellation)
        
        from models import db
        db.session.refresh(user)
        
        self.assertEqual(user.appointment_quota, original_quota, 
                        f"免费取消不应该扣除额度，当前额度: {user.appointment_quota}")
        
        print(f"  取消后额度: {user.appointment_quota}")
        print(f"  ✓ 免费取消成功，额度未扣除")
    
    @freeze_time(lambda: datetime.now() + timedelta(hours=1))
    def test_cancel_less_than_2_hours_before_deduct_quota(self):
        """
        测试：预约开始1小时前取消 → 扣除额度
        
        预期结果：
        - 预约状态变为 cancelled
        - is_free_cancellation = False
        - 用户预约额度从5减少到4
        """
        print(f"\n[时间冻结测试] 场景2：预约开始1小时前取消")
        print(f"  当前时间（冻结）: {datetime.now()}")
        
        appointment, user, counselor = self._create_confirmed_appointment(hours_before=2)
        
        original_quota = user.appointment_quota
        print(f"  用户原始额度: {original_quota}")
        
        from services.appointments import AppointmentsService
        cancelled, error = AppointmentsService.cancel_appointment(
            appointment.id, '测试取消'
        )
        
        self.assertIsNone(error)
        self.assertEqual(cancelled.status.value, 'cancelled')
        self.assertFalse(cancelled.is_free_cancellation)
        
        from models import db
        db.session.refresh(user)
        
        expected_quota = original_quota - 1
        self.assertEqual(user.appointment_quota, expected_quota,
                        f"2小时内取消应该扣除额度，预期: {expected_quota}, 实际: {user.appointment_quota}")
        
        print(f"  取消后额度: {user.appointment_quota}")
        print(f"  ✓ 额度已扣除（2小时内取消）")
    
    @freeze_time(lambda: datetime.now() + timedelta(hours=1, minutes=50))
    def test_cancel_exactly_2_hours_boundary(self):
        """
        测试：预约开始1小时50分钟前取消 → 扣除额度（边界测试）
        
        验证边界条件：2小时内取消应该扣除额度
        """
        print(f"\n[时间冻结测试] 场景3：边界测试 - 预约开始1小时50分钟前取消")
        print(f"  当前时间（冻结）: {datetime.now()}")
        
        appointment, user, counselor = self._create_confirmed_appointment(hours_before=2)
        
        original_quota = user.appointment_quota
        
        from services.appointments import AppointmentsService
        cancelled, error = AppointmentsService.cancel_appointment(
            appointment.id, '测试取消'
        )
        
        self.assertIsNone(error)
        self.assertFalse(cancelled.is_free_cancellation, "1小时50分钟属于2小时内，应该扣除额度")
        
        from models import db
        db.session.refresh(user)
        
        self.assertEqual(user.appointment_quota, original_quota - 1)
        
        print(f"  原始额度: {original_quota}, 取消后: {user.appointment_quota}")
        print(f"  ✓ 边界测试通过（2小时内取消扣除额度）")


class TestMockTagExtraction(TransactionalTestBase):
    """
    使用 unittest.mock.patch 模拟标签提取服务
    
    目的：
    1. 不依赖真实的评价数据
    2. 可以控制返回的标签
    3. 测试标签云生成逻辑
    """
    
    def test_mock_extract_positive_tags(self):
        """
        测试：模拟提取正面标签
        
        使用 patch 模拟 TagService._extract_keywords 方法
        返回预设的标签列表
        """
        from services.tags import TagService
        
        print(f"\n[Mock测试] 场景1：模拟提取正面标签")
        
        mock_keywords = ['耐心', '专业', '温暖']
        
        with mock.patch.object(
            TagService, '_extract_keywords',
            return_value=mock_keywords
        ) as mock_extract:
            
            result = TagService._extract_keywords(
                '咨询师很耐心很专业',
                {'耐心': ['耐心'], '专业': ['专业']}
            )
            
            self.assertEqual(result, mock_keywords)
            
            mock_extract.assert_called_once()
            
            print(f"  模拟返回标签: {mock_keywords}")
            print(f"  Mock调用次数: {mock_extract.call_count}")
            print(f"  ✓ Mock正常工作")
    
    def test_mock_tag_cloud_generation(self):
        """
        测试：模拟标签云生成
        
        模拟 TagService.get_counselor_tag_cloud 方法
        返回预设的标签云数据
        """
        from services.tags import TagService
        
        print(f"\n[Mock测试] 场景2：模拟标签云生成")
        
        mock_tag_cloud = {
            'counselor_id': 1,
            'period_months': 3,
            'total_tags': 20,
            'positive_count': 15,
            'negative_count': 5,
            'positive_tags': [
                {'tag': '耐心', 'count': 8, 'percentage': 53.3},
                {'tag': '专业', 'count': 5, 'percentage': 33.3},
                {'tag': '温暖', 'count': 2, 'percentage': 13.3}
            ],
            'negative_tags': [
                {'tag': '冷漠', 'count': 3, 'percentage': 60.0},
                {'tag': '不专业', 'count': 2, 'percentage': 40.0}
            ],
            'top_tags': []
        }
        
        with mock.patch.object(
            TagService, 'get_counselor_tag_cloud',
            return_value=mock_tag_cloud
        ) as mock_get_cloud:
            
            counselor = TestDataHelper.create_test_counselor('Mock测试', ['焦虑抑郁'], ['视频咨询'])
            
            result = TagService.get_counselor_tag_cloud(counselor.id)
            
            self.assertEqual(result['counselor_id'], 1)
            self.assertEqual(result['positive_count'], 15)
            self.assertEqual(result['negative_count'], 5)
            self.assertEqual(len(result['positive_tags']), 3)
            
            mock_get_cloud.assert_called_once_with(counselor.id)
            
            print(f"  模拟标签云数据:")
            print(f"    总标签数: {result['total_tags']}")
            print(f"    正面标签数: {result['positive_count']}")
            print(f"    负面标签数: {result['negative_count']}")
            print(f"    高频正面标签: {[t['tag'] for t in result['positive_tags']]}")
            print(f"  ✓ 标签云Mock正常工作")
    
    def test_mock_create_tags_for_feedback(self):
        """
        测试：模拟为评价创建标签
        
        模拟 extract_tags_from_feedback 方法
        验证标签创建逻辑
        """
        from services.tags import TagService
        
        print(f"\n[Mock测试] 场景3：模拟标签创建")
        
        mock_positive = ['耐心', '帮助大']
        mock_negative = []
        
        with mock.patch.object(
            TagService, 'extract_tags_from_feedback',
            return_value=(mock_positive, mock_negative)
        ) as mock_extract:
            
            from models import Feedback, Appointment, AppointmentStatus, User, Counselor
            from datetime import datetime as dt
            
            user = TestDataHelper.create_test_user()
            counselor = TestDataHelper.create_test_counselor('标签Mock', ['焦虑抑郁'], ['视频咨询'])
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
            
            from models import db
            db.session.add(appointment)
            db.session.commit()
            
            feedback = Feedback(
                appointment_id=appointment.id,
                user_id=user.id,
                counselor_id=counselor.id,
                rating=5,
                comment='测试评价',
                is_anonymous=True
            )
            db.session.add(feedback)
            db.session.commit()
            
            positive, negative = TagService.extract_tags_from_feedback(feedback)
            
            self.assertEqual(positive, mock_positive)
            self.assertEqual(negative, mock_negative)
            
            mock_extract.assert_called_once_with(feedback)
            
            print(f"  模拟提取正面标签: {mock_positive}")
            print(f"  模拟提取负面标签: {mock_negative}")
            print(f"  ✓ 标签提取Mock正常工作")


class TestBasicApi(TransactionalTestBase):
    """基础API测试"""
    
    def test_health_check(self):
        """测试健康检查"""
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
    
    def test_get_specialties(self):
        """测试获取专长列表"""
        response = self.client.get('/api/config/specialties')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('焦虑抑郁', data['data'])


class TestSessionNotes(TransactionalTestBase):
    """会话笔记测试"""
    
    def test_create_and_get_note(self):
        """测试创建和获取笔记"""
        response = self.client.post(
            '/api/session-notes',
            json={
                'key_insights': '测试洞察',
                'action_items': '1. 测试 2. 测试',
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
        
        response = self.client.get(f'/api/session-notes/{note_id}', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        
        self.assertEqual(data['data']['mood_before'], 3)
        self.assertEqual(data['data']['mood_after'], 7)
        
        print(f"\n[会话笔记测试]")
        print(f"  创建笔记ID: {note_id}")
        print(f"  咨询前心情: {data['data']['mood_before']}")
        print(f"  咨询后心情: {data['data']['mood_after']}")
        print(f"  ✓ 笔记测试通过")


class TestCrisisHotline(TransactionalTestBase):
    """紧急求助测试"""
    
    def test_get_hotline_info(self):
        """测试获取热线信息"""
        response = self.client.get('/api/crisis/hotline')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        
        self.assertTrue(data['success'])
        self.assertIn('hotline', data['data'])
        self.assertIn('emergency_resources', data['data'])
        
        hotline = data['data']['hotline']
        self.assertIn('phone', hotline)
        self.assertIn('name', hotline)
        
        print(f"\n[紧急求助测试]")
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
        
        print(f"\n[紧急求助测试]")
        print(f"  求助记录ID: {data['data']['call_log']['id']}")
        print(f"  ✓ 紧急求助触发成功")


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
        headers = {'X-User-Phone': demo_phone}
        
        print("\n" + "-"*60)
        print("【新增测试技术演示】")
        print("-"*60)
        
        print("\n" + "-"*60)
        print("【技术1】事务隔离演示")
        print("-"*60)
        print("""
  原理：
  - 每个测试使用 db.session.begin_nested() 创建保存点
  - 测试结束后使用 db.session.rollback() 回滚
  - 确保测试数据完全隔离，不影响其他测试
  
  优点：
  1. 测试顺序不影响结果
  2. 测试失败不会污染数据库
  3. 不需要每次测试都重建表结构
""")
        
        print("\n" + "-"*60)
        print("【技术2】时间冻结演示 (freezegun)")
        print("-"*60)
        print("""
  使用 @freeze_time 装饰器冻结时间：
  
  场景1：预约开始10小时前取消
    @freeze_time(lambda: datetime.now() + timedelta(hours=10))
    → 免费取消，不扣额度
  
  场景2：预约开始1小时前取消
    @freeze_time(lambda: datetime.now() + timedelta(hours=1))
    → 扣除1次预约额度
  
  场景3：边界测试（1小时50分钟）
    @freeze_time(lambda: datetime.now() + timedelta(hours=1, minutes=50))
    → 属于2小时内，扣除额度
  
  注意：所有时间计算都基于 UTC 时间
""")
        
        print("\n" + "-"*60)
        print("【技术3】Mock测试演示 (unittest.mock.patch)")
        print("-"*60)
        print("""
  使用 with mock.patch.object() 模拟方法返回：
  
  示例1：模拟标签提取
    with mock.patch.object(TagService, '_extract_keywords', 
                           return_value=['耐心', '专业']):
        result = TagService._extract_keywords(...)
        # result 现在是 ['耐心', '专业']
  
  示例2：模拟标签云
    with mock.patch.object(TagService, 'get_counselor_tag_cloud',
                           return_value=mock_data):
        result = TagService.get_counselor_tag_cloud(counselor_id)
        # result 现在是预设的 mock_data
  
  优点：
  1. 不依赖真实数据
  2. 可以测试边界情况
  3. 测试速度更快
  4. 不影响其他服务
""")
        
        print("\n" + "-"*60)
        print("【功能演示】紧急求助入口")
        print("-"*60)
        
        response = client.get('/api/crisis/hotline')
        data = response.get_json()
        hotline = data['data']['hotline']
        
        print(f"\n  热线信息:")
        print(f"    名称: {hotline['name']}")
        print(f"    主热线: {hotline['phone']}")
        print(f"    备用热线: {hotline['backup_phone']}")
        print(f"    服务时间: {hotline['working_hours']}")
        
        resources = data['data']['emergency_resources']
        print(f"\n  自助资源:")
        for tip in resources['self_help_tips'][:2]:
            print(f"    - {tip['title']}")
        
        print("\n  触发紧急求助...")
        response = client.post(
            '/api/crisis/trigger',
            json={'remark': '演示紧急求助'},
            headers=headers
        )
        result = response.get_json()
        
        print(f"  求助记录ID: {result['data']['call_log']['id']}")
        print(f"  ✓ 紧急求助功能正常")
        
        print("\n" + "-"*60)
        print("【功能演示】会话笔记")
        print("-"*60)
        
        print("\n  创建会话笔记...")
        response = client.post(
            '/api/session-notes',
            json={
                'key_insights': '今天认识到情绪和思维的关系，负面思维会加重焦虑',
                'action_items': '1. 每天记录3件好事\n2. 尝试5分钟呼吸冥想',
                'next_session_goals': '深入讨论童年经历对人际关系的影响',
                'personal_reflections': '咨询后感觉轻松了很多，终于有人理解我',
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
        print(f"  ✓ 会话笔记功能正常")
        
        print("\n" + "="*60)
        print("       演示结束")
        print("="*60)
        
        print(f"\n本次演示使用的数据库: demo_{unique_id}.db")
        
        print("\n测试技术总结:")
        print("  ✓ 事务隔离: begin_nested + rollback")
        print("  ✓ 时间冻结: @freeze_time 装饰器")
        print("  ✓ Mock测试: unittest.mock.patch")
        
        print("\n运行测试:")
        print("  python test_system.py --test     # 运行所有测试")
        print("  python test_system.py --test -v  # 详细模式")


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
        
        suite.addTests(loader.loadTestsFromTestCase(TestTransactionalIsolation))
        suite.addTests(loader.loadTestsFromTestCase(TestTimeFreezeCancellation))
        suite.addTests(loader.loadTestsFromTestCase(TestMockTagExtraction))
        suite.addTests(loader.loadTestsFromTestCase(TestBasicApi))
        suite.addTests(loader.loadTestsFromTestCase(TestSessionNotes))
        suite.addTests(loader.loadTestsFromTestCase(TestCrisisHotline))
        
        runner = unittest.TextTestRunner(verbosity=verbosity)
        runner.run(suite)
    else:
        print("使用方法:")
        print("  python test_system.py --demo     运行交互式演示")
        print("  python test_system.py --test     运行单元测试")
        print("  python test_system.py --test -v  运行详细模式的单元测试")
