from io import BytesIO
from sqlalchemy.orm import Session
from app.models.misuse import IntegrityReport
from app.services.misuse.dashboard_service import IntegrityDashboardService


class IntegrityReportingService:
    def __init__(self, db: Session):
        self.db = db

    def pdf(self, interview_id: int) -> bytes:
        data = IntegrityDashboardService(self.db).dashboard(interview_id)

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas

            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=A4)

            y = 800

            c.setFont("Helvetica-Bold", 16)
            c.drawString(40, y, "AI Interview Integrity and Selection Report")
            y -= 30

            c.setFont("Helvetica", 10)

            bti = data["bti"]
            rec = data.get("recommendation", {})

            for line in [
                f"Performance Score: {bti['performance_score']}",
                f"Total Penalty Score: {bti['total_penalty_score']}",
                f"Behavioral Trustworthiness Index: {bti['bti_score']}",
                f"Integrity Level: {bti['integrity_level']}",
                f"Final Interview Score: {bti['final_interview_score']}",
                f"Hiring Recommendation: {rec.get('decision', 'Pending')}",
            ]:
                c.drawString(40, y, line)
                y -= 16

            y -= 6

            c.setFont("Helvetica-Bold", 11)
            c.drawString(40, y, "Recommendation Reason")
            y -= 14

            c.setFont("Helvetica", 8)

            for line in self._wrap(rec.get("reason", ""), 120):
                c.drawString(40, y, line)
                y -= 12

            y -= 4

            c.setFont("Helvetica-Bold", 11)
            c.drawString(40, y, "Strengths / Why Select")
            y -= 14

            c.setFont("Helvetica", 8)

            for item in rec.get("strengths", []) or ["No strengths generated yet."]:
                for line in self._wrap(f"- {item}", 120):
                    c.drawString(40, y, line)
                    y -= 12

                    if y < 60:
                        c.showPage()
                        y = 800
                        c.setFont("Helvetica", 8)

            y -= 4

            c.setFont("Helvetica-Bold", 11)
            c.drawString(40, y, "Risks / Review Points")
            y -= 14

            c.setFont("Helvetica", 8)

            for item in rec.get("risks", []) or ["No major integrity risks detected."]:
                for line in self._wrap(f"- {item}", 120):
                    c.drawString(40, y, line)
                    y -= 12

                    if y < 60:
                        c.showPage()
                        y = 800
                        c.setFont("Helvetica", 8)

            y -= 10

            c.setFont("Helvetica-Bold", 12)
            c.drawString(40, y, "Penalty Events")
            y -= 18

            c.setFont("Helvetica", 8)

            for event in data["events"]:
                c.drawString(
                    40,
                    y,
                    f"{event['time']:.1f}s | {event['severity']} | "
                    f"-{event['penalty']} | {event['explanation'][:110]}",
                )
                y -= 13

                if y < 50:
                    c.showPage()
                    y = 800
                    c.setFont("Helvetica", 8)

            c.save()
            content = buf.getvalue()

        except Exception:
            content = str(data).encode()

        report = IntegrityReport(
            interview_id=interview_id,
            report_json=data,
        )

        self.db.add(report)
        self.db.commit()

        return content

    def _wrap(self, text: str, width: int) -> list[str]:
        words = str(text).split()
        lines = []
        cur = ""

        for w in words:
            if len(cur) + len(w) + 1 > width:
                lines.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()

        if cur:
            lines.append(cur)

        return lines or [""]