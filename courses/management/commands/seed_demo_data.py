from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from courses.models import Category, Course, Enrollment, Lesson, Profile


class Command(BaseCommand):
    help = "Membuat/memperbarui data demo: akun admin/instructor/student + category, course, dan lesson contoh."

    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            username="admin_demo",
            defaults={"email": "admin_demo@example.com", "is_staff": True, "is_superuser": True},
        )
        if created:
            admin_user.set_password("Admin12345")
            admin_user.save()
        Profile.objects.get_or_create(user=admin_user, defaults={"role": "admin"})

        instructor_user, created = User.objects.get_or_create(
            username="instructor_demo",
            defaults={"email": "instructor_demo@example.com"},
        )
        if created:
            instructor_user.set_password("Instructor12345")
            instructor_user.save()
        instructor_profile, _ = Profile.objects.get_or_create(user=instructor_user, defaults={"role": "instructor"})

        student_user, created = User.objects.get_or_create(
            username="student_demo",
            defaults={"email": "student_demo@example.com"},
        )
        if created:
            student_user.set_password("Student12345")
            student_user.save()
        student_profile, _ = Profile.objects.get_or_create(user=student_user, defaults={"role": "student"})

        category, _ = Category.objects.get_or_create(
            name="Pemrograman Sisi Server", slug="pemrograman-sisi-server",
        )

        course, _ = Course.objects.get_or_create(
            title="Django Ninja untuk Pemula",
            defaults={
                "description": "Belajar membangun REST API dengan Django Ninja dari nol.",
                "instructor": instructor_profile,
                "category": category,
            },
        )

        lesson_titles = ["Pengenalan Django Ninja", "Membuat Endpoint Pertama", "Autentikasi JWT"]
        for i, title in enumerate(lesson_titles, start=1):
            Lesson.objects.get_or_create(
                course=course, order=i, defaults={"title": title, "content": f"Materi: {title}"},
            )

        Enrollment.objects.get_or_create(student=student_profile, course=course)

        self.stdout.write(self.style.SUCCESS("Demo data berhasil dibuat/diperbarui."))
        self.stdout.write("")
        self.stdout.write("Akun demo:")
        self.stdout.write("  admin      -> username: admin_demo      password: Admin12345")
        self.stdout.write("  instructor -> username: instructor_demo password: Instructor12345")
        self.stdout.write("  student    -> username: student_demo    password: Student12345")