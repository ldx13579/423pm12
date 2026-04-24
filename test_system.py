"""
心理健康预约系统测试脚本
"""
import os
import sys
from datetime import date, time, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
import unittest


class TestMentalHealthSystem(unittest.TestCase):
    """心理健康预约系统测试"""
    
    @classmethod
    def setUpClass(cls):
        """初始化测试环境"""
        from config import Config
        Config.SQLALCHEMY_DATABASE_URI = 'sqlite:///test_mental_health.db'
        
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
        
        import os
        if os.path.exists('test_mental_health.db'):
            os.remove('test_mental_health.db')
    
    def setUp(self):
        """每个测试前的设置"""
        self.test_phone = '13900139001'
        self.headers = {'X-User-Phone': self.test_phone}
    
    def test_01_health_check(self):
        """测试健康检查"""
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
    
    def test_02_get_specialties(self):
        """测试获取专长列表"""
        response = self.client.get('/api/config/specialties')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIsInstance(data['data'], list)
        self.assertGreater(len(data['data']), 0)
    
    def test_03_get_consultation_types(self):
        """测试获取咨询方式"""
        response = self.client.get('/api/config/consultation-types')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('线下面谈', data['data'])
    
    def test_04_get_counselors(self):
        """测试获取咨询师列表"""
        response = self.client.get('/api/counselors')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIsInstance(data['data'], list)
    
    def test_05_get_current_user(self):
        """测试获取当前用户"""
        response = self.client.get('/api/me', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['phone'], self.test_phone)
    
    def test_06_get_questionnaire(self):
        """测试获取问卷"""
        response = self.client.get('/api/questionnaire')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('questions', data['data'])
        self.assertEqual(len(data['data']['questions']), 10)
    
    def test_07_submit_questionnaire(self):
        """测试提交问卷"""
        answers = {str(i): 0 for i in range(1, 11)}
        
        response = self.client.post(
            '/api/questionnaire',
            json={'answers': answers},
            headers=self.headers
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('response', data['data'])
        self.assertIn('recommended_counselors', data['data'])
    
    def test_08_get_recommended_counselors(self):
        """测试获取推荐咨询师"""
        response = self.client.get('/api/recommended', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertTrue(data['data']['has_completed_questionnaire'])


def run_interactive_demo():
    """运行交互式演示"""
    print("\n" + "="*60)
    print("       心理健康预约系统 - 交互式演示")
    print("="*60)
    
    from app import create_app
    app = create_app()
    client = app.test_client()
    
    with app.app_context():
        print("\n【步骤1】用户注册/登录")
        test_phone = '13888888888'
        headers = {'X-User-Phone': test_phone}
        
        response = client.get('/api/me', headers=headers)
        data = response.get_json()
        print(f"  用户手机号: {test_phone}")
        print(f"  用户ID: {data['data']['id']}")
        print(f"  预约额度: {data['data']['appointment_quota']} 次")
        
        print("\n【步骤2】首次预约前强制完成心理自评问卷")
        print("  获取问卷...")
        response = client.get('/api/questionnaire')
        questions = response.get_json()['data']['questions']
        print(f"  共 {len(questions)} 个问题")
        
        print("  提交问卷答案...")
        answers = {
            '1': 1, '2': 2, '3': 1, '4': 0, '5': 1,
            '6': 2, '7': 1, '8': 2, '9': 1, '10': 0
        }
        
        response = client.post(
            '/api/questionnaire',
            json={'answers': answers},
            headers=headers
        )
        data = response.get_json()
        
        if data['success']:
            resp = data['data']['response']
            print(f"  总分: {resp['total_score']}")
            print(f"  严重程度: {resp['severity_level']}")
            print(f"  推荐专长: {', '.join(resp['recommended_specialties'])}")
            
            counselors = data['data']['recommended_counselors']
            print(f"\n  为您推荐 {len(counselors)} 位咨询师:")
            for c in counselors:
                print(f"    - {c['name']} (评分: {c['rating']}/5.0, 专长: {', '.join(c['specialties'])})")
        
        print("\n【步骤3】筛选咨询师（按专长、咨询方式）")
        print("  获取所有专长列表...")
        response = client.get('/api/config/specialties')
        specialties = response.get_json()['data']
        print(f"  专长选项: {', '.join(specialties)}")
        
        print("\n  筛选专长为'焦虑抑郁'的咨询师...")
        response = client.get('/api/counselors?specialty=焦虑抑郁')
        counselors = response.get_json()['data']
        print(f"  找到 {len(counselors)} 位咨询师:")
        for c in counselors:
            print(f"    - {c['name']}")
        
        print("\n【步骤4】查看咨询师可约时段")
        if counselors:
            counselor_id = counselors[0]['id']
            counselor_name = counselors[0]['name']
            print(f"  查看 {counselor_name} 的可约时段...")
            
            response = client.get(f'/api/counselors/{counselor_id}/slots')
            slots = response.get_json()['data']
            print(f"  找到 {len(slots)} 个可约时段:")
            for slot in slots:
                print(f"    - {slot['date']} {slot['start_time']} - {slot['end_time']}")
        
        print("\n【步骤5】锁定预约时段（30分钟锁定）")
        if slots:
            slot_id = slots[0]['id']
            print(f"  锁定时段 ID: {slot_id}...")
            
            response = client.post(
                '/api/appointments/lock',
                json={'slot_id': slot_id},
                headers=headers
            )
            data = response.get_json()
            
            if data['success']:
                appointment = data['data']
                print(f"  锁定成功！预约ID: {appointment['id']}")
                print(f"  锁定过期时间: {appointment['lock_expires_at']}")
                print(f"  提示: {data['message']}")
        
        print("\n【步骤6】确认预约（填写咨询方式和问题描述）")
        if 'appointment' in locals():
            appointment_id = appointment['id']
            print(f"  确认预约 ID: {appointment_id}...")
            
            response = client.post(
                f'/api/appointments/{appointment_id}/confirm',
                json={
                    'consultation_type': '视频咨询',
                    'problem_description': '最近工作压力大，睡眠不好，希望能获得帮助'
                },
                headers=headers
            )
            data = response.get_json()
            
            if data['success']:
                confirmed = data['data']
                print(f"  预约确认成功！")
                print(f"  状态: {confirmed['status']}")
                print(f"  咨询方式: {confirmed['consultation_type']}")
                print(f"  问题描述: {confirmed['problem_description']}")
        
        print("\n【步骤7】查看用户预约列表")
        response = client.get('/api/appointments', headers=headers)
        data = response.get_json()
        if data['success']:
            appointments = data['data']
            print(f"  您共有 {len(appointments)} 个预约:")
            for a in appointments:
                print(f"    - 预约ID: {a['id']}, 状态: {a['status']}, 咨询师: {a['counselor_name']}")
        
        print("\n【步骤8】演示取消预约规则")
        print("  规则说明:")
        print("    - 咨询开始 2小时外 取消: 免费")
        print("    - 咨询开始 2小时内 取消: 扣除1次预约额度")
        
        if appointments:
            appointment_id = appointments[0]['id']
            print(f"\n  取消预约 ID: {appointment_id}...")
            
            response = client.post(
                f'/api/appointments/{appointment_id}/cancel',
                json={'cancel_reason': '临时有事需要改期'},
                headers=headers
            )
            data = response.get_json()
            
            if data['success']:
                cancelled = data['data']
                print(f"  取消成功！")
                print(f"  状态: {cancelled['status']}")
                print(f"  是否免费取消: {'是' if cancelled['is_free_cancellation'] else '否'}")
        
        print("\n【步骤9】咨询后反馈与满意度评分")
        print("  注：需要预约状态为'已完成'才能提交反馈")
        print("  功能说明:")
        print("    - 匿名反馈保护用户隐私")
        print("    - 评分过低（<=3分）自动标记复核")
        print("    - 评分计入咨询师评分系统")
        
        print("\n" + "="*60)
        print("       演示结束")
        print("="*60)
        print("\n系统特性总结:")
        print("  ✓ 按咨询师专长、可约时段、咨询方式筛选")
        print("  ✓ 首次预约强制完成匿名心理自评问卷")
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
    
    args = parser.parse_args()
    
    if args.demo:
        run_interactive_demo()
    elif args.test:
        unittest.main(verbosity=2)
    else:
        print("使用方法:")
        print("  python test_system.py --demo  运行交互式演示")
        print("  python test_system.py --test  运行单元测试")
