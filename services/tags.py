"""
咨询师评价标签云服务
从评价中提取关键词，生成正面/负面标签云
"""
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from collections import Counter
import re

from models import db, FeedbackTag, FeedbackTagType, Feedback, Counselor
from config import config


class TagService:
    """标签服务类"""
    
    @staticmethod
    def _extract_keywords(text: str, keyword_map: Dict[str, List[str]]) -> List[str]:
        """从文本中提取关键词"""
        if not text:
            return []
        
        text_lower = text.lower()
        found_tags = []
        
        for tag, keywords in keyword_map.items():
            for keyword in keywords:
                if keyword in text_lower:
                    found_tags.append(tag)
                    break
        
        return list(set(found_tags))
    
    @classmethod
    def extract_tags_from_feedback(cls, feedback: Feedback) -> Tuple[List[str], List[str]]:
        """从评价中提取正面和负面标签"""
        if not feedback.comment:
            return [], []
        
        text = feedback.comment
        
        positive_tags = cls._extract_keywords(text, config.POSITIVE_KEYWORDS)
        negative_tags = cls._extract_keywords(text, config.NEGATIVE_KEYWORDS)
        
        if feedback.rating >= 4 and not positive_tags:
            positive_tags.append('满意')
        elif feedback.rating <= 2 and not negative_tags:
            negative_tags.append('不满意')
        
        return positive_tags, negative_tags
    
    @classmethod
    def create_tags_for_feedback(cls, feedback_id: int) -> Tuple[int, Optional[str]]:
        """为评价创建标签"""
        feedback = Feedback.query.get(feedback_id)
        if not feedback:
            return 0, "评价不存在"
        
        existing_tags = FeedbackTag.query.filter_by(feedback_id=feedback_id).all()
        if existing_tags:
            return 0, "该评价已存在标签"
        
        positive_tags, negative_tags = cls.extract_tags_from_feedback(feedback)
        
        created_count = 0
        
        for tag in positive_tags:
            tag_record = FeedbackTag(
                feedback_id=feedback_id,
                counselor_id=feedback.counselor_id,
                tag=tag,
                tag_type=FeedbackTagType.POSITIVE
            )
            db.session.add(tag_record)
            created_count += 1
        
        for tag in negative_tags:
            tag_record = FeedbackTag(
                feedback_id=feedback_id,
                counselor_id=feedback.counselor_id,
                tag=tag,
                tag_type=FeedbackTagType.NEGATIVE
            )
            db.session.add(tag_record)
            created_count += 1
        
        db.session.commit()
        
        return created_count, None
    
    @classmethod
    def get_counselor_tag_cloud(cls, counselor_id: int, months: int = None) -> Dict[str, Any]:
        """获取咨询师的标签云"""
        if months is None:
            months = config.TAG_CLOUD_MONTHS
        
        cutoff_date = datetime.utcnow() - timedelta(days=months * 30)
        
        tags = FeedbackTag.query.filter(
            FeedbackTag.counselor_id == counselor_id,
            FeedbackTag.created_at >= cutoff_date
        ).all()
        
        if not tags:
            return {
                'counselor_id': counselor_id,
                'period_months': months,
                'total_tags': 0,
                'positive_tags': [],
                'negative_tags': [],
                'top_tags': []
            }
        
        positive_counter = Counter()
        negative_counter = Counter()
        
        for tag in tags:
            if tag.tag_type == FeedbackTagType.POSITIVE:
                positive_counter[tag.tag] += 1
            else:
                negative_counter[tag.tag] += 1
        
        min_freq = config.MIN_TAG_FREQUENCY
        
        positive_tags_list = [
            {'tag': tag, 'count': count, 'percentage': 0}
            for tag, count in positive_counter.most_common()
            if count >= min_freq
        ]
        
        negative_tags_list = [
            {'tag': tag, 'count': count, 'percentage': 0}
            for tag, count in negative_counter.most_common()
            if count >= min_freq
        ]
        
        total_positive = sum(t['count'] for t in positive_tags_list)
        total_negative = sum(t['count'] for t in negative_tags_list)
        
        for t in positive_tags_list:
            t['percentage'] = round(t['count'] / total_positive * 100, 1) if total_positive > 0 else 0
        
        for t in negative_tags_list:
            t['percentage'] = round(t['count'] / total_negative * 100, 1) if total_negative > 0 else 0
        
        all_tags = positive_tags_list + negative_tags_list
        all_tags.sort(key=lambda x: x['count'], reverse=True)
        
        return {
            'counselor_id': counselor_id,
            'period_months': months,
            'total_tags': len(tags),
            'positive_count': total_positive,
            'negative_count': total_negative,
            'positive_tags': positive_tags_list,
            'negative_tags': negative_tags_list,
            'top_tags': all_tags[:10]
        }
    
    @classmethod
    def get_all_counselors_tag_summary(cls) -> List[Dict[str, Any]]:
        """获取所有咨询师的标签摘要"""
        counselors = Counselor.query.filter_by(is_active=True).all()
        
        summary = []
        for counselor in counselors:
            tag_cloud = cls.get_counselor_tag_cloud(counselor.id)
            
            top_positive = tag_cloud['positive_tags'][:3] if tag_cloud['positive_tags'] else []
            top_negative = tag_cloud['negative_tags'][:2] if tag_cloud['negative_tags'] else []
            
            summary.append({
                'counselor_id': counselor.id,
                'counselor_name': counselor.name,
                'rating': counselor.rating,
                'total_tags': tag_cloud['total_tags'],
                'top_positive_tags': [t['tag'] for t in top_positive],
                'top_negative_tags': [t['tag'] for t in top_negative],
                'positive_count': tag_cloud['positive_count'],
                'negative_count': tag_cloud['negative_count']
            })
        
        return summary
    
    @classmethod
    def rebuild_tags_for_counselor(cls, counselor_id: int) -> Tuple[int, Optional[str]]:
        """为咨询师重建所有标签"""
        from services.feedbacks import FeedbacksService
        
        feedbacks = Feedback.query.filter_by(
            counselor_id=counselor_id
        ).all()
        
        if not feedbacks:
            return 0, "该咨询师没有评价"
        
        FeedbackTag.query.filter_by(counselor_id=counselor_id).delete()
        db.session.commit()
        
        total_created = 0
        for feedback in feedbacks:
            count, error = cls.create_tags_for_feedback(feedback.id)
            total_created += count
        
        return total_created, None
    
    @classmethod
    def get_tag_trend(cls, counselor_id: int, months: int = 6) -> Dict[str, Any]:
        """获取标签趋势分析"""
        from collections import defaultdict
        
        cutoff_date = datetime.utcnow() - timedelta(days=months * 30)
        
        tags = FeedbackTag.query.filter(
            FeedbackTag.counselor_id == counselor_id,
            FeedbackTag.created_at >= cutoff_date
        ).order_by(FeedbackTag.created_at).all()
        
        if not tags:
            return {
                'counselor_id': counselor_id,
                'period_months': months,
                'trend': 'no_data'
            }
        
        monthly_stats = defaultdict(lambda: {'positive': Counter(), 'negative': Counter()})
        
        for tag in tags:
            month_key = tag.created_at.strftime('%Y-%m')
            if tag.tag_type == FeedbackTagType.POSITIVE:
                monthly_stats[month_key]['positive'][tag.tag] += 1
            else:
                monthly_stats[month_key]['negative'][tag.tag] += 1
        
        sorted_months = sorted(monthly_stats.keys())
        
        positive_ratios = []
        for month in sorted_months:
            stats = monthly_stats[month]
            p_count = sum(stats['positive'].values())
            n_count = sum(stats['negative'].values())
            total = p_count + n_count
            if total > 0:
                positive_ratios.append(p_count / total)
        
        trend = 'stable'
        if len(positive_ratios) >= 2:
            first_half = positive_ratios[:len(positive_ratios)//2]
            second_half = positive_ratios[len(positive_ratios)//2:]
            
            avg_first = sum(first_half) / len(first_half) if first_half else 0
            avg_second = sum(second_half) / len(second_half) if second_half else 0
            
            if avg_second - avg_first > 0.15:
                trend = 'improving'
            elif avg_second - avg_first < -0.15:
                trend = 'declining'
        
        return {
            'counselor_id': counselor_id,
            'period_months': months,
            'trend': trend,
            'monthly_data': [
                {
                    'month': month,
                    'positive_tags': dict(monthly_stats[month]['positive']),
                    'negative_tags': dict(monthly_stats[month]['negative']),
                    'positive_ratio': round(
                        sum(monthly_stats[month]['positive'].values()) / 
                        (sum(monthly_stats[month]['positive'].values()) + 
                         sum(monthly_stats[month]['negative'].values()) or 1) * 100,
                        1
                    )
                }
                for month in sorted_months
            ]
        }
