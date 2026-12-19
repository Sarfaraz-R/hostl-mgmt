from campus.models import *


def money():
    return m.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)]
    )


class Fee(m.Model):
    student = student()
    semester = fk(Semester)
    kind = m.CharField(
        max_length=30, choices=choices("Tuition|Examination|Other|Library fine")
    )
    amount = money()
    due = m.DateField()
    source = m.OneToOneField(
        "library.BookReturn", on_delete=m.PROTECT, null=True, blank=True
    )

    @property
    def paid(self):
        if hasattr(self, "collected"):
            return self.collected or 0
        return self.payment_set.aggregate(s=m.Sum("amount"))["s"] or 0

    @property
    def balance(self):
        return self.amount - self.paid

    @property
    def status(self):
        return (
            "Paid"
            if not self.balance
            else (
                "Overdue"
                if self.due < localdate()
                else "Partially Paid" if self.paid else "Pending"
            )
        )

    def __str__(self):
        return f"{self.kind} #{self.pk} · {self.student}"


class Payment(m.Model):
    fee = m.ForeignKey(Fee, on_delete=m.PROTECT)
    amount = money()
    reference = m.CharField(
        max_length=80, unique=True, help_text="Unique cash receipt or bank reference"
    )
    date = m.DateField(default=localdate)
    recorded_by = fk(User)
