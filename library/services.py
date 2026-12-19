from datetime import timedelta
from django.db import transaction
from finance.models import Fee
from .models import *


@transaction.atomic
def circulate(user, obj, action):
    today = localdate()
    rules = policy()
    if action == "request":
        if not obj.available:
            raise ValidationError("All copies are on loan.")
        Request.objects.create(student=user, book=obj)
    elif action in ["approve", "cancel", "reject"]:
        if obj.status != "Pending":
            raise ValidationError("Request already processed.")
        if action == "approve":
            book = Book.objects.select_for_update().get(pk=obj.book_id)
            copy = book.copies.exclude(
                pk__in=Issue.objects.filter(bookreturn__isnull=True).values("copy")
            ).first()
            if not copy or not obj.student.is_active:
                raise ValidationError("No available copy or inactive member.")
            Issue.objects.create(
                request=obj, copy=copy, due=today + timedelta(days=rules.loan_days)
            )
        obj.status = {"approve": "Issued", "cancel": "Cancelled", "reject": "Rejected"}[
            action
        ]
        obj.save()
    elif action == "return":
        record = BookReturn.objects.create(issue=obj)
        obj.request.status = "Returned"
        obj.request.save()
        if obj.days * rules.daily_fine:
            Fee.objects.create(
                student=obj.student,
                semester=obj.student.section.semester,
                kind="Library fine",
                amount=obj.days * rules.daily_fine,
                due=today,
                source=record,
            )
