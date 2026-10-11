"""The finished report is shown on the website only. Nothing generates a standalone report PDF.

Reading UPLOADED PDF records is a separate, supported feature and is not touched here."""

from pathlib import Path

from app.main import create_app

APP = Path(__file__).resolve().parents[2] / "app"


def test_no_route_returns_a_pdf_report() -> None:
    app = create_app()
    schema = app.openapi()
    for path, ops in schema["paths"].items():
        assert not path.rstrip("/").endswith("/pdf"), path
        for op in ops.values():
            if not isinstance(op, dict):
                continue
            for response in op.get("responses", {}).values():
                assert "application/pdf" not in response.get("content", {}), (path, "returns a PDF")


def test_the_report_pdf_modules_are_gone() -> None:
    assert not (APP / "reports" / "patient_pdf.py").exists()
    assert not (APP / "reports" / "pdf.py").exists()
    assert not (APP / "api" / "reports.py").exists()


def test_no_server_code_builds_a_pdf_document() -> None:
    """Only readers of uploaded PDFs (pypdf) may appear; no PDF writer is used by the application."""
    banned = ("reportlab", "fpdf", "weasyprint", "PdfWriter", "pdfkit", "xhtml2pdf")
    for path in APP.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not any(b in text for b in banned), path


def test_the_workflow_has_no_pdf_stage() -> None:
    workflows = (Path(__file__).resolve().parents[3] / "registry" / "workflows.yaml").read_text(
        encoding="utf-8"
    )
    assert "pdf" not in workflows.lower()
