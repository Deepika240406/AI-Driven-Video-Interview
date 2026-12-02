from io import BytesIO
from app.services.dashboard_service import DashboardService


class ReportingService:
    def __init__(self, db):
        self.db = db

    def interview_pdf(self, interview_id: int) -> bytes:
        data = DashboardService(self.db).recruiter_interview(interview_id)

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas

            buffer = BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)

            y = 800

            c.setFont("Helvetica-Bold", 16)
            c.drawString(40, y, "AI Interview Assessment Report")
            y -= 30

            c.setFont("Helvetica", 10)

            for line in [
                f"Interview ID: {interview_id}",
                f"Candidate: {(data.get('candidate_profile') or {}).get('name')}",
                f"Job: {(data.get('job') or {}).get('title')}",
                f"Performance Score: {(data.get('interview') or {}).get('final_score') or (data.get('interview') or {}).get('current_score')}",
                f"Classification: {(data.get('interview') or {}).get('classification')}",
                f"Job Match: {(data.get('job_match') or {}).get('overall_match')}%",
            ]:
                c.drawString(40, y, line)
                y -= 18

            y -= 10

            c.setFont("Helvetica-Bold", 12)
            c.drawString(40, y, "Question-wise Analysis")
            y -= 20

            c.setFont("Helvetica", 8)

            for row in data.get("question_analysis", []):
                score = (row.get("scores") or {}).get("overall", "Pending")

                text = (
                    f"Q{row['sequence_number']} "
                    f"({row['difficulty']}): "
                    f"{score} - {row['question'][:90]}"
                )

                c.drawString(40, y, text)
                y -= 14

                if y < 60:
                    c.showPage()
                    y = 800
                    c.setFont("Helvetica", 8)

            c.save()

            return buffer.getvalue()

        except Exception:
            return str(data).encode()