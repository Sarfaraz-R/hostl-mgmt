from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from portal.access import *
from django.utils.crypto import get_random_string


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        if not settings.DEBUG or User.objects.exists():
            raise CommandError("Requires DEBUG and an empty user directory.")
        password = "SmartCampus123!"
        now = timezone.now()
        today = localdate()

        def person(role, name, index=0, **kw):
            key = role.lower() + (str(index) if index else "")
            if role == "Admin":
                email = "admin@smartcampus.local"
            elif role == "Faculty" and index == 0:
                email = "faculty@smartcampus.local"
            elif role == "Student" and index == 0:
                email = "student@smartcampus.local"
            elif role == "Librarian":
                email = "librarian@smartcampus.local"
            else:
                email = key + "@smartcampus.local"
            user = User(
                username=(
                    ("SC24CS%03d" % (index + 1))
                    if role == "Student"
                    else "FAC%03d" % (index + 1) if role == "Faculty" else key
                ),
                email=email,
                role=role,
                first_name=name.split()[0],
                last_name=name.split()[1],
                **kw,
            )
            if index:
                user.set_unusable_password()
            else:
                user.set_password(password)
            user.save()
            return user

        admin = person("Admin", "Aditi Rao")
        lib = person("Librarian", "Neha Joshi")
        year = AcademicYear.objects.create(name=f"{today.year}–{today.year+1}")
        sem = Semester.objects.create(name="Semester 3")
        people = []
        for i, (code, name) in enumerate(
            zip(
                ["CSE", "AIML", "ISE", "ECE", "ME", "CE"],
                [
                    "Computer Science and Engineering",
                    "Artificial Intelligence and Machine Learning",
                    "Information Science",
                    "Electronics and Communication",
                    "Mechanical Engineering",
                    "Civil Engineering",
                ],
            )
        ):
            d = Department.objects.create(name=name, code=code)
            f = person(
                "Faculty",
                [
                    "Arjun Menon",
                    "Sunita Shah",
                    "Faisal Ali",
                    "Maya Iyer",
                    "Sanjay Kumar",
                    "Kiran Roy",
                ][i],
                i,
                department=d,
            )
            d.head = f
            d.save()
            s = Section.objects.create(
                course=Course.objects.create(name="BE " + code, department=d),
                year=year,
                semester=sem,
                name="A",
            )
            room = Classroom.objects.create(name="Block A " + str(201 + i))
            sub = Subject.objects.create(
                name=[
                    "Data Structures",
                    "Neural Networks",
                    "Databases",
                    "Signals",
                    "Thermodynamics",
                    "Surveying",
                ][i],
                section=s,
                faculty=f,
            )
            Timetable.objects.create(
                subject=sub,
                room=room,
                day=today.strftime("%A"),
                start="09:00",
                end="10:00",
            )
            exam = Exam.objects.create(
                subject=sub,
                name="Midterm",
                date=today - timedelta(days=10),
                published=True,
            )
            Exam.objects.create(
                subject=sub, name="Final", date=today + timedelta(days=28)
            )
            Assignment.objects.create(
                subject=sub,
                title="Lab report",
                instructions="Submit a PDF with your observations and analysis.",
                deadline=now + timedelta(days=6),
            )
            for j in range(8 - i):
                n = len(people)
                student = person(
                    "Student",
                    [
                        "Riya",
                        "Aarav",
                        "Ananya",
                        "Kabir",
                        "Ishaan",
                        "Zoya",
                        "Meera",
                        "Rohan",
                    ][j]
                    + " "
                    + ["Sharma", "Patel", "Khan", "Das", "Nair", "Gupta"][i],
                    n,
                    department=d,
                    section=s,
                    date_joined=now - timedelta(days=n % 6 * 30),
                )
                people.append(student)
                for x in range(10):
                    Attendance.objects.create(
                        student=student,
                        subject=sub,
                        date=today - timedelta(days=x + 1),
                        present=(n + x) % 7 != 0 and (j != 2 or x > 2),
                    )
                Mark.objects.create(
                    student=student, exam=exam, internal=32 - j, external=55 - j
                )
                fee = Fee.objects.create(
                    student=student,
                    semester=sem,
                    kind="Tuition",
                    amount=55000,
                    due=today + timedelta(days=12 - n),
                )
                Payment.objects.create(
                    fee=fee,
                    amount=[35000, 55000, 40000][n % 3],
                    recorded_by=admin,
                    reference=f"SC-{1000+n}",
                    date=today - timedelta(days=n * 5),
                )
        cats = [
            Category.objects.create(name=name)
            for name in "Computer Science|Artificial Intelligence|Machine Learning|Mathematics|Physics|Chemistry|Electronics|Engineering|Literature|General Knowledge|Reference Books".split(
                "|"
            )
        ]
        for i, (title, author, isbn, cat) in enumerate(
            [
                (
                    "Introduction to Algorithms",
                    "Thomas H. Cormen et al.",
                    "9780262046305",
                    0,
                ),
                ("Clean Code", "Robert C. Martin", "9780132350884", 0),
                ("Deep Learning", "Ian Goodfellow et al.", "9780262035613", 2),
                ("The Great Gatsby", "F. Scott Fitzgerald", "9780743273565", 8),
                ("The Art of Electronics", "Paul Horowitz", "9780521809269", 6),
                ("Linear Algebra Done Right", "Sheldon Axler", "9783319110790", 3),
            ]
        ):
            book = Book.objects.create(
                title=title,
                author=author,
                isbn=isbn,
                category=cats[cat],
                shelf=f"B-{i+1}",
                code=f"BK-{101+i}",
            )
            copies = [Copy.objects.create(book=book) for _ in range(4)]
            if i < 4:
                student = people[i if i != 3 else 0]
                request = Request.objects.create(
                    student=student, book=book, status="Pending" if i == 3 else "Issued"
                )
                if i != 3:
                    Issue.objects.create(
                        request=request,
                        copy=copies[0],
                        date=today - timedelta(days=7 + i * 10),
                        due=today + timedelta(days=7 - i * 10),
                    )
        Leave.objects.create(
            student=people[0],
            kind="Personal",
            start=today,
            end=today,
            reason="Family event",
        )
        for i, title in enumerate(
            ["Robotics workshop", "Campus open day", "Research seminar"]
        ):
            Event.objects.create(
                title=title,
                date=today + timedelta(days=2 + i * 3),
                venue="Auditorium",
                kind=["Workshop", "Event", "Seminar"][i],
            )
        Announcement.objects.create(
            title="Exam registration",
            kind="Exam",
            message="Confirm your registered subjects before the end of this week.",
            author=admin,
        )
        Announcement.objects.create(
            title="Extended library hours",
            kind="Announcement",
            message="The reading room is open until 8 PM on weekdays.",
            author=admin,
        )
        policy()
        self.stdout.write(
            "Development password for the four demo accounts: " + password
        )
