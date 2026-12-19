from campus.models import *


class Classroom(Named):
    pass


class Subject(m.Model):
    name = m.CharField(max_length=100)
    section = fk(Section)
    faculty = fk(User, limit_choices_to={"role": "Faculty"})

    class Meta:
        unique_together = ("section", "name")

    def __str__(self):
        return f"{self.name} · {self.section}"


class Timetable(m.Model):
    subject = fk(Subject)
    room = fk(Classroom)
    day = m.CharField(
        max_length=10,
        choices=choices("Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"),
    )
    start = m.TimeField()
    end = m.TimeField()

    def clean(self):
        if self.start and self.end and self.subject_id:
            if self.start >= self.end:
                raise ValidationError("Check class times.")
            if (
                Timetable.objects.exclude(pk=self.pk)
                .filter(day=self.day, start__lt=self.end, end__gt=self.start)
                .filter(
                    m.Q(room_id=self.room_id)
                    | m.Q(subject__section=self.subject.section)
                    | m.Q(subject__faculty=self.subject.faculty)
                )
                .exists()
            ):
                raise ValidationError("Room, faculty or class already scheduled.")


class Attendance(m.Model):
    subject = fk(Subject)
    student = student()
    date = m.DateField(default=localdate)
    session = m.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    present = m.BooleanField(default=True)

    class Meta:
        unique_together = ("subject", "student", "date", "session")


class Exam(m.Model):
    name = m.CharField(max_length=100)
    subject = fk(Subject)
    date = m.DateField()
    published = m.BooleanField(default=False)

    class Meta:
        unique_together = ("subject", "name")

    def __str__(self):
        return f"{self.name} · {self.subject}"


class Mark(m.Model):
    exam = fk(Exam)
    student = student()
    internal = m.PositiveSmallIntegerField(validators=[MaxValueValidator(40)])
    external = m.PositiveSmallIntegerField(validators=[MaxValueValidator(60)])

    class Meta:
        unique_together = ("exam", "student")

    @property
    def total(self):
        return self.internal + self.external

    @property
    def grade(self):
        return max((v, k) for k, v in policy().grades.items() if self.total >= v)[1]


class Material(m.Model):
    subject = fk(Subject)
    title = m.CharField(max_length=150)
    file = document()

    def __str__(self):
        return self.title


class Assignment(m.Model):
    subject = fk(Subject)
    title = m.CharField(max_length=150)
    instructions = m.TextField()
    deadline = m.DateTimeField()
    file = document()

    def __str__(self):
        return f"{self.title} · {self.subject}"


class Submission(m.Model):
    student = student()
    assignment = fk(Assignment)
    file = document()
    submitted = m.DateTimeField(auto_now=True)
    score = m.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    feedback = m.TextField(blank=True)

    class Meta:
        unique_together = ("student", "assignment")
