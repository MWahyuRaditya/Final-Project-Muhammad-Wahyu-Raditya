from datetime import datetime

from django.conf import settings
from pymongo import MongoClient

_client = MongoClient(settings.MONGO_URI)
_db = _client[settings.MONGO_DB_NAME]

activity_logs = _db["activity_logs"]
learning_analytics = _db["learning_analytics"]
activity_logs.create_index([("user_id", 1), ("timestamp", -1)])
activity_logs.create_index("timestamp", expireAfterSeconds=60 * 60 * 24 * 90)

def log_activity(user_id: int, action: str, course_id: int = None, metadata: dict = None):
    """Mencatat satu event aktivitas ke collection activity_logs."""
    activity_logs.insert_one({
        "user_id": user_id,
        "course_id": course_id,
        "action": action,
        "metadata": metadata or {},
        "timestamp": datetime.utcnow(),
    })


def get_popular_courses(limit: int = 5):
    """Aggregation: course dengan jumlah 'view_course' terbanyak."""
    pipeline = [
        {"$match": {"action": "view_course"}},
        {"$group": {"_id": "$course_id", "total_views": {"$sum": 1}}},
        {"$sort": {"total_views": -1}},
        {"$limit": limit},
    ]
    return list(activity_logs.aggregate(pipeline))


def get_user_activity_summary(user_id: int):
    """Aggregation: ringkasan jumlah aktivitas per jenis action untuk satu user."""
    pipeline = [
        {"$match": {"user_id": user_id}},
        {"$group": {"_id": "$action", "count": {"$sum": 1}}},
    ]
    return list(activity_logs.aggregate(pipeline))

def update_learning_analytics(user_id: int, course_id: int, lessons_completed: int, total_lessons: int):
    """Upsert ringkasan progres belajar user pada suatu course ke collection learning_analytics."""
    completion_percentage = (lessons_completed / total_lessons * 100) if total_lessons else 0
    learning_analytics.update_one(
        {"user_id": user_id, "course_id": course_id},
        {
            "$set": {
                "lessons_completed": lessons_completed,
                "total_lessons": total_lessons,
                "completion_percentage": completion_percentage,
                "last_activity": datetime.utcnow(),
            }
        },
        upsert=True,
    )


def get_course_completion_report(course_id: int):
    """Aggregation: rata-rata completion percentage semua student pada satu course."""
    pipeline = [
        {"$match": {"course_id": course_id}},
        {"$group": {
            "_id": "$course_id",
            "avg_completion": {"$avg": "$completion_percentage"},
            "total_students": {"$sum": 1},
        }},
    ]
    return list(learning_analytics.aggregate(pipeline))