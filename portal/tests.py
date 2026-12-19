from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from campus.models import Department, AcademicYear, Semester, Section, Course
from library.models import Category, Book, Copy, Request as BookRequest


class CampusWorkflowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username="admin", email="admin-test@smartcampus.local",
            password="testpass123", role="Admin",
        )
        self.department = Department.objects.create(name="Computer Science", code="CSE")
        self.course = Course.objects.create(name="BE CSE", department=self.department)
        self.year = AcademicYear.objects.create(name="2026-2027")
        self.semester = Semester.objects.create(name="Semester 1")
        self.section = Section.objects.create(
            course=self.course, year=self.year, semester=self.semester, name="A",
        )
        self.student = User.objects.create_user(
            username="SC001", email="student-test@smartcampus.local",
            password="testpass123", role="Student",
            department=self.department, section=self.section,
        )
        self.librarian = User.objects.create_user(
            username="librarian", email="librarian-test@smartcampus.local",
            password="testpass123", role="Librarian",
        )
        category = Category.objects.create(name="Engineering")
        self.book = Book.objects.create(
            code="BK001", title="Django Systems", isbn="9780000000001",
            author="A. Test", category=category, shelf="A-1",
        )
        Copy.objects.create(book=self.book)

    def test_login_logout_and_role_access(self):
        self.assertTrue(self.client.login(username="admin", password="testpass123"))
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.client.logout()
        self.assertRedirects(self.client.get(reverse("home")), "/login/?next=/")

    def test_student_creation(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("module_add", args=["students"]), {
            "username": "SC002", "first_name": "Test", "last_name": "Student",
            "email": "newstudent@smartcampus.local", "department": self.department.pk,
            "section": self.section.pk, "phone": "", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(get_user_model().objects.filter(username="SC002", role="Student").exists())

    def test_book_search_and_request(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("module_list", args=["books"]), {"q": "Django"})
        self.assertContains(response, "Django Systems")
        self.client.force_login(self.student)
        response = self.client.post(reverse("request_book", args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        request = BookRequest.objects.get(student=self.student, book=self.book)
        self.client.force_login(self.librarian)
        response = self.client.post(reverse("circulate", args=[request.pk, "approve"]))
        self.assertEqual(response.status_code, 302)
        request.refresh_from_db()
        issue = request.issue
        self.assertEqual(request.status, "Issued")
        response = self.client.post(reverse("circulate", args=[issue.pk, "return"]))
        self.assertEqual(response.status_code, 302)
        issue.refresh_from_db()
        self.assertTrue(hasattr(issue, "bookreturn"))

    def test_global_search_and_pagination(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("global_search"), {"q": "Django"})
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("module_list", args=["students"]), {"per_page": "25", "page": "1"})
        self.assertEqual(response.status_code, 200)
