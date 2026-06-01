import unittest
from datetime import date

from app import create_app
from app.models import AllowedAdminID, FAQ, Inquiry, Land, Program, User, db


class ATFEPTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
                "SECRET_KEY": "test-secret",
                "SUPERUSER_COMPANY_ID": "SUPER001",
            }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            db.session.add_all(
                [
                    AllowedAdminID(company_id="31103"),
                    AllowedAdminID(company_id="31104"),
                ]
            )

            superuser = User.query.filter_by(company_id="SUPER001").first()
            superuser.set_password("superpass123")

            admin = User(company_id="31103", role="admin")
            admin.set_password("admin123")
            db.session.add(admin)

            db.session.add(
                Land(
                    title="Test Land",
                    district="Lahore",
                    province="Punjab",
                    size_acres=10,
                    price_pkr=1000000,
                    soil_type="Loamy",
                    water_source="Canal",
                    crop_suitability="Cotton, wheat",
                    status="Available",
                    summary="This test land contains enough detail for validation.",
                    featured=True,
                )
            )
            db.session.add(
                Program(
                    title="Test Program",
                    category="Support",
                    status="Ongoing",
                    start_date=date(2026, 6, 1),
                    end_date=date(2026, 8, 31),
                    summary="This program is active for testing public route rendering.",
                    eligibility="All farmers",
                )
            )
            db.session.add(
                FAQ(
                    question="Test FAQ?",
                    answer="This FAQ answer exists so the route has content.",
                    category="General",
                    featured=True,
                )
            )
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_model_creation(self):
        with self.app.app_context():
            self.assertEqual(User.query.count(), 2)
            self.assertEqual(AllowedAdminID.query.count(), 2)
            self.assertEqual(Land.query.count(), 1)
            self.assertEqual(Program.query.count(), 1)
            self.assertEqual(FAQ.query.count(), 1)

    def test_admin_login(self):
        response = self.client.post(
            "/admin/login",
            data={"company_id": "31103", "password": "admin123"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Content Dashboard", response.data)

    def test_superuser_can_set_password_and_login(self):
        with self.app.app_context():
            superuser = User.query.filter_by(company_id="SUPER001").first()
            superuser.password_hash = None
            db.session.commit()

        response = self.client.post(
            "/setup-password",
            data={
                "company_id": "SUPER001",
                "password": "newsuper123",
                "confirm_password": "newsuper123",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Password set successfully", response.data)

        login_response = self.client.post(
            "/admin/login",
            data={"company_id": "SUPER001", "password": "newsuper123"},
            follow_redirects=True,
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertIn(b"Content Dashboard", login_response.data)

    def test_password_setup_requires_authorized_company_id(self):
        response = self.client.post(
            "/setup-password",
            data={
                "company_id": "99999",
                "password": "newpass123",
                "confirm_password": "newpass123",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"not authorized for admin access", response.data)

    def test_dashboard_requires_admin_role(self):
        with self.app.app_context():
            user = User(company_id="EMP001", role="viewer")
            user.set_password("viewer123")
            db.session.add(user)
            db.session.commit()

        login_response = self.client.post(
            "/admin/login",
            data={"company_id": "EMP001", "password": "viewer123"},
            follow_redirects=True,
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertIn(b"Invalid company ID or password.", login_response.data)

    def test_form_submission(self):
        response = self.client.post(
            "/contact",
            data={
                "name": "Test User",
                "email": "user@example.com",
                "message": "This is a contact message for the test suite.",
                "land_id": 0,
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertEqual(Inquiry.query.count(), 1)

    def test_program_end_date_validation(self):
        self.client.post(
            "/admin/login",
            data={"company_id": "31103", "password": "admin123"},
            follow_redirects=True,
        )
        response = self.client.post(
            "/admin/program/save",
            data={
                "program-title": "Broken Program",
                "program-category": "Support",
                "program-status": "Upcoming",
                "program-start_date": "2026-09-10",
                "program-end_date": "2026-09-01",
                "program-eligibility": "All farmers",
                "program-summary": "This summary is long enough to trigger validation.",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Program form has validation errors.", response.data)

        with self.app.app_context():
            self.assertEqual(Program.query.count(), 1)

    def test_superuser_can_add_admin_id(self):
        self.client.post(
            "/admin/login",
            data={"company_id": "SUPER001", "password": "superpass123"},
            follow_redirects=True,
        )
        response = self.client.post(
            "/admin/company-ids/save",
            data={"adminid-company_id": "31199"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Admin company ID added.", response.data)

        with self.app.app_context():
            self.assertIsNotNone(AllowedAdminID.query.filter_by(company_id="31199").first())

    def test_removed_admin_id_revokes_login(self):
        with self.app.app_context():
            allowed_id = AllowedAdminID.query.filter_by(company_id="31103").first()

        self.client.post(
            "/admin/login",
            data={"company_id": "SUPER001", "password": "superpass123"},
            follow_redirects=True,
        )
        self.client.post(
            f"/admin/company-ids/delete/{allowed_id.id}",
            follow_redirects=True,
        )
        self.client.get("/admin/logout", follow_redirects=True)

        response = self.client.post(
            "/admin/login",
            data={"company_id": "31103", "password": "admin123"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Invalid company ID or password.", response.data)

    def test_route_accessibility(self):
        for route in ["/", "/ai-assistant", "/lands", "/programs", "/faq", "/contact", "/measurements", "/admin/login"]:
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200, msg=f"Failed route: {route}")

    def test_land_detail_page(self):
        with self.app.app_context():
            land_id = Land.query.filter_by(title="Test Land").first().id

        response = self.client.get(f"/lands/{land_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Land", response.data)
        self.assertIn(b"Land Profile", response.data)

    def test_program_detail_page(self):
        with self.app.app_context():
            program_id = Program.query.filter_by(title="Test Program").first().id

        response = self.client.get(f"/programs/{program_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Program", response.data)
        self.assertIn(b"Program Details", response.data)

    def test_dashboard_filters_inquiries_by_status_and_priority(self):
        with self.app.app_context():
            db.session.add_all(
                [
                    Inquiry(
                        name="High Priority Farmer",
                        email="high@example.com",
                        message="Urgent water support is needed today.",
                        resolved=False,
                        ai_category="irrigation",
                        ai_priority="high",
                        ai_summary="Urgent irrigation support requested.",
                    ),
                    Inquiry(
                        name="Resolved Farmer",
                        email="resolved@example.com",
                        message="Please share general information.",
                        resolved=True,
                        ai_category="general support",
                        ai_priority="low",
                        ai_summary="General information requested.",
                    ),
                ]
            )
            db.session.commit()

        self.client.post(
            "/admin/login",
            data={"company_id": "31103", "password": "admin123"},
            follow_redirects=True,
        )
        response = self.client.get("/dashboard?inquiry_status=open&inquiry_priority=high")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"High Priority Farmer", response.data)
        self.assertNotIn(b"Resolved Farmer", response.data)

    def test_admin_can_delete_land_and_keep_related_inquiry(self):
        with self.app.app_context():
            land = Land.query.filter_by(title="Test Land").first()
            db.session.add(
                Inquiry(
                    name="Land Linked Farmer",
                    email="linked@example.com",
                    message="This inquiry is linked to a land before deletion.",
                    land=land,
                    ai_category="land inquiry",
                    ai_priority="medium",
                    ai_summary="Linked land inquiry.",
                )
            )
            db.session.commit()
            land_id = land.id

        self.client.post(
            "/admin/login",
            data={"company_id": "31103", "password": "admin123"},
            follow_redirects=True,
        )
        response = self.client.post(f"/admin/land/delete/{land_id}", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Land removed.", response.data)

        with self.app.app_context():
            self.assertIsNone(db.session.get(Land, land_id))
            inquiry = Inquiry.query.filter_by(email="linked@example.com").first()
            self.assertIsNotNone(inquiry)
            self.assertIsNone(inquiry.land_id)

    def test_smart_advisor_recommends_matching_land_without_api_key(self):
        response = self.client.post(
            "/ai-assistant",
            data={"crop": "cotton", "water_source": "canal", "budget_max": 1500000},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Land", response.data)
        self.assertIn(b"works without an API key", response.data)

    def test_contact_submission_stores_ai_triage(self):
        self.client.post(
            "/contact",
            data={
                "name": "Sara",
                "email": "sara@example.com",
                "message": "Please share women farmer support programs for Bahawalnagar.",
                "land_id": 0,
            },
            follow_redirects=True,
        )
        with self.app.app_context():
            inquiry = Inquiry.query.filter_by(email="sara@example.com").first()
            self.assertIsNotNone(inquiry)
            self.assertEqual(inquiry.ai_category, "women support")
            self.assertEqual(inquiry.ai_priority, "low")

    def test_urdu_translation_api_uses_known_fallback_without_api_key(self):
        response = self.client.post(
            "/api/translations/urdu",
            json={"texts": ["Available", "A phrase not in the local dictionary"]},
        )
        self.assertEqual(response.status_code, 200)

        payload = response.get_json()
        self.assertFalse(payload["live_ai"])
        self.assertEqual(payload["translations"]["Available"], "دستیاب")
        self.assertNotIn("A phrase not in the local dictionary", payload["translations"])


if __name__ == "__main__":
    unittest.main()
