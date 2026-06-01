from datetime import date

from app import create_app
from app.models import AllowedAdminID, FAQ, Inquiry, Land, Program, User, db


app = create_app()


def seed_data():
    with app.app_context():
        db.drop_all()
        db.create_all()

        superuser = User(
            company_id=app.config["SUPERUSER_COMPANY_ID"],
            role="superuser",
        )
        db.session.add(superuser)
        db.session.flush()

        allowed_admin_ids = [
            AllowedAdminID(company_id=company_id, created_by_user_id=superuser.id)
            for company_id in app.config["BOOTSTRAP_ADMIN_IDS"]
        ]

        lands = [
            Land(
                title="Yazman Date Palm Belt",
                district="Bahawalpur",
                province="Punjab",
                size_acres=20,
                price_pkr=5200000,
                soil_type="Sandy loam",
                water_source="Canal",
                crop_suitability="Date palm, wheat, fodder",
                status="Available",
                summary="A desert-edge farming site near Yazman suitable for date palm planning, wheat rotation, and fodder production with canal access.",
                featured=True,
            ),
            Land(
                title="Fort Abbas Canal Farm",
                district="Bahawalnagar",
                province="Punjab",
                size_acres=18,
                price_pkr=4800000,
                soil_type="Loamy",
                water_source="Canal",
                crop_suitability="Wheat, mustard, fodder",
                status="Available",
                summary="A practical Fort Abbas farm option with canal water, local access, and suitability for seasonal wheat and fodder cropping.",
                featured=True,
            ),
            Land(
                title="Khanpur Cotton Tract",
                district="Rahim Yar Khan",
                province="Punjab",
                size_acres=25,
                price_pkr=6500000,
                soil_type="Fertile alluvial",
                water_source="Canal",
                crop_suitability="Cotton, wheat, sugarcane",
                status="Available",
                summary="A larger Khanpur land profile for cotton, wheat, and sugarcane rotation in the Rahim Yar Khan agricultural belt.",
                featured=True,
            ),
            Land(
                title="Bahawalnagar Mixed Crop Land",
                district="Bahawalnagar",
                province="Punjab",
                size_acres=16,
                price_pkr=4500000,
                soil_type="Medium loam",
                water_source="Canal",
                crop_suitability="Wheat, sunflower, vegetables",
                status="Available",
                summary="A manageable mixed-crop land option in Bahawalnagar with road access and potential for wheat, sunflower, and vegetables.",
                featured=False,
            ),
            Land(
                title="Yazman Orchard Plot",
                district="Bahawalpur",
                province="Punjab",
                size_acres=12,
                price_pkr=3800000,
                soil_type="Sandy",
                water_source="Tubewell",
                crop_suitability="Date palm, orchard crops, guava",
                status="Reserved",
                summary="A smaller orchard-oriented Yazman plot with water availability and suitability for date palm and guava planning.",
                featured=False,
            ),
            Land(
                title="Rohi Fodder Farm",
                district="Bahawalnagar",
                province="Punjab",
                size_acres=14,
                price_pkr=4200000,
                soil_type="Good loam",
                water_source="Tubewell",
                crop_suitability="Wheat, fodder, pulses",
                status="Available",
                summary="A compact Rohi-linked farm near Fort Abbas with tubewell water and practical use for fodder, pulses, and wheat.",
                featured=True,
            ),
            Land(
                title="Rahim Yar Khan Rotation Land",
                district="Rahim Yar Khan",
                province="Punjab",
                size_acres=19,
                price_pkr=5100000,
                soil_type="Fertile",
                water_source="Canal",
                crop_suitability="Cotton, wheat, mixed rotation",
                status="Available",
                summary="A mixed-use Rahim Yar Khan land record suitable for cotton and wheat rotation with canal water support.",
                featured=False,
            ),
        ]

        programs = [
            Program(
                title="Cholistan and Rohi Irrigation Support",
                category="Water Management",
                status="Ongoing",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 8, 31),
                summary="Field guidance for water planning, drought-aware irrigation, and farm scheduling in Yazman, Fort Abbas, and nearby Cholistan-Rohi areas.",
                eligibility="Farmers in Bahawalpur, Bahawalnagar, and Rahim Yar Khan districts",
            ),
            Program(
                title="Khanpur Cotton Outreach",
                category="Crop Support",
                status="Upcoming",
                start_date=date(2026, 9, 1),
                end_date=date(2026, 11, 30),
                summary="Cotton cultivation support and seasonal planning for Khanpur and adjoining farming communities in Rahim Yar Khan district.",
                eligibility="Registered farmers in target Southern Punjab districts",
            ),
            Program(
                title="Date Palm and Arid Crops Advisory",
                category="Soil Health",
                status="Completed",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 3, 31),
                summary="Training workshops on crops suited to Cholistan climate, Yazman conditions, and traditional Rohi farming methods.",
                eligibility="Open community participation",
            ),
            Program(
                title="Women Farmer Empowerment Southern Punjab",
                category="Inclusion",
                status="Ongoing",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 10, 31),
                summary="Practical sessions for women-led farms in Bahawalpur, Bahawalnagar, and Rahim Yar Khan with focus on support access and market linkages.",
                eligibility="Women-led or family-managed farms in target regions",
            ),
        ]

        faqs = [
            FAQ(
                question="What is ATFEP?",
                answer="ATFEP stands for AgriTech Farming Expansion Program. It is an agricultural information and support portal for Southern Punjab farming communities.",
                category="General",
                featured=True,
            ),
            FAQ(
                question="Can I buy land directly on this portal?",
                answer="No. The portal is informational and administrative only. It does not process payments or land transactions.",
                category="General",
                featured=True,
            ),
            FAQ(
                question="How can I inquire about a listed land?",
                answer="Use the contact page or the Apply Inquiry button on a land listing or land detail page to send your message to the admin team.",
                category="Support",
                featured=True,
            ),
            FAQ(
                question="Are the listed programs specific to Southern Punjab?",
                answer="Yes. The sample programs focus on Bahawalpur, Bahawalnagar, Rahim Yar Khan, Cholistan, Rohi, Yazman, Fort Abbas, and Khanpur.",
                category="General",
                featured=True,
            ),
            FAQ(
                question="Do land sizes use local Pakistani measurements?",
                answer="Land cards use acres for consistency, and the measurements page explains kanal and marla conversions for local reference.",
                category="Farming",
                featured=True,
            ),
            FAQ(
                question="Can the admin resolve farmer inquiries?",
                answer="Yes. The admin dashboard lets staff filter inquiries, review AI triage, and mark follow-up items as resolved.",
                category="Support",
                featured=False,
            ),
            FAQ(
                question="What crops are suitable for Cholistan and Rohi?",
                answer="Date palm, wheat, cotton, fodder, pulses, and other drought-aware crop plans may suit the region depending on water and soil conditions.",
                category="Farming",
                featured=True,
            ),
        ]

        inquiries = [
            Inquiry(
                name="Muhammad Ali",
                email="ali@example.com",
                message="Interested in the Yazman Date Palm Belt for date farming guidance.",
                resolved=False,
                land=lands[0],
                ai_category="land inquiry",
                ai_priority="medium",
                ai_summary="Muhammad Ali asked about Yazman Date Palm Belt and needs land inquiry support.",
            ),
            Inquiry(
                name="Amina Begum",
                email="amina@example.com",
                message="Please share women farmer support for Fort Abbas and Bahawalnagar areas.",
                resolved=True,
                ai_category="women support",
                ai_priority="low",
                ai_summary="Amina Begum asked about women support programs in target districts.",
            ),
            Inquiry(
                name="Habib Khan",
                email="habib@example.com",
                message="Urgent details needed about soil preparation for cotton cultivation in Khanpur.",
                resolved=False,
                land=lands[2],
                ai_category="crop guidance",
                ai_priority="high",
                ai_summary="Habib Khan asked for urgent cotton soil preparation guidance in Khanpur.",
            ),
        ]

        db.session.add_all(allowed_admin_ids)
        db.session.add_all(lands + programs + faqs + inquiries)
        db.session.commit()

        print("Database seeded successfully.")
        print("Project: ATFEP - AgriTech Farming Expansion Program")
        print(f"Superuser company ID: {app.config['SUPERUSER_COMPANY_ID']}")
        print(f"Authorized admin IDs: {', '.join(app.config['BOOTSTRAP_ADMIN_IDS'])}")
        print("Passwords are intentionally empty until set through /setup-password.")
        print("Suggested demo flow: open /setup-password, set a password for SUPER001, then login at /admin/login.")


if __name__ == "__main__":
    seed_data()
