from datetime import UTC, date, datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


def utcnow():
    return datetime.now(UTC).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=True)
    role = db.Column(db.String(50), nullable=False, default="admin")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return bool(self.password_hash) and check_password_hash(self.password_hash, password)


class AllowedAdminID(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.String(80), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_by = db.relationship("User", foreign_keys=[created_by_user_id])


class Land(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    district = db.Column(db.String(120), nullable=False)
    province = db.Column(db.String(120), nullable=False)
    size_acres = db.Column(db.Float, nullable=False)
    price_pkr = db.Column(db.Integer, nullable=False)
    soil_type = db.Column(db.String(120), nullable=False)
    water_source = db.Column(db.String(120), nullable=False)
    crop_suitability = db.Column(db.String(255), nullable=False, default="")
    status = db.Column(db.String(40), nullable=False, default="Available")
    summary = db.Column(db.Text, nullable=False)
    featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Program(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(40), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    summary = db.Column(db.Text, nullable=False)
    eligibility = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class FAQ(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(255), nullable=False)
    answer = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Inquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    land_id = db.Column(db.Integer, db.ForeignKey("land.id", ondelete="SET NULL"), nullable=True)
    land = db.relationship("Land", backref=db.backref("inquiries", passive_deletes=True))
    resolved = db.Column(db.Boolean, nullable=False, default=False)
    ai_category = db.Column(db.String(80), nullable=True)
    ai_priority = db.Column(db.String(40), nullable=True)
    ai_summary = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


def _parse_legacy_date(raw_value):
    if isinstance(raw_value, date):
        return raw_value
    if not raw_value:
        return None

    value = str(raw_value).strip()
    for pattern in ("%Y-%m-%d", "%B %Y", "%b %Y", "%d %B %Y", "%d %b %Y"):
        try:
            parsed = datetime.strptime(value, pattern)
            if pattern in {"%B %Y", "%b %Y"}:
                return date(parsed.year, parsed.month, 1)
            return parsed.date()
        except ValueError:
            continue
    return None


def _rebuild_user_table(connection):
    inspector = inspect(connection)
    existing_columns = {column["name"] for column in inspector.get_columns("user")}
    select_parts = [
        "id",
        "company_id" if "company_id" in existing_columns else "NULL AS company_id",
        "username" if "username" in existing_columns else "NULL AS username",
        "password" if "password" in existing_columns else "NULL AS password",
        "password_hash" if "password_hash" in existing_columns else "NULL AS password_hash",
        "role" if "role" in existing_columns else "NULL AS role",
        "created_at" if "created_at" in existing_columns else "NULL AS created_at",
    ]
    user_rows = connection.execute(
        text(
            f"""
            SELECT {", ".join(select_parts)}
            FROM user
            """
        )
    ).mappings().all()

    connection.execute(text("DROP TABLE IF EXISTS user__backup"))
    connection.execute(text("ALTER TABLE user RENAME TO user__backup"))
    connection.execute(
        text(
            """
            CREATE TABLE user (
                id INTEGER NOT NULL PRIMARY KEY,
                company_id VARCHAR(80) NOT NULL UNIQUE,
                password_hash VARCHAR(255),
                role VARCHAR(50) NOT NULL DEFAULT 'admin',
                created_at DATETIME NOT NULL
            )
            """
        )
    )

    for row in user_rows:
        company_id = (row["company_id"] or row["username"] or "").strip()
        password_hash = row["password_hash"] or row["password"]
        if not company_id:
            continue
        connection.execute(
            text(
                """
                INSERT INTO user (id, company_id, password_hash, role, created_at)
                VALUES (:id, :company_id, :password_hash, :role, :created_at)
                """
            ),
            {
                "id": row["id"],
                "company_id": company_id,
                "password_hash": password_hash or None,
                "role": row["role"] or "admin",
                "created_at": row["created_at"] or utcnow(),
            },
        )


def _rebuild_program_table(connection):
    inspector = inspect(connection)
    existing_columns = {column["name"] for column in inspector.get_columns("program")}
    select_parts = [
        "id",
        "title" if "title" in existing_columns else "NULL AS title",
        "category" if "category" in existing_columns else "NULL AS category",
        "status" if "status" in existing_columns else "NULL AS status",
        "start_date" if "start_date" in existing_columns else "NULL AS start_date",
        "end_date" if "end_date" in existing_columns else "NULL AS end_date",
        "summary" if "summary" in existing_columns else "NULL AS summary",
        "eligibility" if "eligibility" in existing_columns else "NULL AS eligibility",
        "created_at" if "created_at" in existing_columns else "NULL AS created_at",
    ]
    program_rows = connection.execute(
        text(
            f"""
            SELECT {", ".join(select_parts)}
            FROM program
            """
        )
    ).mappings().all()

    connection.execute(text("DROP TABLE IF EXISTS program__backup"))
    connection.execute(text("ALTER TABLE program RENAME TO program__backup"))
    connection.execute(
        text(
            """
            CREATE TABLE program (
                id INTEGER NOT NULL PRIMARY KEY,
                title VARCHAR(150) NOT NULL,
                category VARCHAR(80) NOT NULL,
                status VARCHAR(40) NOT NULL,
                start_date DATE NOT NULL,
                end_date DATE NOT NULL,
                summary TEXT NOT NULL,
                eligibility VARCHAR(255) NOT NULL,
                created_at DATETIME NOT NULL
            )
            """
        )
    )

    for row in program_rows:
        start_date = _parse_legacy_date(row["start_date"])
        end_date = _parse_legacy_date(row["end_date"])
        if not all(
            [
                row["title"],
                row["category"],
                row["status"],
                start_date,
                end_date,
                row["summary"],
                row["eligibility"],
            ]
        ):
            continue
        connection.execute(
            text(
                """
                INSERT INTO program (
                    id,
                    title,
                    category,
                    status,
                    start_date,
                    end_date,
                    summary,
                    eligibility,
                    created_at
                )
                VALUES (
                    :id,
                    :title,
                    :category,
                    :status,
                    :start_date,
                    :end_date,
                    :summary,
                    :eligibility,
                    :created_at
                )
                """
            ),
            {
                "id": row["id"],
                "title": row["title"],
                "category": row["category"],
                "status": row["status"],
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "summary": row["summary"],
                "eligibility": row["eligibility"],
                "created_at": row["created_at"] or utcnow(),
            },
        )


def _normalize_inquiry_foreign_keys(connection):
    connection.execute(text("UPDATE inquiry SET land_id = NULL WHERE land_id = 0"))


def _ensure_column(connection, table_name, column_name, definition):
    columns = {column["name"] for column in inspect(connection).get_columns(table_name)}
    if column_name not in columns:
        connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"))


def _backfill_land_crop_suitability(connection):
    crop_defaults = {
        "Yazman Land": "Date palm, wheat, fodder",
        "Fort Abbas Land": "Wheat, mustard, fodder",
        "Khanpur Land": "Cotton, wheat, sugarcane",
        "Bahawalnagar Land": "Wheat, sunflower, vegetables",
        "Yazman Orchard Land": "Date palm, orchard crops, guava",
        "Fort Abbas Farm": "Wheat, fodder, pulses",
        "Rahim Yar Khan Land": "Cotton, wheat, mixed rotation",
    }
    for title, crops in crop_defaults.items():
        connection.execute(
            text(
                """
                UPDATE land
                SET crop_suitability = :crops
                WHERE title = :title
                    AND (crop_suitability IS NULL OR TRIM(crop_suitability) = '')
                """
            ),
            {"title": title, "crops": crops},
        )


def _backfill_allowed_admin_ids(connection, superuser_company_id):
    admin_rows = connection.execute(
        text(
            """
            SELECT company_id
            FROM user
            WHERE role = 'admin'
            """
        )
    ).mappings().all()

    for row in admin_rows:
        company_id = (row["company_id"] or "").strip()
        if not company_id or company_id == superuser_company_id:
            continue
        connection.execute(
            text(
                """
                INSERT OR IGNORE INTO allowed_admin_id (company_id, created_at, created_by_user_id)
                VALUES (:company_id, :created_at, NULL)
                """
            ),
            {"company_id": company_id, "created_at": utcnow()},
        )


def ensure_core_schema(superuser_company_id):
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())

    with db.engine.begin() as connection:
        if "about" in tables:
            connection.execute(text("DROP TABLE about"))

        if "user" in tables:
            user_columns = {column["name"]: column for column in inspector.get_columns("user")}
            user_needs_rebuild = (
                "company_id" not in user_columns
                or "password_hash" not in user_columns
                or "password" in user_columns
                or "username" in user_columns
                or user_columns["company_id"]["nullable"]
            )
            if user_needs_rebuild:
                _rebuild_user_table(connection)

        if "program" in tables:
            program_columns = {
                column["name"]: column for column in inspector.get_columns("program")
            }
            start_type = str(program_columns.get("start_date", {}).get("type", "")).upper()
            end_type = str(program_columns.get("end_date", {}).get("type", "")).upper()
            if "DATE" not in start_type or "DATE" not in end_type:
                _rebuild_program_table(connection)

        if "inquiry" in tables:
            _normalize_inquiry_foreign_keys(connection)
            _ensure_column(connection, "inquiry", "ai_category", "VARCHAR(80)")
            _ensure_column(connection, "inquiry", "ai_priority", "VARCHAR(40)")
            _ensure_column(connection, "inquiry", "ai_summary", "VARCHAR(255)")

        if "land" in tables:
            _ensure_column(connection, "land", "crop_suitability", "VARCHAR(255) NOT NULL DEFAULT ''")
            _backfill_land_crop_suitability(connection)

        if "allowed_admin_id" in set(inspect(connection).get_table_names()):
            _backfill_allowed_admin_ids(connection, superuser_company_id)


def ensure_superuser(superuser_company_id):
    superuser = User.query.filter_by(company_id=superuser_company_id).first()
    if not superuser:
        db.session.add(User(company_id=superuser_company_id, role="superuser"))
    elif superuser.role != "superuser":
        superuser.role = "superuser"
    db.session.commit()


def user_is_authorized_admin(user):
    if not user:
        return False
    if user.role == "superuser":
        return True
    if user.role != "admin":
        return False
    return (
        db.session.query(AllowedAdminID.id)
        .filter_by(company_id=user.company_id)
        .first()
        is not None
    )
