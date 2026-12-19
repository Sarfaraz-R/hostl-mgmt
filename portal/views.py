import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.core.paginator import Paginator
from django.forms import modelform_factory
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate

from academics.models import Attendance, Exam, Mark, Subject, Assignment, Material, Submission, Timetable
from campus.models import Announcement, Audit, Department, Event, Leave, Policy, User, policy
from finance.models import Fee, Payment
from library.models import Book, Copy, Request as BookRequest, Issue, BookReturn
from library.services import circulate as circulate_transaction
from .access import pages, role, scope, subjects, value


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                identifier = matched.username
        user = authenticate(request, username=identifier, password=password)
        if user:
            login(request, user)
            return redirect("home")
        messages.error(request, "Invalid username/email or password.")
    return render(request, "accounts/login.html")


@login_required
def home(request):
    r = role(request.user)
    if r == "A":
        students = User.objects.filter(role="Student", is_active=True).count()
        faculty = User.objects.filter(role="Faculty", is_active=True).count()
        attendance_rows = Attendance.objects.values("present").annotate(count=Count("id"))
        attendance_pct = 0
        total_attendance = sum(x["count"] for x in attendance_rows)
        if total_attendance:
            present = next((x["count"] for x in attendance_rows if x["present"]), 0)
            attendance_pct = round(present * 100 / total_attendance)
        stats = [
            ("Total Students", students, "graduation-cap", "students"),
            ("Total Faculty", faculty, "users", "faculty"),
            ("Fee Collection", Payment.objects.aggregate(total=Sum("amount"))["total"] or 0, "wallet", "payments"),
            ("Average Attendance", f"{attendance_pct}%", "clipboard-check", "attendance"),
        ]
        context = {
            "stats": stats,
            "attendance_pct": attendance_pct,
            "departments": Department.objects.all(),
            "announcements": Announcement.objects.order_by("-pk")[:5],
            "events": Event.objects.filter(date__gte=localdate()).order_by("date")[:5],
            "recent_payments": Payment.objects.select_related("fee__student").order_by("-date", "-pk")[:6],
            "pending_requests": BookRequest.objects.filter(status="Pending").select_related("book", "student").order_by("-pk")[:6],
            "pending_leaves": Leave.objects.filter(status="Pending").select_related("student").order_by("-pk")[:6],
            "overdue_issues": Issue.objects.filter(bookreturn__isnull=True, due__lt=localdate()).select_related("copy__book", "request__student").order_by("due")[:6],
            "page_title": "Admin Dashboard",
        }
        template = "dashboard.html"
    elif r == "F":
        assigned = subjects(request.user)
        leave_qs = Leave.objects.filter(status="Pending", student__section__in=assigned.values("section"))
        today_name = localdate().strftime("%A")
        schedule = Timetable.objects.filter(subject__in=assigned, day=today_name).select_related("subject", "room").order_by("start")
        stats = [
            ("Assigned Subjects", assigned.count(), "book-open", "subjects"),
            ("Today's Classes", Timetable.objects.filter(subject__in=assigned).count(), "calendar-days", "timetable"),
            ("Pending Assignments", Assignment.objects.filter(subject__in=assigned).count(), "notebook", "assignments"),
            ("Leave Requests", leave_qs.count(), "calendar-off", "leave"),
        ]
        context = {"stats": stats, "subjects": assigned, "schedule": schedule, "announcements": Announcement.objects.order_by("-pk")[:5], "page_title": "Faculty Dashboard"}
        template = "dashboard.html"
    elif r == "L":
        overdue = Issue.objects.filter(bookreturn__isnull=True, due__lt=localdate()).count()
        stats = [
            ("Book Titles", Book.objects.count(), "book-marked", "books"),
            ("Total Copies", Copy.objects.count(), "layers", "books"),
            ("Available Copies", Copy.objects.exclude(issue__bookreturn__isnull=True).count(), "circle-check", "books"),
            ("Issued Books", Issue.objects.filter(bookreturn__isnull=True).count(), "library", "issues"),
            ("Overdue Books", overdue, "clock-alert", "issues"),
            ("Registered Members", User.objects.filter(role="Student", is_active=True).count(), "users", "students"),
            ("Pending Requests", BookRequest.objects.filter(status="Pending").count(), "inbox", "requests"),
            ("Fine Collection", Fee.objects.filter(kind="Library fine").aggregate(total=Sum("payment__amount"))["total"] or 0, "receipt", "payments"),
        ]
        context = {"stats": stats, "pending": BookRequest.objects.filter(status="Pending").select_related("book", "student")[:8], "page_title": "Librarian Dashboard"}
        template = "dashboard.html"
    else:
        u = request.user
        attended = Attendance.objects.filter(student=u)
        total = attended.count()
        present = attended.filter(present=True).count()
        pct = round(present * 100 / total) if total else 0
        borrowed = Issue.objects.filter(request__student=u, bookreturn__isnull=True)
        stats = [
            ("Attendance", f"{pct}%", "clipboard-check", "attendance"),
            ("Pending Fees", Fee.objects.filter(student=u).exclude(payment__isnull=False).count(), "wallet", "fees"),
            ("Borrowed Books", borrowed.count(), "library", "issues"),
            ("Upcoming Events", Event.objects.filter(date__gte=localdate()).count(), "calendar", "events"),
        ]
        context = {
            "stats": stats,
            "attendance_pct": pct,
            "borrowed": borrowed.select_related("copy__book")[:5],
            "marks": Mark.objects.filter(student=u, exam__published=True).select_related("exam")[:5],
            "announcements": Announcement.objects.filter(Q(section=u.section)|Q(section=None)).order_by("-pk")[:5],
            "schedule": Timetable.objects.filter(subject__section=u.section, day=localdate().strftime("%A")).select_related("subject", "room").order_by("start"),
            "assignments": Assignment.objects.filter(subject__section=u.section, deadline__gte=localdate()).order_by("deadline")[:6],
            "outstanding_fees": Fee.objects.filter(student=u).exclude(payment__isnull=False).select_related("semester").order_by("due")[:6],
            "page_title": "Student Dashboard",
        }
        template = "dashboard.html"
    return render(request, template, context)


def role_required(request, key):
    if key not in pages:
        raise PermissionDenied


@login_required
def global_search(request):
    query = request.GET.get("q", "").strip()
    results = []
    if query:
        if role(request.user) in ("A", "F", "S"):
            for student in User.objects.filter(role="Student", is_active=True).filter(
                Q(username__icontains=query) | Q(first_name__icontains=query) |
                Q(last_name__icontains=query) | Q(email__icontains=query)
            )[:8]:
                results.append(("Student", str(student), "students"))
        for book in Book.objects.filter(
            Q(code__icontains=query) | Q(title__icontains=query) |
            Q(author__icontains=query) | Q(isbn__icontains=query)
        )[:8]:
            results.append(("Book", str(book), "books"))
        for department in Department.objects.filter(
            Q(name__icontains=query) | Q(code__icontains=query)
        )[:5]:
            results.append(("Department", str(department), "departments"))
    return render(request, "common/search.html", {"query": query, "results": results, "page_title": "Search"})
    r = role(request.user)
    if r not in pages[key].roles:
        raise PermissionDenied


@login_required
def module_list(request, key):
    role_required(request, key)
    page = pages[key]
    qs = scope(request.user, key)
    fields = [f for f in page.columns.split() if "." not in f]
    search = request.GET.get("q", "").strip()
    if search:
        search_fields = []
        for name in page.columns.split():
            if "." in name:
                continue
            try:
                field = page.model._meta.get_field(name)
                if field.get_internal_type() in ("CharField", "TextField", "EmailField"):
                    search_fields.append(name)
            except Exception:
                pass
        q = Q()
        for field in search_fields:
            q |= Q(**{field + "__icontains": search})
        qs = qs.filter(q).distinct()
    sort = request.GET.get("sort", "-pk").strip()
    try:
        sort_field = sort.lstrip("-")
        page.model._meta.get_field(sort_field)
        qs = qs.order_by(sort)
    except Exception:
        qs = qs.order_by("-pk")
    try:
        page_size = int(request.GET.get("per_page", 25))
        if page_size not in (25, 50, 100):
            page_size = 25
    except (TypeError, ValueError):
        page_size = 25
    paginator = Paginator(qs, page_size)
    try:
        paginated = paginator.get_page(request.GET.get("page", 1))
    except Exception:
        paginated = paginator.page(1)
    rows = [(obj, [value(obj, f) for f in fields]) for obj in paginated.object_list]
    context = {
        "page": page,
        "key": key,
        "objects": qs[:200],
        "rows": rows,
        "fields": fields,
        "labels": [field.replace("_", " ").title() for field in fields],
        "search": search,
        "sort": sort,
        "per_page": str(page_size),
        "paginated": paginated,
        "title": page.title,
        "page_title": page.title,
    }
    return render(request, "common/module_list.html", context)


@login_required
def module_edit(request, key, pk=None):
    role_required(request, key)
    page = pages[key]
    if pk:
        obj = get_object_or_404(scope(request.user, key), pk=pk)
    else:
        obj = None
    writer_role = role(request.user)
    if page.writers and writer_role not in page.writers and not request.user.is_superuser:
        raise PermissionDenied
    fields = page.fields.split() if page.fields else page.columns.split()
    fields = [f for f in fields if "." not in f]
    Form = modelform_factory(page.model, fields=fields)
    if request.method == "POST":
        form = Form(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            try:
                with transaction.atomic():
                    saved = form.save(commit=False)
                    if key == "students":
                        saved.role = "Student"
                        if not saved.password:
                            saved.set_unusable_password()
                        if not saved.username:
                            saved.username = f"SC{str(saved.pk or '')}"
                    elif key == "faculty":
                        saved.role = "Faculty"
                        if not saved.password:
                            saved.set_unusable_password()
                    elif key == "librarians":
                        saved.role = "Librarian"
                        if not saved.password:
                            saved.set_unusable_password()
                    if hasattr(saved, "author"):
                        saved.author = request.user
                    if key == "leave" and writer_role == "S":
                        saved.student = request.user
                    if key == "submissions" and writer_role == "S":
                        saved.student = request.user
                    saved.full_clean()
                    saved.save()
                    form.save_m2m()
                    Audit.objects.create(actor=request.user, action=f"{'Updated' if obj else 'Created'} {page.title}: {saved}")
                messages.success(request, f"{page.title[:-1] if page.title.endswith('s') else page.title} saved successfully.")
                return redirect("module_list", key=key)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = Form(instance=obj)
    return render(request, "common/module_form.html", {"form": form, "page": page, "key": key, "object": obj})


@login_required
def module_delete(request, key, pk):
    role_required(request, key)
    page = pages[key]
    obj = get_object_or_404(scope(request.user, key), pk=pk)
    if page.writers and role(request.user) not in page.writers and not request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST":
        label = str(obj)
        try:
            with transaction.atomic():
                obj.delete()
                Audit.objects.create(actor=request.user, action=f"Deleted {page.title}: {label}")
            messages.success(request, "Record deleted.")
        except Exception:
            messages.error(request, "This record cannot be deleted because it is referenced by other records.")
        return redirect("module_list", key=key)
    return render(request, "common/confirm_delete.html", {"page": page, "object": obj, "key": key})


@login_required
def module_export(request, key):
    role_required(request, key)
    page = pages[key]
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{key}.csv"'
    writer = csv.writer(response)
    fields = [f for f in page.columns.split() if "." not in f]
    writer.writerow([f.replace("_", " ").title() for f in fields])
    for obj in scope(request.user, key):
        writer.writerow([value(obj, f) for f in fields])
    return response


@login_required
def request_book(request, book_id):
    if role(request.user) != "S":
        raise PermissionDenied
    book = get_object_or_404(Book, pk=book_id)
    if request.method == "POST":
        try:
            with transaction.atomic():
                circulate_transaction(request.user, book, "request")
                messages.success(request, "Book request submitted.")
        except Exception as exc:
            messages.error(request, str(exc))
    return redirect("module_list", key="books")


@login_required
def circulate(request, pk, action):
    r = role(request.user)
    if r not in ("A", "L"):
        raise PermissionDenied
    if action in ("approve", "reject", "cancel"):
        obj = get_object_or_404(BookRequest, pk=pk)
    elif action == "return":
        obj = get_object_or_404(Issue, pk=pk)
    else:
        raise PermissionDenied
    if request.method == "POST":
        try:
            with transaction.atomic():
                circulate_transaction(request.user, obj, action)
                Audit.objects.create(actor=request.user, action=f"Library {action}: {obj}")
                messages.success(request, f"Book request {action}ed successfully.")
        except Exception as exc:
            messages.error(request, str(exc))
    return redirect("module_list", key="issues" if action == "return" else "requests")


@login_required
def book_qr(request, pk):
    if role(request.user) not in ("A", "L"):
        raise PermissionDenied
    book = get_object_or_404(Book, pk=pk)
    try:
        import qrcode
        from io import BytesIO
        image = qrcode.make(f"SMART-CAMPUS-BOOK:{book.code}")
        output = BytesIO()
        image.save(output, format="PNG")
        return HttpResponse(output.getvalue(), content_type="image/png")
    except ImportError:
        raise PermissionDenied


@login_required
def mark_attendance(request):
    r = role(request.user)
    if r not in ("A", "F"):
        raise PermissionDenied
    available = subjects(request.user) if r == "F" else Subject.objects.all()
    subject = None
    students = []
    subject_id = request.GET.get("subject") or request.POST.get("subject")
    date = request.POST.get("date") or request.GET.get("date") or localdate().isoformat()
    if subject_id:
        subject = get_object_or_404(available, pk=subject_id)
        students = User.objects.filter(role="Student", section=subject.section).order_by("username")
    if request.method == "POST" and subject:
        session = int(request.POST.get("session", 1))
        try:
            with transaction.atomic():
                for student in students:
                    Attendance.objects.update_or_create(
                        subject=subject, student=student, date=date, session=session,
                        defaults={"present": f"present-{student.pk}" in request.POST},
                    )
                Audit.objects.create(actor=request.user, action=f"Marked attendance for {subject}")
                messages.success(request, "Attendance saved.")
            return redirect("mark_attendance")
        except Exception as exc:
            messages.error(request, str(exc))
    return render(request, "faculty/attendance.html", {"subjects": available, "subject": subject, "students": students, "date": date})


@login_required
def analytics(request):
    if role(request.user) != "A":
        raise PermissionDenied
    context = {
        "departments": [
            {"name": department.name, "students": User.objects.filter(department=department, role="Student").count()}
            for department in Department.objects.all()
        ],
        "fee_paid": Payment.objects.aggregate(total=Sum("amount"))["total"] or 0,
        "fee_pending": sum((f.balance for f in Fee.objects.all()), 0),
        "overdue_books": Issue.objects.filter(bookreturn__isnull=True, due__lt=localdate()).count(),
        "page_title": "Analytics & Reports",
    }
    return render(request, "admin/analytics.html", context)
