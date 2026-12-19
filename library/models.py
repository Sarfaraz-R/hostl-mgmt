from campus.models import *


class Category(Named):
    pass


class Book(m.Model):
    code = m.CharField("Book ID", unique=True, max_length=40)
    title = m.CharField(max_length=180)
    isbn = m.CharField(unique=True, max_length=20)
    author = m.CharField(max_length=120)
    publisher = m.CharField(max_length=120, blank=True)
    year = m.PositiveSmallIntegerField(null=True, blank=True)
    edition = m.CharField(max_length=25, blank=True)
    category = fk(Category)
    shelf = m.CharField(max_length=40)
    cover = photo()

    def __str__(self):
        return f"{self.title} ({self.code})"

    @property
    def total(self):
        return self.copies.count()

    @property
    def available(self):
        return self.copies.exclude(
            pk__in=Issue.objects.filter(bookreturn__isnull=True).values("copy")
        ).count()


class Copy(m.Model):
    book = m.ForeignKey(Book, related_name="copies", on_delete=m.CASCADE)

    def __str__(self):
        return f"{self.book} #{self.pk}"


class Request(m.Model):
    book = fk(Book)
    student = student()
    date = m.DateField(auto_now_add=True)
    status = m.CharField(max_length=15, default="Pending")

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["book", "student"],
                condition=m.Q(status__in=["Pending", "Issued"]),
                name="one_open_request",
            )
        ]


class Issue(m.Model):
    request = m.OneToOneField(Request, on_delete=m.PROTECT)
    copy = fk(Copy)
    date = m.DateField(default=localdate)
    due = m.DateField()

    @property
    def student(self):
        return self.request.student

    @property
    def status(self):
        return (
            "Returned"
            if hasattr(self, "bookreturn")
            else "Overdue" if self.due < localdate() else "Issued"
        )

    @property
    def days(self):
        return max(
            0,
            (
                (self.bookreturn.date if hasattr(self, "bookreturn") else localdate())
                - self.due
            ).days,
        )


class BookReturn(m.Model):
    issue = m.OneToOneField(Issue, on_delete=m.PROTECT)
    date = m.DateField(default=localdate)

    @property
    def fine(self):
        return getattr(getattr(self, "fee", None), "amount", 0)
