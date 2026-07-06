import json

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Category, Course, Lesson, Profile


class LessonTestCase(TestCase):
    def setUp(self):
        self.instructor_user = User.objects.create_user(username="instructor1", password="pass12345", email="instructor1@example.com")
        self.instructor = Profile.objects.create(user=self.instructor_user, role="instructor")

        self.other_instructor_user = User.objects.create_user(username="instructor2", password="pass12345", email="instructor2@example.com")
        self.other_instructor = Profile.objects.create(user=self.other_instructor_user, role="instructor")

        self.student_user = User.objects.create_user(username="student1", password="pass12345", email="student1@example.com")
        Profile.objects.create(user=self.student_user, role="student")

        self.category = Category.objects.create(name="Umum", slug="umum")
        self.course = Course.objects.create(
            title="Course Test", description="Deskripsi course test",
            instructor=self.instructor, category=self.category,
        )

    def _login(self, username, password="pass12345"):
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        token = response.json()["access"]
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_owner_instructor_can_create_lesson(self):
        headers = self._login("instructor1")
        response = self.client.post(
            f"/api/courses/{self.course.id}/lessons",
            data=json.dumps({"title": "Pengenalan", "content": "Isi materi lesson 1"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["order"], 1)

    def test_other_instructor_cannot_create_lesson(self):
        headers = self._login("instructor2")
        response = self.client.post(
            f"/api/courses/{self.course.id}/lessons",
            data=json.dumps({"title": "Ilegal", "content": "isi"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_create_lesson(self):
        headers = self._login("student1")
        response = self.client.post(
            f"/api/courses/{self.course.id}/lessons",
            data=json.dumps({"title": "Ilegal", "content": "isi"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_can_list_and_view_lesson(self):
        lesson = Lesson.objects.create(course=self.course, title="Lesson 1", content="isi", order=1)

        response = self.client.get(f"/api/courses/{self.course.id}/lessons")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

        response = self.client.get(f"/api/lessons/{lesson.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Lesson 1")

    def test_owner_instructor_can_update_and_delete_lesson(self):
        lesson = Lesson.objects.create(course=self.course, title="Lesson 1", content="isi", order=1)
        headers = self._login("instructor1")

        response = self.client.patch(
            f"/api/lessons/{lesson.id}",
            data=json.dumps({"title": "Lesson 1 (revisi)"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Lesson 1 (revisi)")

        response = self.client.delete(f"/api/lessons/{lesson.id}", **headers)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Lesson.objects.filter(id=lesson.id).exists())

    def test_other_instructor_cannot_update_or_delete_lesson(self):
        lesson = Lesson.objects.create(course=self.course, title="Lesson 1", content="isi", order=1)
        headers = self._login("instructor2")

        response = self.client.patch(
            f"/api/lessons/{lesson.id}",
            data=json.dumps({"title": "Hack"}),
            content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.delete(f"/api/lessons/{lesson.id}", **headers)
        self.assertEqual(response.status_code, 403)