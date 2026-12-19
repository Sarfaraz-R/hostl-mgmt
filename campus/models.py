from django.db import models as m
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
    FileExtensionValidator,
)
from django.utils.timezone import localdate
import uuid


def choices(s):
    return [(v, v) for v in s.split("|")]


def fk(model, optional=False, **kw):
    return m.ForeignKey(
        model,
        on_delete=m.PROTECT,
        null=optional,
        blank=optional,
        related_name="+",
        **kw,
    )


def upload(instance, name):
    return uuid.uuid4().hex + "." + name.split(".")[-1].lower()


def size(file):
    if file.size > 10485760:
        raise ValidationError("Maximum size is 10 MB.")


def document():
    return m.FileField(
        upload_to=upload,
        blank=True,
        validators=[
            size,
            FileExtensionValidator(
                ["pdf", "docx", "pptx", "txt", "png", "jpg", "jpeg"]
            ),
        ],
    )


def photo():
    return m.ImageField(
        upload_to=upload,
        blank=True,
        validators=[size, FileExtensionValidator(["png", "jpg", "jpeg", "webp"])],
    )


class Named(m.Model):
    name = m.CharField(max_length=120, unique=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name


class Department(Named):
    code = m.CharField(max_length=12, unique=True)
    head = fk("User", True, limit_choices_to={"role": "Faculty"})

    def clean(self):
        if self.head_id and self.head.department_id != self.pk:
            raise ValidationError("Choose faculty from this department.")

    def __str__(self):
        return self.code


class Course(Named):
    department = fk(Department)


class AcademicYear(Named):
    pass


class Semester(Named):
    pass


class Section(m.Model):
    course = fk(Course)
    year = fk(AcademicYear)
    semester = fk(Semester)
    name = m.CharField(max_length=16)

    class Meta:
        unique_together = ("course", "year", "semester", "name")

    def __str__(self):
        return f"{self.course} · {self.semester} {self.name} · {self.year}"


class User(AbstractUser):
    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = "Admin"
        self.email = self.email.lower()
        super().save(*args, **kwargs)

    role = m.CharField(
        max_length=16,
        choices=choices("Admin|Faculty|Student|Librarian"),
        default="Student",
    )
    email = m.EmailField(unique=True)
    department = fk(Department, True)
    section = fk(Section, True)
    photo = photo()
    phone = m.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.get_full_name()} ({self.username})"

    def clean(self):
        super().clean()
        self.email = self.email.lower()
        if "@" in self.username:
            raise ValidationError("Use an ID without @.")
        if self.role in ("Student", "Faculty") and not self.department_id:
            raise ValidationError("Department required.")
        if self.role == "Student" and (
            not self.section_id
            or self.section.course.department_id != self.department_id
        ):
            raise ValidationError("Select a section in this department.")
        if self.role != "Student" and self.section_id:
            raise ValidationError("Only students have sections.")
        if (
            self.pk
            and Department.objects.filter(head=self)
            .exclude(pk=self.department_id)
            .exists()
        ):
            raise ValidationError("Reassign department head first.")


def student():
    return fk(User, limit_choices_to={"role": "Student"})


class Policy(m.Model):
    loan_days = m.PositiveSmallIntegerField(
        default=14, validators=[MinValueValidator(1)]
    )
    daily_fine = m.PositiveIntegerField(default=2)
    minimum_attendance = m.PositiveSmallIntegerField(
        default=75, validators=[MaxValueValidator(100)]
    )
    grades = m.JSONField(
        default=dict, help_text="Grade to minimum percentage, including 0"
    )

    def clean(self):
        if (
            not isinstance(self.grades, dict)
            or any(type(v) != int or not 0 <= v <= 100 for v in self.grades.values())
            or 0 not in self.grades.values()
        ):
            raise ValidationError(
                "Enter grade thresholds from 0 to 100 including zero."
            )

    def __str__(self):
        return "Campus policy"


def policy():
    return Policy.objects.get_or_create(
        pk=1,
        defaults={"grades": {"A+": 90, "A": 80, "B": 70, "C": 60, "D": 40, "F": 0}},
    )[0]


class Announcement(m.Model):
    title = m.CharField(max_length=150)
    kind = m.CharField(
        max_length=30, choices=choices("Announcement|Holiday|Exam|Event|Circular")
    )
    message = m.TextField()
    section = fk(Section, True)
    department = fk(Department, True)
    author = fk(User)
    date = m.DateField(auto_now_add=True)
    readers = m.ManyToManyField(User, blank=True)

    def __str__(self):
        return self.title


class Event(m.Model):
    title = m.CharField(max_length=150)
    kind = m.CharField(
        max_length=30, choices=choices("Holiday|Workshop|Seminar|Event|Academic")
    )
    date = m.DateField()
    venue = m.CharField(max_length=120, blank=True)

    def __str__(self):
        return self.title


class Leave(m.Model):
    student = student()
    kind = m.CharField(
        max_length=30, choices=choices("Medical|Personal|Academic|Other")
    )
    start = m.DateField()
    end = m.DateField()
    reason = m.TextField()
    file = document()
    status = m.CharField(
        default="Pending", choices=choices("Pending|Approved|Rejected"), max_length=15
    )
    remarks = m.TextField(blank=True)

    def clean(self):
        if self.start and self.end and self.end < self.start:
            raise ValidationError("Check leave dates.")


class Audit(m.Model):
    actor = fk(User)
    action = m.CharField(max_length=200)
    timestamp = m.DateTimeField(auto_now_add=True)
