from academics.models import *
from library.models import *
from finance.models import *
from django.core.exceptions import PermissionDenied
from dataclasses import dataclass


@dataclass
class Page:
    model: type
    title: str
    icon: str
    roles: str
    columns: str
    fields: str = ""
    writers: str = "A"
    group: str = "Academics"


pages = {}


def add(
    key, model, title, icon, roles, columns, fields="", writers="A", group="Academics"
):
    pages[key] = Page(model, title, icon, roles, columns, fields, writers, group)


add(
    "students",
    User,
    "Students",
    "graduation-cap",
    "A",
    "photo username first_name last_name email department section phone is_active date_joined",
    "username first_name last_name email department section phone photo is_active",
    group="Directory",
)
add(
    "faculty",
    User,
    "Faculty",
    "users",
    "A",
    "photo username first_name last_name email department phone is_active",
    "username first_name last_name email department phone photo is_active",
    group="Directory",
)
add(
    "librarians",
    User,
    "Librarians",
    "book-user",
    "A",
    "photo username first_name last_name email phone is_active",
    "username first_name last_name email phone photo is_active",
    group="Directory",
)
add(
    "departments",
    Department,
    "Departments",
    "building-2",
    "A",
    "code name head",
    "code name head",
    group="Directory",
)
for key, model, title, icon, cols in [
    ("courses", Course, "Courses", "layers", "name department"),
    ("years", AcademicYear, "Academic years", "calendar", "name"),
    ("semesters", Semester, "Semesters", "list", "name"),
    ("sections", Section, "Sections", "group", "name course semester year"),
    ("rooms", Classroom, "Classrooms", "door-open", "name"),
]:
    add(key, model, title, icon, "A", cols, cols)
add(
    "subjects",
    Subject,
    "Subjects",
    "book-open",
    "AFS",
    "name section faculty",
    "name section faculty",
)
add(
    "timetable",
    Timetable,
    "Timetable",
    "calendar-days",
    "AFS",
    "day start end subject subject.faculty room",
    "subject room day start end",
)
add(
    "attendance",
    Attendance,
    "Attendance",
    "clipboard-check",
    "AFS",
    "date subject student session present subject.section.semester",
)
add(
    "exams",
    Exam,
    "Examinations",
    "calendar-check",
    "AFS",
    "name subject date published",
    "name subject date",
)
add(
    "marks",
    Mark,
    "Results",
    "award",
    "AFS",
    "exam student internal external total grade exam.subject.section.semester",
    "exam student internal external",
    "AF",
)
add(
    "assignments",
    Assignment,
    "Assignments",
    "notebook",
    "AFS",
    "title subject deadline instructions file",
    "subject title instructions deadline file",
    "AF",
)
add(
    "submissions",
    Submission,
    "Submissions",
    "file-check",
    "AFS",
    "assignment student file submitted score feedback",
    "assignment file",
    "S",
)
add(
    "materials",
    Material,
    "Study materials",
    "folder",
    "AFS",
    "title subject file",
    "subject title file",
    "AF",
)


def lib(*args):
    add(*args, group="Library")


lib(
    "books",
    Book,
    "Book catalog",
    "book-marked",
    "ALS",
    "cover code title author category available total shelf isbn publisher year edition",
    "code title author category isbn publisher year edition shelf cover",
    "AL",
)
lib("categories", Category, "Categories", "tags", "AL", "name", "name", "AL")
lib("requests", Request, "Book requests", "inbox", "ALS", "book student date status")
lib(
    "issues",
    Issue,
    "Borrowing history",
    "library",
    "ALS",
    "copy student date due days status",
)
lib(
    "returns",
    BookReturn,
    "Returns",
    "undo-2",
    "ALS",
    "issue.copy issue.student date fine",
)
add(
    "fees",
    Fee,
    "Fees & fines",
    "wallet",
    "ALS",
    "id student semester kind amount paid balance due status",
    "student semester kind amount due",
    group="Finance",
)
add(
    "payments",
    Payment,
    "Payments",
    "receipt",
    "ALS",
    "reference fee amount date recorded_by",
    group="Finance",
)
add(
    "notices",
    Announcement,
    "Notice board",
    "megaphone",
    "AFSL",
    "title kind date message department section author",
    "title kind message department section",
    "AF",
    "Campus",
)
add(
    "events",
    Event,
    "Events",
    "calendar",
    "AFSL",
    "date title kind venue",
    "title kind date venue",
    group="Campus",
)
add(
    "leave",
    Leave,
    "Leave requests",
    "calendar-off",
    "AFS",
    "student kind start end reason file status remarks",
    "kind start end reason file",
    "S",
    "Campus",
)
add(
    "policy",
    Policy,
    "Campus policy",
    "settings",
    "AL",
    "loan_days daily_fine",
    "loan_days daily_fine",
    "AL",
    "System",
)
add(
    "audit",
    Audit,
    "Audit log",
    "history",
    "A",
    "timestamp actor action",
    group="System",
)
add(
    "profile",
    User,
    "My profile",
    "circle-user",
    "AFSL",
    "photo username first_name last_name email department section phone",
    "phone photo",
    "AFSL",
    "Account",
)


def role(u):
    return "A" if u.is_superuser else u.role[0]


def subjects(u):
    q = Subject.objects.all()
    return (
        q
        if role(u) == "A"
        else (
            q.filter(faculty=u)
            if role(u) == "F"
            else q.filter(section=u.section) if role(u) == "S" else q.none()
        )
    )


def scope(u, key):
    r = role(u)
    if key not in pages or r not in pages[key].roles:
        raise PermissionDenied
    q = pages[key].model.objects.order_by("-pk")
    if key == "profile":
        return q.filter(pk=u.pk)
    if key in ("students", "faculty", "librarians"):
        return q.filter(
            role={
                "students": "Student",
                "faculty": "Faculty",
                "librarians": "Librarian",
            }[key],
            is_superuser=False,
        )
    if key == "policy":
        return q.filter(pk=policy().pk)
    if r == "A":
        return q
    sub = subjects(u)
    sections = sub.values("section")
    if key == "notices":
        q = q.filter(
            m.Q(department=None) | m.Q(department=u.department) | m.Q(author=u)
        )
        return q.filter(
            m.Q(section=None)
            | m.Q(section_id=u.section_id)
            | m.Q(section__in=sections)
            | m.Q(author=u)
        )
    if r == "L":
        if key == "fees":
            return q.filter(source__isnull=False)
        if key == "payments":
            return q.filter(fee__source__isnull=False)
        return q
    if key == "subjects":
        return sub
    if key in ["materials", "assignments", "exams", "timetable"]:
        return q.filter(subject__in=sub)
    if r == "F":
        if key == "leave":
            return q.filter(student__section__in=sections)
        if key == "marks":
            return q.filter(exam__subject__in=sub)
        if key == "submissions":
            return q.filter(assignment__subject__in=sub)
        if key == "attendance":
            return q.filter(subject__in=sub)
    if r == "S":
        if key == "marks":
            return q.filter(student=u, exam__published=True)
        if key in ["leave", "attendance", "requests", "fees", "submissions"]:
            return q.filter(student=u)
        if key == "payments":
            return q.filter(fee__student=u)
        if key == "issues":
            return q.filter(request__student=u)
        if key == "returns":
            return q.filter(issue__request__student=u)
    return q


def value(obj, path):
    for part in path.split("."):
        obj = getattr(obj, part, None)
    return obj
