"""CSRF-protected forms for authentication and profile management."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, EqualTo, Length, Optional, ValidationError

from utils.validators import normalize_email, normalize_username, validate_password


def valid_email(_: FlaskForm, field: StringField) -> None:
    """Adapt the shared email validator to WTForms."""
    try:
        normalize_email(field.data)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


def valid_username(_: FlaskForm, field: StringField) -> None:
    """Adapt the shared username validator to WTForms."""
    try:
        normalize_username(field.data)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


def valid_password(_: FlaskForm, field: PasswordField) -> None:
    """Adapt the shared password policy to WTForms."""
    try:
        validate_password(field.data)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


class RegistrationForm(FlaskForm):
    """Account-creation form."""

    username = StringField("Username", validators=[DataRequired(), valid_username])
    email = StringField("Email address", validators=[DataRequired(), valid_email])
    password = PasswordField("Password", validators=[DataRequired(), valid_password])
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    """Sign-in form."""

    email = StringField("Email address", validators=[DataRequired(), valid_email])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign in")


class ProfileForm(FlaskForm):
    """Editable public profile details."""

    first_name = StringField("First name", validators=[Optional(), Length(max=100)])
    last_name = StringField("Last name", validators=[Optional(), Length(max=100)])
    bio = TextAreaField("About me", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Save profile")
