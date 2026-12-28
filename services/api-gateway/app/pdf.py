"""Appointment confirmation PDF generator using ReportLab."""

from io import BytesIO

from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas


def generate_appointment_pdf(
    *,
    booking_code: str,
    patient_name: str,
    patient_email: str,
    doctor_name: str,
    specialization: str,
    department_name: str,
    starts_at_iso: str,
    ends_at_iso: str,
    status: str,
    reason: str = "",
) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LETTER)
    pdf.setTitle(f"MediFlow Appointment {booking_code}")

    y = 740
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(56, y, "MediFlow — Appointment Confirmation")
    y -= 24

    pdf.setFont("Helvetica", 10)
    pdf.drawString(56, y, "Intelligent Hospital Operations. Human-Controlled Decisions.")
    y -= 28

    pdf.line(56, y, 556, y)
    y -= 26

    rows = [
        ("Booking ID", booking_code),
        ("Status", status),
        ("Patient", f"{patient_name} ({patient_email})"),
        ("Doctor", f"{doctor_name} — {specialization}"),
        ("Department", department_name),
        ("Start Time (UTC)", starts_at_iso),
        ("End Time (UTC)", ends_at_iso),
        ("Reason / Notes", reason or "Outpatient consultation"),
    ]

    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(56, y, f"{label}:")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(180, y, str(value)[:80])
        y -= 22

    y -= 18
    pdf.line(56, y, 556, y)
    y -= 20
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(
        56,
        y,
        "Please arrive 15 minutes before your scheduled time. For emergencies, seek immediate care.",
    )
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
