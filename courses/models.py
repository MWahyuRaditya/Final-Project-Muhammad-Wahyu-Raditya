import uuid

from django.db import models
from django.contrib.auth.models import User
from django.db.models import Count, Q

# ==========================================
# 1. USER PROFILE & ROLE EXTENSION
# ==========================================
class Profile(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('instructor', 'Instructor'),
        ('student', 'Student'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=15, choices=ROLE_CHOICES, default='student')

    def __str__(self):
        return f"{self.user.username} ({self.role})"


# ==========================================
# 2. CUSTOM QUERYSETS & MANAGERS
# ==========================================
class CourseQuerySet(models.QuerySet):
    def for_listing(self):
        # Mencegah N+1 dengan melakukan JOIN ke tabel instructor (user) dan category
        return self.select_related('instructor__user', 'category').annotate(
            total_lessons=Count('lessons', distinct=True)
        )

class EnrollmentQuerySet(models.QuerySet):
    def for_student_dashboard(self):
        # Mengoptimasi pembacaan data course beserta detail pengajarnya
        return self.select_related('course__instructor__user', 'course__category').prefetch_related(
            'course__lessons',
            'progress_tracks'
        )


# ==========================================
# 3. CORE LMS MODELS
# ==========================================
class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    # Self-referencing Foreign Key untuk hirarki (Parent-Child)
    parent = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='children'
    )

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent else self.name


class Course(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    instructor = models.ForeignKey(Profile, on_delete=models.RESTRICT, limit_choices_to={'role': 'instructor'})
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='courses')
    created_at = models.DateTimeField(auto_now_add=True)
    enrollment_count = models.PositiveIntegerField(default=0)

    objects = CourseQuerySet.as_manager()

    def __str__(self):
        return self.title


class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=200)
    content = models.TextField()
    order = models.PositiveIntegerField(help_text="Urutan materi dalam kursus")

    class Meta:
        # Menjamin pengurutan otomatis berdasarkan field 'order'
        ordering = ['order']

    def __str__(self):
        return f"{self.course.title} - {self.order}. {self.title}"


class Enrollment(models.Model):
    student = models.ForeignKey(Profile, on_delete=models.CASCADE, limit_choices_to={'role': 'student'})
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)

    objects = EnrollmentQuerySet.as_manager()

    class Meta:
        # Unique constraint agar student tidak bisa mendaftar di kelas yang sama dua kali
        unique_together = ('student', 'course')

    def __str__(self):
        return f"{self.student.user.username} -> {self.course.title}"


class Progress(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='progress_tracks')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    is_completed = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('enrollment', 'lesson')
        verbose_name_plural = "Progress"

    def __str__(self):
        return f"{self.enrollment.student.user.username} - {self.lesson.title}: {self.is_completed}"
    
    
# ==========================================
# 4. ASSESSMENT: QUIZ & CERTIFICATE
# ==========================================
class Quiz(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='quizzes')
    title = models.CharField(max_length=200)
    passing_grade = models.PositiveSmallIntegerField(default=60)  # persen 0-100
    max_attempts = models.PositiveSmallIntegerField(default=3)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.course.title} - {self.title}"


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.quiz.title} - Q{self.order}"


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.text


class QuizAttempt(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts')
    student = models.ForeignKey(Profile, on_delete=models.CASCADE, limit_choices_to={'role': 'student'})
    attempt_number = models.PositiveIntegerField()
    score = models.PositiveSmallIntegerField(default=0)  # persen, dibulatkan
    passed = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('quiz', 'student', 'attempt_number')
        ordering = ['-submitted_at']

    def __str__(self):
        return f"{self.student.user.username} - {self.quiz.title} (#{self.attempt_number})"


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_choice = models.ForeignKey(Choice, on_delete=models.SET_NULL, null=True, blank=True)
    is_correct = models.BooleanField(default=False)


class Certificate(models.Model):
    enrollment = models.OneToOneField(Enrollment, on_delete=models.CASCADE, related_name='certificate')
    code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Certificate {self.code} - {self.enrollment}"