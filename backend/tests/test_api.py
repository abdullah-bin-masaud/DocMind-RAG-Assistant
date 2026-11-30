import io

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.main import app

POLICY = (b"Leave policy. Employees get 20 days of annual leave per year. Sick leave is 10 days and needs a "
          b"medical certificate after 2 days.\n\nRemote work. Staff may work remotely two days per week with "
          b"manager approval. Laptops are provided by the IT department.")


def client():
    return TestClient(app)


def test_health():
    with client() as c:
        r = c.get("/api/health")
        assert r.status_code == 200 and r.json()["llm"] is False


def test_upload_list_ask_delete():
    with client() as c:
        r = c.post("/api/documents", files={"file": ("policy.txt", POLICY, "text/plain")})
        assert r.status_code == 201, r.text
        doc = r.json()
        assert doc["chunks"] >= 1
        assert any(d["id"] == doc["id"] for d in c.get("/api/documents").json())

        r = c.post("/api/ask", json={"question": "How many days of annual leave do employees get?"})
        body = r.json()
        assert r.status_code == 200 and body["mode"] == "extractive"
        assert "20 days" in body["answer"] and "[1]" in body["answer"]
        assert body["sources"][0]["filename"] == "policy.txt" and body["sources"][0]["page"] == 1

        r = c.post("/api/ask", json={"question": "Who provides laptops?", "document_ids": [doc["id"]]})
        assert "IT department" in r.json()["answer"]

        assert c.delete(f"/api/documents/{doc['id']}").status_code == 204
        assert c.delete(f"/api/documents/{doc['id']}").status_code == 404


def test_pdf_upload_without_text_is_rejected():
    buf = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(200, 200)
    w.write(buf)
    with client() as c:
        r = c.post("/api/documents", files={"file": ("scan.pdf", buf.getvalue(), "application/pdf")})
        assert r.status_code == 422 and "No text" in r.json()["detail"]


def test_bad_file_type_and_short_question():
    with client() as c:
        assert c.post("/api/documents", files={"file": ("a.exe", b"MZ", "application/octet-stream")}).status_code == 422
        assert c.post("/api/ask", json={"question": "hi"}).status_code == 422
