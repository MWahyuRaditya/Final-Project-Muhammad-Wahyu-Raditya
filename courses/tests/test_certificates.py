import json

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Category, Certificate, Course, Enrollment, Lesson, Profile, Progress, Quiz


class CertificateTestCase(TestCase):
    def setUp(self):
        self.instructor_user = User.objects.create_user(username="instructor1", password="pass12345", email="instructor1@example.com")
        self.instructor = Profile.objects.create(user=self.instructor_user, role="instructor")

        self.student_user = User.objects.create_user(username="student1", password="pass12345", email="student1@example.com")
        self.student = Profile.objects.create(user=self.student_user, role="student")

        self.category = Category.objects.create(name="Umum", slug="umum")

    def _login(self, username, password="pass12345"):
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        token = response.json()["access"]
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_certificate_issued_after_all_lessons_completed_no_quiz(self):
        course = Course.objects.create(title="Course A", description="Tanpa quiz", instructor=self.instructor, category=self.category)
        lesson = Lesson.objects.create(course=course, title="Lesson 1", content="isi", order=1)
        enrollment = Enrollment.objects.create(student=self.student, course=course)

        headers = self._login("student1")
        response = self.client.post(
            f"/api/enrollments/{enrollment.id}/progress",
            data=json.dumps({"lesson_id": lesson.id, "is_completed": True}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Certificate.objects.filter(enrollment=enrollment).exists())

    def test_certificate_withheld_until_quiz_passed(self):
        course = Course.objects.create(title="Course B", description="Dengan quiz", instructor=self.instructor, category=self.category)
        lesson = Lesson.objects.create(course=course, title="Lesson 1", content="isi", order=1)
        quiz = Quiz.objects.create(course=course, title="Quiz Wajib", passing_grade=60, max_attempts=3)
        enrollment = Enrollment.objects.create(student=self.student, course=course)

        instructor_headers = self._login("instructor1")
        question_payload = {
            "text": "Soal", "choices": [{"text": "A", "is_correct": True}, {"text": "B", "is_correct": False}],
        }
        self.client.post(
            f"/api/quizzes/{quiz.id}/questions",
            data=json.dumps(question_payload), content_type="application/json", **instructor_headers,
        )
        question_id = quiz.questions.first().id
        correct_choice = quiz.questions.first().choices.get(is_correct=True)

        student_headers = self._login("student1")
        self.client.post(
            f"/api/enrollments/{enrollment.id}/progress",
            data=json.dumps({"lesson_id": lesson.id, "is_completed": True}),
            content_type="application/json", **student_headers,
        )
        self.assertFalse(Certificate.objects.filter(enrollment=enrollment).exists())

        response = self.client.post(
            f"/api/quizzes/{quiz.id}/attempts",
            data=json.dumps({"answers": [{"question_id": question_id, "choice_id": correct_choice.id}]}),
            content_type="application/json", **student_headers,
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Certificate.objects.filter(enrollment=enrollment).exists())

    def test_get_and_verify_certificate_endpoints(self):
        course = Course.objects.create(title="Course C", description="Tanpa quiz", instructor=self.instructor, category=self.category)
        lesson = Lesson.objects.create(course=course, title="Lesson 1", content="isi", order=1)
        enrollment = Enrollment.objects.create(student=self.student, course=course)

        headers = self._login("student1")

        response = self.client.get(f"/api/enrollments/{enrollment.id}/certificate", **headers)
        self.assertEqual(response.status_code, 404)

        self.client.post(
            f"/api/enrollments/{enrollment.id}/progress",
            data=json.dumps({"lesson_id": lesson.id, "is_completed": True}),
            content_type="application/json", **headers,
        )

        response = self.client.get(f"/api/enrollments/{enrollment.id}/certificate", **headers)
        self.assertEqual(response.status_code, 200)
        code = response.json()["code"]

        response = self.client.get(f"/api/certificates/verify/{code}")
        self.assertEqual(response.status_code, 200)

        response = self.client.get("/api/certificates/verify/00000000-0000-0000-0000-000000000000")
        self.assertEqual(response.status_code, 404)