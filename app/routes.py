import json
import math
import smtplib
from email.message import EmailMessage
from functools import wraps

from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import or_

from . import csrf
from .forms import (
    AIAssistantForm,
    AdminIDForm,
    ContactForm,
    FAQForm,
    LandForm,
    LoginForm,
    ProgramForm,
    SetupPasswordForm,
)
from .models import AllowedAdminID, FAQ, Inquiry, Land, Program, User, db, user_is_authorized_admin
from .translations import get_dynamic_translations, get_page_translations


ABOUT_CONTENT = {
    "heading": "Southern Punjab agricultural support for Cholistan, Rohi, Yazman, Fort Abbas, and Khanpur",
    "body": (
        "ATFEP (AgriTech Farming Expansion Program) specializes in curated agricultural land information for Bahawalpur, Bahawalnagar, and Rahim Yar Khan, "
        "with special focus on Cholistan and Rohi areas including Yazman, Fort Abbas, and Khanpur for farmers seeking "
        "reliable, region-specific support in Southern Punjab's distinct climatic and soil conditions."
    ),
    "mission": "Support Southern Punjab farmers with timely agricultural information centered on Bahawalpur, Bahawalnagar, Rahim Yar Khan, and their desert-edge farming communities.",
    "vision": "Promote informed land decisions and sustainable farm growth across Cholistan, Rohi, Yazman, Fort Abbas, and Khanpur.",
}

RECOMMENDATION_SYSTEM_INSTRUCTIONS = """
You are the ATFEP smart land advisor for Southern Punjab.
You receive user preferences and shortlisted land matches from the portal.
Write a concise recommendation summary in plain language.
Only use the supplied data and reasons.
Do not invent facts, crops, prices, or guarantees.
""".strip()

INQUIRY_TRIAGE_SYSTEM_INSTRUCTIONS = """
You classify ATFEP farmer inquiries for admin review.
Return strict JSON with keys: category, priority, summary.
Categories must be one of: land inquiry, program inquiry, irrigation, crop guidance, women support, general support.
Priority must be one of: low, medium, high.
Summary must be under 140 characters.
Base the result only on the supplied inquiry text and related land title.
""".strip()

URDU_TRANSLATION_SYSTEM_INSTRUCTIONS = """
You translate ATFEP portal interface and farming content into natural Urdu.
Return strict JSON only, as an object where each key is the exact source text and each value is its Urdu translation.
Preserve names, ATFEP, place names, numbers, dates, units, prices, email addresses, and URLs.
Do not add explanations, markdown, or extra keys.
""".strip()


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not user_is_authorized_admin(current_user):
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def superuser_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "superuser":
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def _find_account_for_setup(company_id):
    if company_id == current_app.config["SUPERUSER_COMPANY_ID"]:
        return User.query.filter_by(company_id=company_id, role="superuser").first()

    allowed_id = AllowedAdminID.query.filter_by(company_id=company_id).first()
    if not allowed_id:
        return None

    user = User.query.filter_by(company_id=company_id).first()
    if user and user.role != "admin":
        return None
    if not user:
        user = User(company_id=company_id, role="admin")
        db.session.add(user)
        db.session.flush()
    return user


def send_inquiry_email(name, email, message, land_title=None):
    username = current_app.config.get("MAIL_USERNAME")
    password = current_app.config.get("MAIL_PASSWORD")
    if not username or not password:
        return False, "Inquiry saved for admin review. Email delivery is not enabled in this local setup."

    msg = EmailMessage()
    msg["Subject"] = f"ATFEP Inquiry from {name}"
    msg["From"] = username
    msg["To"] = current_app.config["MAIL_RECIPIENT"]
    land_line = land_title or "General inquiry"
    msg.set_content(
        f"Name: {name}\nEmail: {email}\nLand/Topic: {land_line}\n\nMessage:\n{message}"
    )

    try:
        with smtplib.SMTP(
            current_app.config["MAIL_SERVER"], current_app.config["MAIL_PORT"]
        ) as server:
            if current_app.config.get("MAIL_USE_TLS", True):
                server.starttls()
            server.login(username, password)
            server.send_message(msg)
        return True, "Inquiry email sent successfully."
    except Exception:
        return False, "Inquiry saved, but email delivery could not be completed."


def _get_openai_client():
    api_key = current_app.config.get("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI
    except ImportError:
        return None

    return OpenAI(api_key=api_key)


def _parse_json_object(text):
    raw_text = (text or "").strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").strip()
        if raw_text.lower().startswith("json"):
            raw_text = raw_text[4:].strip()
    parsed = json.loads(raw_text)
    return parsed if isinstance(parsed, dict) else {}


def translate_texts_to_urdu(texts):
    clean_texts = []
    seen = set()
    for text in texts:
        normalized = str(text or "").strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        clean_texts.append(normalized[:500])

    if not clean_texts:
        return {}

    known_translations = get_dynamic_translations()
    translations = {
        text: known_translations[text]
        for text in clean_texts
        if text in known_translations
    }
    missing_texts = [text for text in clean_texts if text not in translations]
    if not missing_texts:
        return translations

    client = _get_openai_client()
    if not client:
        return translations

    try:
        response = client.responses.create(
            model=current_app.config.get("OPENAI_MODEL", "gpt-5"),
            reasoning={"effort": current_app.config.get("OPENAI_REASONING_EFFORT", "low")},
            instructions=URDU_TRANSLATION_SYSTEM_INSTRUCTIONS,
            input=json.dumps({"texts": missing_texts}, ensure_ascii=False),
        )
        ai_translations = _parse_json_object(response.output_text)
        for source_text in missing_texts:
            translated_text = str(ai_translations.get(source_text, "")).strip()
            if translated_text:
                translations[source_text] = translated_text
    except Exception:
        pass

    return translations


def _normalize_text(value):
    return (value or "").strip().lower()


def _split_crops(value):
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def _match_crop(land, crop):
    crop_text = _normalize_text(crop)
    if not crop_text:
        return False
    crop_targets = ", ".join(_split_crops(land.crop_suitability))
    haystack = f"{crop_targets} {land.summary}".lower()
    return crop_text in haystack


def recommend_lands(preferences):
    matches = []
    district_pref = _normalize_text(preferences.get("district"))
    crop_pref = _normalize_text(preferences.get("crop"))
    water_pref = _normalize_text(preferences.get("water_source"))
    budget_max = preferences.get("budget_max")
    min_size = preferences.get("min_size")

    for land in Land.query.order_by(Land.featured.desc(), Land.created_at.desc()).all():
        if land.status != "Available":
            continue

        score = 10
        reasons = []

        if budget_max:
            if land.price_pkr <= budget_max:
                score += 25
                reasons.append(f"within the budget of PKR {budget_max:,}")
            else:
                score -= 15

        if min_size:
            if land.size_acres >= min_size:
                score += 20
                reasons.append(f"meets the minimum size requirement of {min_size:g} acres")
            else:
                score -= 20

        if district_pref:
            if district_pref in land.district.lower():
                score += 30
                reasons.append(f"located in the preferred district of {land.district}")
            else:
                score -= 10

        if water_pref:
            if water_pref in land.water_source.lower():
                score += 20
                reasons.append(f"matches the requested water preference: {land.water_source}")
            else:
                score -= 5

        if crop_pref:
            if _match_crop(land, crop_pref):
                score += 35
                reasons.append(f"suited to {crop_pref} based on the listed crop profile")
            else:
                score -= 8

        if land.featured:
            score += 5

        if score > 0:
            matches.append({"land": land, "score": score, "reasons": reasons[:4]})

    matches.sort(key=lambda item: (item["score"], item["land"].featured, -item["land"].price_pkr), reverse=True)
    return matches[:3]


def _build_recommendation_summary_with_ai(preferences, matches):
    client = _get_openai_client()
    if not client or not matches:
        return None

    try:
        response = client.responses.create(
            model=current_app.config.get("OPENAI_MODEL", "gpt-5"),
            reasoning={"effort": current_app.config.get("OPENAI_REASONING_EFFORT", "low")},
            instructions=RECOMMENDATION_SYSTEM_INSTRUCTIONS,
            input=json.dumps(
                {
                    "preferences": preferences,
                    "matches": [
                        {
                            "title": item["land"].title,
                            "district": item["land"].district,
                            "price_pkr": item["land"].price_pkr,
                            "size_acres": item["land"].size_acres,
                            "water_source": item["land"].water_source,
                            "crop_suitability": item["land"].crop_suitability,
                            "reasons": item["reasons"],
                        }
                        for item in matches
                    ],
                }
            ),
        )
        return (response.output_text or "").strip() or None
    except Exception:
        return None


def classify_inquiry(name, message, land_title=None):
    message_text = _normalize_text(message)
    combined = f"{message_text} {_normalize_text(land_title)}"

    category = "general support"
    if any(keyword in combined for keyword in ["woman", "women", "female"]):
        category = "women support"
    elif any(keyword in combined for keyword in ["program", "eligibility", "training", "support"]):
        category = "program inquiry"
    elif any(keyword in combined for keyword in ["water", "irrigation", "canal"]):
        category = "irrigation"
    elif any(keyword in combined for keyword in ["cotton", "wheat", "crop", "soil", "date palm", "sugarcane"]):
        category = "crop guidance"
    elif land_title or any(keyword in combined for keyword in ["land", "plot", "acre", "price", "location"]):
        category = "land inquiry"

    priority = "medium"
    if any(keyword in combined for keyword in ["urgent", "immediately", "asap", "today"]):
        priority = "high"
    elif any(keyword in combined for keyword in ["information", "details", "guide", "share"]):
        priority = "low"

    summary = f"{name} asked about {category}."
    if land_title:
        summary = f"{name} asked about {land_title} and needs {category} support."
    summary = summary[:140]

    client = _get_openai_client()
    if not client:
        return {"category": category, "priority": priority, "summary": summary}

    try:
        response = client.responses.create(
            model=current_app.config.get("OPENAI_MODEL", "gpt-5"),
            reasoning={"effort": current_app.config.get("OPENAI_REASONING_EFFORT", "low")},
            instructions=INQUIRY_TRIAGE_SYSTEM_INSTRUCTIONS,
            input=json.dumps(
                {"name": name, "message": message, "related_land": land_title or ""}
            ),
        )
        parsed = json.loads((response.output_text or "").strip())
        if all(key in parsed for key in ("category", "priority", "summary")):
            return {
                "category": parsed["category"][:80],
                "priority": parsed["priority"][:40],
                "summary": parsed["summary"][:140],
            }
    except Exception:
        pass

    return {"category": category, "priority": priority, "summary": summary}


def home():
    featured_lands = (
        Land.query.order_by(Land.featured.desc(), Land.created_at.desc()).limit(4).all()
    )
    active_programs = (
        Program.query.filter_by(status="Ongoing")
        .order_by(Program.start_date.asc(), Program.created_at.desc())
        .limit(3)
        .all()
    )
    featured_faqs = (
        FAQ.query.filter_by(featured=True).order_by(FAQ.created_at.desc()).limit(4).all()
    )
    stats = {
        "lands": Land.query.count(),
        "programs": Program.query.count(),
        "inquiries": Inquiry.query.count(),
    }
    return render_template(
        "home.html",
        about=ABOUT_CONTENT,
        featured_lands=featured_lands,
        active_programs=active_programs,
        featured_faqs=featured_faqs,
        stats=stats,
        translations=get_page_translations("home"),
        dynamic_translations=get_dynamic_translations(),
    )


def lands():
    query = request.args.get("q", "").strip()
    province = request.args.get("province", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)

    land_query = Land.query
    if query:
        like_query = f"%{query}%"
        land_query = land_query.filter(
            or_(
                Land.title.ilike(like_query),
                Land.district.ilike(like_query),
                Land.soil_type.ilike(like_query),
            )
        )
    if province:
        land_query = land_query.filter(Land.province == province)

    per_page = 6
    total = land_query.count()
    total_pages = max(math.ceil(total / per_page), 1)
    if page > total_pages:
        page = total_pages

    items = (
        land_query.order_by(Land.featured.desc(), Land.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    provinces = [
        row[0]
        for row in db.session.query(Land.province).distinct().order_by(Land.province.asc()).all()
    ]

    return render_template(
        "lands.html",
        lands=items,
        provinces=provinces,
        query=query,
        province=province,
        page=page,
        total_pages=total_pages,
        translations=get_page_translations("lands"),
        dynamic_translations=get_dynamic_translations(),
    )


def land_detail(land_id):
    land = db.get_or_404(Land, land_id)
    related_lands = (
        Land.query.filter(
            Land.id != land.id,
            Land.status == "Available",
            or_(Land.district == land.district, Land.province == land.province),
        )
        .order_by(Land.featured.desc(), Land.created_at.desc())
        .limit(3)
        .all()
    )
    return render_template(
        "land_detail.html",
        land=land,
        related_lands=related_lands,
        translations=get_page_translations("lands"),
        dynamic_translations=get_dynamic_translations(),
    )


def programs():
    all_programs = Program.query.order_by(
        Program.start_date.desc(), Program.created_at.desc()
    ).all()
    ongoing = [program for program in all_programs if program.status == "Ongoing"]
    upcoming = [program for program in all_programs if program.status == "Upcoming"]
    completed = [program for program in all_programs if program.status == "Completed"]
    return render_template(
        "programs.html",
        programs=all_programs,
        ongoing=ongoing,
        upcoming=upcoming,
        completed=completed,
        translations=get_page_translations("programs"),
        dynamic_translations=get_dynamic_translations(),
    )


def program_detail(program_id):
    program = db.get_or_404(Program, program_id)
    related_programs = (
        Program.query.filter(Program.id != program.id, Program.category == program.category)
        .order_by(Program.start_date.desc(), Program.created_at.desc())
        .limit(3)
        .all()
    )
    return render_template(
        "program_detail.html",
        program=program,
        related_programs=related_programs,
        translations=get_page_translations("programs"),
        dynamic_translations=get_dynamic_translations(),
    )


def faq():
    faqs = FAQ.query.order_by(FAQ.featured.desc(), FAQ.created_at.desc()).all()
    categories = [
        row[0]
        for row in db.session.query(FAQ.category).distinct().order_by(FAQ.category.asc()).all()
    ]
    featured = FAQ.query.filter_by(featured=True).order_by(FAQ.created_at.desc()).limit(3).all()
    return render_template(
        "faq.html",
        faqs=faqs,
        categories=categories,
        featured=featured,
        translations=get_page_translations("faq"),
        dynamic_translations=get_dynamic_translations(),
    )


def contact():
    form = ContactForm()
    form.land_id.choices = [(0, "General Inquiry")] + [
        (land.id, land.title) for land in Land.query.order_by(Land.title).all()
    ]
    selected_land_id = request.args.get("land", type=int)
    if request.method == "GET" and selected_land_id:
        form.land_id.data = selected_land_id

    if form.validate_on_submit():
        selected_land = db.session.get(Land, form.land_id.data) if form.land_id.data else None
        triage = classify_inquiry(
            form.name.data,
            form.message.data,
            selected_land.title if selected_land else None,
        )
        inquiry = Inquiry(
            name=form.name.data,
            email=form.email.data.lower(),
            message=form.message.data,
            land=selected_land,
            ai_category=triage["category"],
            ai_priority=triage["priority"],
            ai_summary=triage["summary"],
        )
        db.session.add(inquiry)
        db.session.commit()

        sent, mail_message = send_inquiry_email(
            form.name.data,
            form.email.data,
            form.message.data,
            selected_land.title if selected_land else None,
        )
        flash("Inquiry submitted successfully.", "success")
        flash(
            f"AI triage: {triage['category']} | priority {triage['priority']}.",
            "success",
        )
        flash(mail_message, "success" if sent else "warning")
        return redirect(url_for("contact"))

    inquiries = Inquiry.query.order_by(Inquiry.created_at.desc()).limit(3).all()
    return render_template(
        "contact.html",
        form=form,
        inquiries=inquiries,
        support_email=current_app.config.get("SUPPORT_EMAIL", ""),
        translations=get_page_translations("contact"),
        dynamic_translations=get_dynamic_translations(),
    )


def measurements():
    conversions = [
        {"unit": "1 Acre", "pakistan": "8 Kanal", "metric": "43,560 sq ft", "common_use": "Medium field planning"},
        {"unit": "1 Kanal", "pakistan": "20 Marla", "metric": "5,445 sq ft", "common_use": "Farmhouse and irrigation blocks"},
        {"unit": "1 Marla", "pakistan": "272.25 sq ft", "metric": "25.29 sq m", "common_use": "Small plot calculations"},
        {"unit": "1 Hectare", "pakistan": "19.77 Kanal", "metric": "10,000 sq m", "common_use": "Government land records"},
    ]
    tips = [
        "Use acres for large farm comparisons across districts.",
        "Use kanal and marla when discussing local land records in Punjab and KP.",
        "Verify measurement standards before pricing because local practice can vary.",
        "Combine measurement checks with water access, road access, and soil health.",
    ]
    return render_template(
        "measurements.html",
        conversions=conversions,
        tips=tips,
        translations=get_page_translations("measurements"),
        dynamic_translations=get_dynamic_translations(),
    )


def ai_assistant():
    form = AIAssistantForm()
    recommendations = []
    recommendation_summary = None
    has_live_ai = bool(current_app.config.get("OPENAI_API_KEY"))

    if form.validate_on_submit():
        preferences = {
            "budget_max": form.budget_max.data,
            "district": form.district.data,
            "crop": form.crop.data,
            "min_size": form.min_size.data,
            "water_source": form.water_source.data,
        }
        recommendations = recommend_lands(preferences)
        recommendation_summary = _build_recommendation_summary_with_ai(
            preferences, recommendations
        )
        if not recommendations:
            flash("No available lands matched closely. Try broader filters for a better recommendation.", "warning")
    elif request.method == "POST":
        flash("Please add at least one recommendation preference.", "error")

    suggested_questions = [
        "Cotton farming in Rahim Yar Khan under a medium budget",
        "Canal-water land for wheat or mixed crops",
        "A smaller orchard-friendly plot in Yazman",
    ]

    return render_template(
        "ai_assistant.html",
        form=form,
        recommendations=recommendations,
        recommendation_summary=recommendation_summary,
        has_live_ai=has_live_ai,
        suggested_questions=suggested_questions,
        translations=get_page_translations("ai_assistant"),
        dynamic_translations=get_dynamic_translations(),
    )


def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(company_id=form.company_id.data).first()
        if user and user.check_password(form.password.data) and user_is_authorized_admin(user):
            login_user(user)
            flash("Welcome back.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid company ID or password.", "error")

    return render_template("login.html", form=form)


def setup_password():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = SetupPasswordForm()
    if form.validate_on_submit():
        user = _find_account_for_setup(form.company_id.data)
        if not user:
            flash("Company ID is not authorized for admin access.", "error")
        elif user.password_hash:
            flash("Password has already been set for this account.", "error")
        else:
            user.set_password(form.password.data)
            db.session.commit()
            flash("Password set successfully. You can now sign in.", "success")
            return redirect(url_for("admin_login"))

    return render_template("setup_password.html", form=form)


def admin_logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@login_required
@admin_required
def dashboard():
    land_form = LandForm(prefix="land")
    program_form = ProgramForm(prefix="program")
    faq_form = FAQForm(prefix="faq")
    admin_id_form = AdminIDForm(prefix="adminid")

    edit_land_id = request.args.get("edit_land", type=int)
    edit_program_id = request.args.get("edit_program", type=int)
    edit_faq_id = request.args.get("edit_faq", type=int)

    edit_land = db.session.get(Land, edit_land_id) if edit_land_id else None
    edit_program = db.session.get(Program, edit_program_id) if edit_program_id else None
    edit_faq = db.session.get(FAQ, edit_faq_id) if edit_faq_id else None

    if edit_land and request.method == "GET":
        land_form = LandForm(prefix="land", obj=edit_land)
    if edit_program and request.method == "GET":
        program_form = ProgramForm(prefix="program", obj=edit_program)
    if edit_faq and request.method == "GET":
        faq_form = FAQForm(prefix="faq", obj=edit_faq)

    stats = {
        "lands": Land.query.count(),
        "programs": Program.query.count(),
        "faqs": FAQ.query.count(),
        "inquiries": Inquiry.query.count(),
        "admin_ids": AllowedAdminID.query.count(),
    }

    inquiry_status = request.args.get("inquiry_status", "all").strip().lower()
    inquiry_priority = request.args.get("inquiry_priority", "all").strip().lower()
    inquiry_q = request.args.get("inquiry_q", "").strip()
    inquiry_query = Inquiry.query

    if inquiry_status == "open":
        inquiry_query = inquiry_query.filter_by(resolved=False)
    elif inquiry_status == "resolved":
        inquiry_query = inquiry_query.filter_by(resolved=True)

    if inquiry_priority in {"low", "medium", "high"}:
        inquiry_query = inquiry_query.filter(Inquiry.ai_priority == inquiry_priority)

    if inquiry_q:
        like_query = f"%{inquiry_q}%"
        inquiry_query = inquiry_query.filter(
            or_(
                Inquiry.name.ilike(like_query),
                Inquiry.email.ilike(like_query),
                Inquiry.message.ilike(like_query),
                Inquiry.ai_category.ilike(like_query),
                Inquiry.ai_summary.ilike(like_query),
            )
        )

    return render_template(
        "admin.html",
        stats=stats,
        land_form=land_form,
        program_form=program_form,
        faq_form=faq_form,
        admin_id_form=admin_id_form,
        allowed_admin_ids=AllowedAdminID.query.order_by(AllowedAdminID.company_id.asc()).all(),
        lands=Land.query.order_by(Land.created_at.desc()).all(),
        programs=Program.query.order_by(Program.start_date.desc(), Program.created_at.desc()).all(),
        faqs=FAQ.query.order_by(FAQ.created_at.desc()).all(),
        inquiries=inquiry_query.order_by(Inquiry.created_at.desc()).all(),
        inquiry_status=inquiry_status,
        inquiry_priority=inquiry_priority,
        inquiry_q=inquiry_q,
        edit_land=edit_land,
        edit_program=edit_program,
        edit_faq=edit_faq,
        superuser_company_id=current_app.config["SUPERUSER_COMPANY_ID"],
    )


@login_required
@superuser_required
def save_admin_id():
    form = AdminIDForm(prefix="adminid")
    if not form.validate_on_submit():
        flash("Please enter a valid company ID.", "error")
        return redirect(url_for("dashboard"))

    company_id = form.company_id.data
    if company_id == current_app.config["SUPERUSER_COMPANY_ID"]:
        flash("The superuser ID is managed separately and cannot be added here.", "error")
        return redirect(url_for("dashboard"))

    existing_allowed = AllowedAdminID.query.filter_by(company_id=company_id).first()
    if existing_allowed:
        flash("That company ID is already authorized.", "warning")
        return redirect(url_for("dashboard"))

    existing_user = User.query.filter_by(company_id=company_id).first()
    if existing_user and existing_user.role not in {"admin", "superuser"}:
        flash("This company ID already belongs to a non-admin account.", "error")
        return redirect(url_for("dashboard"))

    db.session.add(
        AllowedAdminID(company_id=company_id, created_by_user_id=current_user.id)
    )
    if existing_user and existing_user.role == "admin":
        existing_user.role = "admin"
    db.session.commit()
    flash("Admin company ID added.", "success")
    return redirect(url_for("dashboard"))


@login_required
@superuser_required
def delete_admin_id(allowed_id_id):
    allowed_id = db.get_or_404(AllowedAdminID, allowed_id_id)
    db.session.delete(allowed_id)
    db.session.commit()
    flash("Admin company ID removed. Any linked admin login is now revoked.", "success")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def save_land():
    form = LandForm(prefix="land")
    land_id = request.form.get("land_id", type=int)
    land = db.session.get(Land, land_id) if land_id else Land()
    if land_id and land is None:
        abort(404)

    if form.validate_on_submit():
        if not land_id:
            db.session.add(land)
        form.populate_obj(land)
        db.session.commit()
        flash("Land record saved.", "success")
    else:
        flash("Land form has validation errors.", "error")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def save_program():
    form = ProgramForm(prefix="program")
    program_id = request.form.get("program_id", type=int)
    program = db.session.get(Program, program_id) if program_id else Program()
    if program_id and program is None:
        abort(404)

    if form.validate_on_submit():
        if not program_id:
            db.session.add(program)
        form.populate_obj(program)
        db.session.commit()
        flash("Program record saved.", "success")
    else:
        flash("Program form has validation errors.", "error")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def save_faq():
    form = FAQForm(prefix="faq")
    faq_id = request.form.get("faq_id", type=int)
    faq_item = db.session.get(FAQ, faq_id) if faq_id else FAQ()
    if faq_id and faq_item is None:
        abort(404)

    if form.validate_on_submit():
        if not faq_id:
            db.session.add(faq_item)
        form.populate_obj(faq_item)
        db.session.commit()
        flash("FAQ record saved.", "success")
    else:
        flash("FAQ form has validation errors.", "error")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def delete_land(land_id):
    land = db.get_or_404(Land, land_id)
    Inquiry.query.filter_by(land_id=land.id).update({"land_id": None})
    db.session.delete(land)
    db.session.commit()
    flash("Land removed.", "success")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def delete_program(program_id):
    program = db.get_or_404(Program, program_id)
    db.session.delete(program)
    db.session.commit()
    flash("Program removed.", "success")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def delete_faq(faq_id):
    faq_item = db.get_or_404(FAQ, faq_id)
    db.session.delete(faq_item)
    db.session.commit()
    flash("FAQ removed.", "success")
    return redirect(url_for("dashboard"))


@login_required
@admin_required
def resolve_inquiry(inquiry_id):
    inquiry = db.get_or_404(Inquiry, inquiry_id)
    inquiry.resolved = True
    db.session.commit()
    flash("Inquiry marked as resolved.", "success")
    return redirect(url_for("dashboard"))


def admin_redirect():
    return redirect(url_for("dashboard"))


@csrf.exempt
def translate_urdu():
    payload = request.get_json(silent=True) or {}
    texts = payload.get("texts", [])
    if not isinstance(texts, list):
        return jsonify({"translations": {}}), 400

    translations = translate_texts_to_urdu(texts[:80])
    return jsonify(
        {
            "translations": translations,
            "live_ai": bool(current_app.config.get("OPENAI_API_KEY")),
        }
    )


def init_app(app):
    app.add_url_rule("/", "home", home)
    app.add_url_rule("/ai-assistant", "ai_assistant", ai_assistant, methods=["GET", "POST"])
    app.add_url_rule("/lands", "lands", lands)
    app.add_url_rule("/lands/<int:land_id>", "land_detail", land_detail)
    app.add_url_rule("/programs", "programs", programs)
    app.add_url_rule("/programs/<int:program_id>", "program_detail", program_detail)
    app.add_url_rule("/faq", "faq", faq)
    app.add_url_rule("/contact", "contact", contact, methods=["GET", "POST"])
    app.add_url_rule("/measurements", "measurements", measurements)
    app.add_url_rule("/api/translations/urdu", "translate_urdu", translate_urdu, methods=["POST"])
    app.add_url_rule("/admin/login", "admin_login", admin_login, methods=["GET", "POST"])
    app.add_url_rule("/setup-password", "setup_password", setup_password, methods=["GET", "POST"])
    app.add_url_rule("/admin/logout", "admin_logout", admin_logout)
    app.add_url_rule("/dashboard", "dashboard", dashboard, methods=["GET", "POST"])
    app.add_url_rule("/admin", "admin", admin_redirect)
    app.add_url_rule("/admin/company-ids/save", "save_admin_id", save_admin_id, methods=["POST"])
    app.add_url_rule(
        "/admin/company-ids/delete/<int:allowed_id_id>",
        "delete_admin_id",
        delete_admin_id,
        methods=["POST"],
    )
    app.add_url_rule("/admin/land/save", "save_land", save_land, methods=["POST"])
    app.add_url_rule("/admin/program/save", "save_program", save_program, methods=["POST"])
    app.add_url_rule("/admin/faq/save", "save_faq", save_faq, methods=["POST"])
    app.add_url_rule("/admin/land/delete/<int:land_id>", "delete_land", delete_land, methods=["POST"])
    app.add_url_rule("/admin/program/delete/<int:program_id>", "delete_program", delete_program, methods=["POST"])
    app.add_url_rule("/admin/faq/delete/<int:faq_id>", "delete_faq", delete_faq, methods=["POST"])
    app.add_url_rule(
        "/admin/inquiry/<int:inquiry_id>/resolve",
        "resolve_inquiry",
        resolve_inquiry,
        methods=["POST"],
    )
