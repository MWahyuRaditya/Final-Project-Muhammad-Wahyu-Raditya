import os
import django
import time
from django.db import connection, reset_queries

# Setup environment Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'lms_project.settings')
django.setup()

from courses.models import Course, Enrollment

def run_unoptimized_demo():
    print("\n=== 1. SKENARIO UNOPTIMIZED (N+1 PROBLEM) ===")
    reset_queries()
    start_time = time.time()
    
    # Query utama hanya mengambil data kursus (1 query)
    courses = Course.objects.all()
    
    for course in courses:
        # Setiap loop memicu query baru ke tabel Profile & User karena data tidak di-JOIN
        instructor_name = course.instructor.user.username
        category_name = course.category.name if course.category else "Uncategorized"
        print(f"Course: {course.title} | Instruktur: {instructor_name} | Kategori: {category_name}")
        
    end_time = time.time()
    query_count = len(connection.queries)
    print(f"Total Query Terdeteksi: {query_count}")
    print(f"Waktu Eksekusi: {end_time - start_time:.4f} detik")

def run_optimized_demo():
    print("\n=== 2. SKENARIO OPTIMIZED (MENGGUNAKAN MANAGER CUSTOM) ===")
    reset_queries()
    start_time = time.time()
    
    # Memanggil model manager yang sudah menerapkan select_related
    courses = Course.objects.for_listing()
    
    for course in courses:
        # Data instructor dan category sudah di-JOIN di query awal
        instructor_name = course.instructor.user.username
        category_name = course.category.name if course.category else "Uncategorized"
        print(f"Course: {course.title} | Instruktur: {instructor_name} | Kategori: {category_name}")
        
    end_time = time.time()
    query_count = len(connection.queries)
    print(f"Total Query Terdeteksi: {query_count}")
    print(f"Waktu Eksekusi: {end_time - start_time:.4f} detik")

if __name__ == "__main__":
    # Jalankan kedua fungsi untuk melihat perbandingan log SQL di terminal
    run_unoptimized_demo()
    print("-" * 50)
    run_optimized_demo()