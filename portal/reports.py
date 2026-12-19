import csv
from django.http import HttpResponse
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.utils import simpleSplit
from textwrap import wrap
from django.db.models import Count
from .access import *


def export(title, headers, rows, fmt):
    res = HttpResponse(content_type="text/csv" if fmt == "csv" else "application/pdf")
    res["Content-Disposition"] = f'attachment; filename="campus.{fmt}"'
    if fmt == "csv":
        writer = csv.writer(res)
        for row in [headers, *rows]:
            writer.writerow(
                [
                    (
                        "'" + str(v)
                        if str(v).lstrip().startswith(("=", "+", "-", "@"))
                        else v
                    )
                    for v in row
                ]
            )
    else:
        c = Canvas(res, pagesize=landscape(A4))
        w = 790 / len(headers)

        def start():
            c.setFillColorRGB(0.06, 0.16, 0.31)
            c.setFont("Helvetica-Bold", 15)
            c.drawString(24, 550, "SMART CAMPUS ENGINEERING COLLEGE")
            c.setFont("Helvetica", 11)
            c.drawString(24, 526, title + "   /   " + str(localdate()) + "   /   INR")
            c.setFont("Helvetica-Bold", 8)
            for i, h in enumerate(headers):
                c.drawString(24 + i * w, 497, str(h)[: int(w / 5)])
            c.setFont("Helvetica", 8)
            return 476

        y = start()
        for row in rows:
            lines = [
                [
                    part
                    for line in simpleSplit(str(v), "Helvetica", 8, w - 5)
                    for part in wrap(line, max(1, int((w - 5) / 7.6)))
                ]
                for v in row
            ]
            for j in range(max(map(len, lines))):
                if y < 32:
                    c.showPage()
                    y = start()
                for i, col in enumerate(lines):
                    if j < len(col):
                        c.drawString(24 + i * w, y, col[j])
                y -= 11
            y -= 8
        c.save()
    return res


def stats(u):
    rules = policy()
    output = {}
    if role(u) in "ASF":
        rows = []
        students = User.objects.filter(
            pk__in=scope(u, "attendance").values("student")
        ).in_bulk()
        courses = (
            Subject.objects.filter(pk__in=scope(u, "attendance").values("subject"))
            .select_related("section__course", "section__year", "section__semester")
            .in_bulk()
        )
        for a in (
            scope(u, "attendance")
            .order_by()
            .values("student", "subject")
            .annotate(n=Count("id"), yes=Count("id", filter=m.Q(present=True)))
        ):
            pct = round(100 * a["yes"] / a["n"], 1)
            rows.append(
                [
                    students[a["student"]],
                    courses[a["subject"]],
                    a["yes"],
                    a["n"],
                    pct,
                    "Shortage" if pct < rules.minimum_attendance else "On track",
                ]
            )
        output["Attendance summary"] = (
            ["Student", "Subject", "Present", "Classes", "Percent", "Standing"],
            rows,
        )
    if role(u) == "A":
        output["Department statistics"] = (
            ["Department", "Students", "Faculty", "Courses"],
            [
                [
                    d.name,
                    User.objects.filter(department=d, role="Student").count(),
                    User.objects.filter(department=d, role="Faculty").count(),
                    Course.objects.filter(department=d).count(),
                ]
                for d in Department.objects.all()
            ],
        )
    if role(u) in "AL":
        output["Most borrowed"] = (
            ["Book", "Issues"],
            [
                [Book.objects.get(pk=i["copy__book"]), i["n"]]
                for i in Issue.objects.values("copy__book")
                .annotate(n=Count("id"))
                .order_by("-n")
            ],
        )
    return output
