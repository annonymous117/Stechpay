"""Tests for JAMB checkout pricing/obligations and public QR receipt verification."""
import json
import uuid
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .jamb import validate_jamb
from .models import Department, Fee, Payment, PaymentObligation, SessionConfig
from .receipts import generate_receipt_pdf


class JambAndPublicVerifyTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/api/csrf/")
        SessionConfig.objects.create(session_start=2026)
        self.dept = Department.objects.create(code="CSC", name="Computer Science", subaccount_code="ACCT_test")
        Department.objects.create(code="STA", name="Statistics", subaccount_code="ACCT_sta", is_active=False)
        Fee.objects.create(department="CSC", level=100, amount=Decimal("25000.00"))
        Fee.objects.create(department="CSC", level=200, amount=Decimal("22000.00"))
        Fee.objects.create(department="CSC", level=300, amount=Decimal("20000.00"))
        self.jamb_data = {
            "full_name": "Fresh Student",
            "email": "fresh@example.invalid",
            "identifier_type": "jamb",
            "jamb_number": "202612345678ab",
            "department_code": "CSC",
            "level": 100,
        }
        self.init_patcher = patch(
            "userapp.paystack.initialize_transaction",
            side_effect=lambda **kw: {
                "reference": kw["reference"],
                "authorization_url": "https://checkout.paystack.com/" + kw["reference"],
            },
        )
        self.init_mock = self.init_patcher.start()
        self.addCleanup(self.init_patcher.stop)

    def post_checkout(self, data, key=None):
        headers = {
            "HTTP_X_CSRFTOKEN": self.client.cookies["csrftoken"].value,
            "HTTP_IDEMPOTENCY_KEY": key or str(uuid.uuid4()),
        }
        return self.client.post(
            "/api/payments/initiate/",
            json.dumps(data),
            content_type="application/json",
            **headers,
        )

    def test_validate_jamb_enforces_standard_format(self):
        self.assertEqual(validate_jamb(" 2026-1234-5678 ab "), "202612345678AB")
        for bad in ("", "20261234567AB", "2026123456789AB", "202612345678A1", "CSC/26/001", "202612345678ABC"):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                validate_jamb(bad)

    def test_jamb_checkout_prices_from_backend_and_ignores_client_amount(self):
        payload = dict(self.jamb_data, level=200, amount="1.00")
        response = self.post_checkout(payload)
        self.assertEqual(response.status_code, 200, response.content)
        payment = Payment.objects.get()
        self.assertEqual(payment.identifier_type, "jamb")
        self.assertEqual(payment.jamb_number, "202612345678AB")
        self.assertEqual(payment.matric_number, "")
        self.assertEqual(payment.department_code, "CSC")
        self.assertEqual(payment.level, 200)
        self.assertEqual(payment.amount, Decimal("22000.00"))
        self.assertEqual(self.init_mock.call_args.kwargs["amount"], Decimal("22000.00"))
        self.assertEqual(
            self.init_mock.call_args.kwargs["metadata"]["jamb_number"],
            "202612345678AB",
        )
        obligation = PaymentObligation.objects.get()
        self.assertEqual(obligation.identifier_type, "jamb")
        self.assertEqual(obligation.identifier_value, "202612345678AB")

    def test_jamb_rejects_invalid_level_inactive_dept_and_bad_number(self):
        for overrides in (
            {"level": 300},
            {"level": None},
            {"department_code": "STA"},
            {"department_code": "NOPE"},
            {"jamb_number": "12345"},
            {"department_code": ""},
        ):
            with self.subTest(overrides=overrides):
                response = self.post_checkout(dict(self.jamb_data, **overrides))
                self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(Payment.objects.exists())

    def test_jamb_idempotency_and_conflict_on_changed_selection(self):
        key = str(uuid.uuid4())
        first = self.post_checkout(self.jamb_data, key=key)
        self.assertEqual(first.status_code, 200)
        replay = self.post_checkout(self.jamb_data, key=key)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["reference"], first.json()["reference"])
        conflict = self.post_checkout(dict(self.jamb_data, level=200), key=key)
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.init_mock.call_count, 1)

    def test_jamb_receipt_pdf_download_and_admin_search_csv(self):
        response = self.post_checkout(self.jamb_data)
        payment = Payment.objects.get(reference=response.json()["reference"])
        Payment.objects.filter(pk=payment.pk).update(
            status=Payment.Status.SUCCESS,
            allocation="applied",
            paid_at=timezone.now(),
        )
        payment.refresh_from_db()

        # Receipt PDF generates cleanly and sets safe JAMB filename.
        pdf_bytes = generate_receipt_pdf(payment)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        receipt_resp = self.client.get(f"/api/payments/{payment.reference}/receipt/")
        self.assertEqual(receipt_resp.status_code, 200)
        self.assertIn("receipt-202612345678AB-2026.pdf", receipt_resp["Content-Disposition"])

        # Admin search & CSV export include JAMB number.
        admin_user = User.objects.create_superuser(username="bursar", email="bursar@example.invalid")
        self.client.force_login(admin_user)
        search_resp = self.client.get("/api/admin/payments/", {"q": "202612345678"})
        self.assertEqual(search_resp.status_code, 200)
        self.assertEqual(search_resp.json()["count"], 1)
        self.assertEqual(search_resp.json()["payments"][0]["jamb_number"], "202612345678AB")

        csv_resp = self.client.get("/api/admin/payments/export/")
        self.assertEqual(csv_resp.status_code, 200)
        text = csv_resp.content.decode()
        self.assertIn("Identifier Type,JAMB Reg. No.", text)
        self.assertIn("jamb,202612345678AB", text)

    def test_public_receipt_verify_shows_authoritative_record_without_login_or_email(self):
        response = self.post_checkout(self.jamb_data)
        payment = Payment.objects.get(reference=response.json()["reference"])
        Payment.objects.filter(pk=payment.pk).update(
            status=Payment.Status.SUCCESS,
            allocation="applied",
            paid_at=timezone.now(),
            last_verified_at=timezone.now(),
        )
        payment.refresh_from_db()

        anon = Client()
        # Valid receipt UUID returns server record with no email and no receipt_url.
        res = anon.get("/api/receipts/verify/", {"code": str(payment.receipt_id)})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["valid"])
        p = body["payment"]
        self.assertEqual(p["receipt_id"], str(payment.receipt_id))
        self.assertEqual(p["reference"], payment.reference)
        self.assertEqual(p["full_name"], "Fresh Student")
        self.assertEqual(p["student_identifier"], "202612345678AB")
        self.assertEqual(p["identifier_label"], "JAMB Reg. No.")
        self.assertEqual(p["department"], "Computer Science")
        self.assertEqual(p["level"], 100)
        self.assertEqual(p["amount"], "25000.00")
        self.assertNotIn("email", p)
        self.assertNotIn("receipt_url", p)

        # Reference (not UUID) is rejected on public endpoint to prevent guessing.
        ref_res = anon.get("/api/receipts/verify/", {"code": payment.reference})
        self.assertFalse(ref_res.json()["valid"])

        # Unknown UUID returns invalid cleanly.
        missing = anon.get("/api/receipts/verify/", {"code": str(uuid.uuid4())})
        self.assertFalse(missing.json()["valid"])

        # Test receipt is rejected in live mode.
        with override_settings(PAYSTACK_MODE="live"):
            live_res = anon.get("/api/receipts/verify/", {"code": str(payment.receipt_id)})
            self.assertFalse(live_res.json()["valid"])
            self.assertIn("different payment mode", live_res.json()["reason"])

        # Reversed payment is reported invalid even with the original receipt UUID.
        Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.REVERSED, allocation="review")
        rev_res = anon.get("/api/receipts/verify/", {"code": str(payment.receipt_id)})
        self.assertFalse(rev_res.json()["valid"])
        self.assertEqual(rev_res.json()["payment"]["status"], "reversed")

    def test_receipt_uses_department_association_header_and_clickable_qr_link(self):
        import base64
        import zlib
        import re

        def pdf_text(raw_pdf):
            chunks = []
            for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw_pdf, re.S):
                data = m.group(1).strip()
                if data.endswith(b"~>"):
                    data = base64.a85decode(data[:-2])
                try:
                    chunks.append(zlib.decompress(data))
                except zlib.error:
                    chunks.append(data)
            return re.sub(rb"\s+", b" ", raw_pdf + b"\n" + b"\n".join(chunks))

        sta_real = Department.objects.filter(code="STA").first()
        if sta_real:
            sta_real.is_active = True
            sta_real.association_name = ""
            sta_real.save()
        else:
            sta_real = Department.objects.create(code="STA", name="Statistics")
        Fee.objects.create(department="STA", level=100, amount=Decimal("15000.00"))
        resp = self.post_checkout({
            "full_name": "Stat Student",
            "email": "stat@example.invalid",
            "identifier_type": "jamb",
            "jamb_number": "202699998888CD",
            "department_code": "STA",
            "level": 100,
        })
        payment = Payment.objects.get(reference=resp.json()["reference"])
        Payment.objects.filter(pk=payment.pk).update(
            status=Payment.Status.SUCCESS,
            allocation="applied",
            paid_at=timezone.now(),
        )
        payment.refresh_from_db()

        raw = pdf_text(generate_receipt_pdf(payment))
        self.assertIn(b"National Association of Statistics Students of Nigeria", raw)
        self.assertIn(b"NASSON", raw)
        self.assertIn(b"Fee Payment Receipt", raw)
        self.assertIn(b"TEST PAYMENT", raw)
        self.assertNotIn(b"Bursary & Departmental Payments Portal", raw)
        self.assertNotIn(b"School of Science and Technology", raw)
        self.assertIn(f"/verify?code={payment.receipt_id}".encode(), raw)
        self.assertIn(b"/URI", raw)

        # Admin can customize association_name on a department and receipts reflect it.
        admin_user = User.objects.create_superuser(username="assoc_admin", email="assoc@example.invalid")
        self.client.force_login(admin_user)
        patch_resp = self.client.patch(
            f"/api/admin/departments/{sta_real.pk}/",
            json.dumps({"association_name": "Custom Stats Association"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value,
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["department"]["association_name"], "Custom Stats Association")
        updated_raw = pdf_text(generate_receipt_pdf(payment))
        self.assertIn(b"Custom Stats Association", updated_raw)

