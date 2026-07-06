import json

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Category, Course, Enrollment, Profile, Quiz


class QuizTestCase(TestCase):
    def setUp(self):
        self.instructor_user = User.objects.create_user(username="instructor1", password="pass12345", email="instructor1@example.com")
        self.instructor = Profile.objects.create(user=self.instructor_user, role="instructor")

        self.other_instructor_user = User.objects.create_user(username="instructor2", password="pass12345", email="instructor2@example.com")
        self.other_instructor = Profile.objects.create(user=self.other_instructor_user, role="instructor")

        self.student_user = User.objects.create_user(username="student1", password="pass12345", email="student1@example.com")
        self.student = Profile.objects.create(user=self.student_user, role="student")

        self.category = Category.objects.create(name="Umum", slug="umum")
        self.course = Course.objects.create(
            title="Course Test", description="Deskripsi course test",
            instructor=self.instructor, category=self.category,
        )
        self.enrollment = Enrollment.objects.create(student=self.student, course=self.course)

        self.quiz = Quiz.objects.create(course=self.course, title="Quiz 1", passing_grade=60, max_attempts=2)

    def _login(self, username, password="pass12345"):
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        token = response.json()["access"]
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def _add_question(self, headers, correct_index=0):
        payload = {
            "text": "2 + 2 = ?",
            "choices": [
                {"text": "3", "is_correct": correct_index == 0},
                {"text": "4", "is_correct": correct_index == 1},
            ],
        }
        return self.client.post(
            f"/api/quizzes/{self.quiz.id}/questions",
            data=json.dumps(payload), content_type="application/json", **headers,
        )

    def test_owner_instructor_can_create_quiz_and_question(self):
        headers = self._login("instructor1")
        response = self.client.post(
            f"/api/courses/{self.course.id}/quizzes",
            data=json.dumps({"title": "Quiz Baru", "passing_grade": 70, "max_attempts": 3}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 201)

        response = self._add_question(headers, correct_index=1)
        self.assertEqual(response.status_code, 201)

    def test_other_instructor_cannot_create_quiz(self):
        headers = self._login("instructor2")
        response = self.client.post(
            f"/api/courses/{self.course.id}/quizzes",
            data=json.dumps({"title": "Quiz Ilegal"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_create_quiz(self):
        headers = self._login("student1")
        response = self.client.post(
            f"/api/courses/{self.course.id}/quizzes",
            data=json.dumps({"title": "Quiz Ilegal"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_not_enrolled_student_cannot_view_or_submit_quiz(self):
        User.objects.create_user(username="student2", password="pass12345", email="student2@example.com")
        Profile.objects.create(user=User.objects.get(username="student2"), role="student")
        headers = self._login("student2")

        response = self.client.get(f"/api/quizzes/{self.quiz.id}", **headers)
        self.assertEqual(response.status_code, 403)

    def test_submit_attempt_scoring_and_attempt_limit(self):
        instructor_headers = self._login("instructor1")
        self._add_question(instructor_headers, correct_index=1)
        question_id = self.quiz.questions.first().id
        correct_choice = self.quiz.questions.first().choices.get(is_correct=True)
        wrong_choice = self.quiz.questions.first().choices.get(is_correct=False)

        student_headers = self._login("student1")

        # Attempt 1: benar semua -> score 100, passed True
        response = self.client.post(
            f"/api/quizzes/{self.quiz.id}/attempts",
            data=json.dumps({"answers": [{"question_id": question_id, "choice_id": correct_choice.id}]}),
            content_type="application/json", **student_headers,
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["score"], 100)
        self.assertTrue(body["passed"])

        # Attempt 2: salah -> score 0
        response = self.client.post(
            f"/api/quizzes/{self.quiz.id}/attempts",
            data=json.dumps({"answers": [{"question_id": question_id, "choice_id": wrong_choice.id}]}),
            content_type="application/json", **student_headers,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["score"], 0)

        # Attempt 3: sudah melebihi max_attempts (2) -> 422
        response = self.client.post(
            f"/api/quizzes/{self.quiz.id}/attempts",
            data=json.dumps({"answers": [{"question_id": question_id, "choice_id": correct_choice.id}]}),
            content_type="application/json", **student_headers,
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_choice_for_question_is_rejected(self):
        instructor_headers = self._login("instructor1")
        self._add_question(instructor_headers, correct_index=1)
        question_id = self.quiz.questions.first().id
        student_headers = self._login("student1")

        response = self.client.post(
            f"/api/quizzes/{self.quiz.id}/attempts",
            data=json.dumps({"answers": [{"question_id": question_id, "choice_id": 999999}]}),
            content_type="application/json", **student_headers,
        )
        self.assertEqual(response.status_code, 422)