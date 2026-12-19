import csv, io
from django import forms
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.forms import AuthenticationForm
from .access import *


class Login(AuthenticationForm):
    def clean(self):
        name = self.cleaned_data.get("username", "")
        if "@" in name:
            self.cleaned_data["username"] = (
                User.objects.filter(email__iexact=name)
                .values_list("username", flat=True)
                .first()
                or name
            )
        return super().clean()


def register(obj, password):
    if password:
        validate_password(password, obj)
        obj.set_password(password)
    elif not obj.pk:
        obj.set_unusable_password()
    obj.save()


def import_students(file):
    if not file:
        raise ValidationError("Select a CSV file.")
    size(file)
    rows = csv.DictReader(io.StringIO(file.read().decode("utf-8-sig")))
    count = 0
    for row in rows:
        s = Section.objects.get(pk=int(row["section_id"]))
        u = User(
            username=row["username"],
            email=row["email"],
            first_name=row["first_name"],
            last_name=row["last_name"],
            department=s.course.department,
            section=s,
        )
        u.set_unusable_password()
        u.full_clean()
        from django.utils.crypto import get_random_string

        register(u, get_random_string(32))
        count += 1
    if not count:
        raise ValidationError("CSV has no students.")


def editor(request, key, obj, action):
    u = request.user
    r = role(u)
    p = pages[key]
    fields = p.fields
    model = p.model
    if action == "review":
        fields = "remarks status" if key == "leave" else "score feedback"
    elif action == "pay":
        model, fields, obj = (
            Payment,
            "amount reference",
            Payment(fee=obj, recorded_by=u),
        )
    elif key == "policy" and r == "A":
        fields += " minimum_attendance grades"
    if obj is None:
        obj = model()
        if model == User:
            obj.role = {
                "students": "Student",
                "faculty": "Faculty",
                "librarians": "Librarian",
            }[key]
        if model in (Submission, Leave):
            obj.student = u
        if model == Announcement:
            obj.author = u
    form = forms.modelform_factory(model, fields=fields.split())(
        request.POST if request.method == "POST" else None, request.FILES, instance=obj
    )
    f = form.fields
    if key in ["faculty", "students", "librarians"]:
        f["username"].label = "USN" if key == "students" else "Staff ID"
        f["first_name"].required = True
        f["password"] = forms.CharField(
            widget=forms.PasswordInput,
            required=not obj.pk,
            label="New password" if obj.pk else "Password",
        )
    if key == "books":
        f["copies"] = forms.IntegerField(
            min_value=1,
            max_value=10000,
            initial=obj.total if obj.pk else 1,
            label="Total copies",
        )
    if "subject" in f:
        f["subject"].queryset = subjects(u)
    if obj.pk and key in ["marks", "assignments", "materials", "exams", "subjects"]:
        for name in ("subject", "exam", "student", "section"):
            if name in f:
                f[name].disabled = True
    if key == "marks":
        f["exam"].queryset = scope(u, "exams").filter(published=False)
        f["student"].queryset = User.objects.filter(
            role="Student", section__in=subjects(u).values("section")
        )
        f["internal"].label = "Internal / 40"
        f["external"].label = "External / 60"
    if key == "submissions" and action == "new":
        f["assignment"].queryset = scope(u, "assignments").filter(
            deadline__gte=timezone.now()
        )
    if key in ["materials", "submissions"] and "file" in f:
        f["file"].required = True
    if key == "notices" and r == "F":
        f["section"].queryset = Section.objects.filter(
            pk__in=subjects(u).values("section")
        )
        f["department"].queryset = Department.objects.filter(pk=u.department_id)
    if key == "fees" and action != "pay":
        f["kind"].choices = choices("Tuition|Examination|Other")
    for field in f.values():
        if isinstance(field, forms.DateTimeField):
            field.widget = forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            )
        elif isinstance(field, forms.DateField):
            field.widget = forms.DateInput(attrs={"type": "date"})
        elif isinstance(field, forms.TimeField):
            field.widget = forms.TimeInput(attrs={"type": "time"})
        elif isinstance(field, forms.FileField):
            field.widget = forms.FileInput()
    if "file" in f and request.FILES.get("file") and form.is_valid():
        validate_document(request.FILES["file"])
    return form


def validate_document(file):
    import zipfile
    from PIL import Image

    ext = file.name.rsplit(".", 1)[-1].lower()
    try:
        file.seek(0)
        if ext == "pdf" and not file.read(5) == b"%PDF-":
            raise ValueError
        if ext in ("jpg", "jpeg", "png"):
            Image.open(file).verify()
        if ext == "txt":
            file.read().decode("utf8")
        if ext in ("docx", "pptx"):
            with zipfile.ZipFile(file) as archive:
                expected = (
                    "word/document.xml" if ext == "docx" else "ppt/presentation.xml"
                )
                if expected not in archive.namelist() or any(
                    "vbaProject" in n for n in archive.namelist()
                ):
                    raise ValueError
    except (ValueError, OSError, zipfile.BadZipFile, Image.DecompressionBombError) as e:
        raise ValidationError(
            "The file contents do not match an accepted document type."
        ) from e
    finally:
        file.seek(0)


def save_form(form, key, action):
    obj = form.save(commit=False)
    data = form.cleaned_data
    if key == "marks":
        exam = Exam.objects.select_for_update().get(pk=obj.exam_id)
        if exam.published or obj.student.section_id != exam.subject.section_id:
            raise ValidationError("Select an enrolled student and unpublished exam.")
    if key == "notices" and (
        (role(obj.author) == "F" and not (obj.section_id or obj.department_id))
        or (
            obj.section_id
            and obj.department_id
            and obj.section.course.department_id != obj.department_id
        )
    ):
        raise ValidationError("Choose a valid department or section audience.")
    if (
        key == "submissions"
        and action == "new"
        and obj.assignment.deadline < timezone.now()
    ):
        raise ValidationError("Deadline passed.")
    if action == "pay" and obj.amount > obj.fee.balance:
        raise ValidationError("Amount exceeds balance.")
    if key in ["students", "faculty", "librarians"]:
        register(obj, data["password"])
    else:
        obj.save()
    if key == "books":
        delta = data["copies"] - obj.total
        if delta > 0:
            Copy.objects.bulk_create([Copy(book=obj) for _ in range(delta)])
        if delta < 0:
            ids = list(
                obj.copies.exclude(pk__in=Issue.objects.values("copy")).values_list(
                    "pk", flat=True
                )[:-delta]
            )
            if len(ids) != -delta:
                raise ValidationError("Copies with borrowing history must be retained.")
            Copy.objects.filter(pk__in=ids).delete()
    return obj
