from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)


def _strip_filter(value):
    return value.strip() if isinstance(value, str) else value


class LoginForm(FlaskForm):
    company_id = StringField(
        "Company ID",
        validators=[DataRequired(), Length(max=80)],
        filters=[_strip_filter],
    )
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign In")


class SetupPasswordForm(FlaskForm):
    company_id = StringField(
        "Company ID",
        validators=[DataRequired(), Length(max=80)],
        filters=[_strip_filter],
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Set Password")


class ContactForm(FlaskForm):
    name = StringField(
        "Name",
        validators=[DataRequired(), Length(max=120)],
        filters=[_strip_filter],
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=120)],
        filters=[_strip_filter],
    )
    message = TextAreaField(
        "Message",
        validators=[DataRequired(), Length(min=10)],
        filters=[_strip_filter],
    )
    land_id = SelectField("Related Land", coerce=int, validators=[Optional()])
    submit = SubmitField("Send Inquiry")


class AIAssistantForm(FlaskForm):
    budget_max = IntegerField("Maximum Budget (PKR)", validators=[Optional(), NumberRange(min=1)])
    district = StringField("Preferred District", validators=[Optional(), Length(max=120)], filters=[_strip_filter])
    crop = StringField("Crop Interest", validators=[Optional(), Length(max=120)], filters=[_strip_filter])
    min_size = FloatField("Minimum Size (Acres)", validators=[Optional(), NumberRange(min=1)])
    water_source = StringField("Water Preference", validators=[Optional(), Length(max=120)], filters=[_strip_filter])
    submit = SubmitField("Find Best Matches")


class LandForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=120)], filters=[_strip_filter])
    district = StringField("District", validators=[DataRequired(), Length(max=120)], filters=[_strip_filter])
    province = StringField("Province", validators=[DataRequired(), Length(max=120)], filters=[_strip_filter])
    size_acres = FloatField("Size (Acres)", validators=[DataRequired(), NumberRange(min=1)])
    price_pkr = IntegerField("Price (PKR)", validators=[DataRequired(), NumberRange(min=1)])
    soil_type = StringField("Soil Type", validators=[DataRequired(), Length(max=120)], filters=[_strip_filter])
    water_source = StringField(
        "Water Source", validators=[DataRequired(), Length(max=120)], filters=[_strip_filter]
    )
    crop_suitability = StringField(
        "Suitable Crops",
        validators=[DataRequired(), Length(max=255)],
        filters=[_strip_filter],
    )
    status = SelectField(
        "Status",
        choices=[("Available", "Available"), ("Reserved", "Reserved"), ("Under Review", "Under Review")],
    )
    summary = TextAreaField(
        "Summary", validators=[DataRequired(), Length(min=20)], filters=[_strip_filter]
    )
    featured = BooleanField("Featured")
    submit = SubmitField("Save Land")


class ProgramForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=150)], filters=[_strip_filter])
    category = StringField("Category", validators=[DataRequired(), Length(max=80)], filters=[_strip_filter])
    status = SelectField(
        "Status",
        choices=[
            ("Ongoing", "Ongoing"),
            ("Upcoming", "Upcoming"),
            ("Completed", "Completed"),
        ],
    )
    start_date = DateField("Start Date", validators=[DataRequired()], format="%Y-%m-%d")
    end_date = DateField("End Date", validators=[DataRequired()], format="%Y-%m-%d")
    eligibility = StringField(
        "Eligibility", validators=[DataRequired(), Length(max=255)], filters=[_strip_filter]
    )
    summary = TextAreaField(
        "Summary", validators=[DataRequired(), Length(min=20)], filters=[_strip_filter]
    )
    submit = SubmitField("Save Program")

    def validate_end_date(self, field):
        if self.start_date.data and field.data and field.data < self.start_date.data:
            raise ValidationError("End date must be on or after the start date.")


class FAQForm(FlaskForm):
    question = StringField("Question", validators=[DataRequired(), Length(max=255)], filters=[_strip_filter])
    answer = TextAreaField(
        "Answer", validators=[DataRequired(), Length(min=15)], filters=[_strip_filter]
    )
    category = SelectField(
        "Category",
        choices=[("General", "General"), ("Farming", "Farming"), ("Support", "Support")],
    )
    featured = BooleanField("Featured")
    submit = SubmitField("Save FAQ")


class AdminIDForm(FlaskForm):
    company_id = StringField(
        "Company ID",
        validators=[DataRequired(), Length(max=80)],
        filters=[_strip_filter],
    )
    submit = SubmitField("Add Admin ID")
