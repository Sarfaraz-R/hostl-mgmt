import logging
from django.core.mail import send_mail
from .models import Announcement, User


def send_notice(pk):
    try:
        notice = Announcement.objects.get(pk=pk)
        audience = User.objects.filter(is_active=True, role="Student")
        if notice.department_id:
            audience = audience.filter(department=notice.department)
        if notice.section_id:
            audience = audience.filter(section=notice.section)
        for address in audience.values_list("email", flat=True).iterator():
            send_mail(notice.title, notice.message, None, [address])
    except Exception:
        logging.getLogger(__name__).exception(
            "Email delivery failed for announcement %s", pk
        )
