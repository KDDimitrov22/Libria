"""Editable catalogue metadata. Aggregate rating fields are reader-owned."""
import re
from urllib.parse import urlsplit

from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, SelectMultipleField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp, ValidationError

from ai.computer_vision.readers import isbn13


def clean(value):
    return value.strip() if isinstance(value, str) else value


class BookForm(FlaskForm):
    title = StringField("Title", filters=[clean], validators=[DataRequired(), Length(max=500)])
    authors = SelectMultipleField("Authors", coerce=int)
    genres = SelectMultipleField("Genres", coerce=int)
    isbn = StringField("ISBN", filters=[clean], validators=[Optional(), Length(max=20)])
    publisher = StringField("Publisher", filters=[clean], validators=[Optional(), Length(max=255)])
    publication_year = IntegerField("Publication year", validators=[Optional(), NumberRange(1, 9999)])
    description = TextAreaField("Description", filters=[clean], validators=[Optional(), Length(max=20000)])
    cover_image_url = StringField("Cover image URL", filters=[clean], validators=[Optional(), Length(max=2048)])

    def validate_isbn(self, field):
        if not isbn13(field.data):
            raise ValidationError("Enter a valid ISBN-10 or ISBN-13.")
        field.data = re.sub(r"[\s-]", "", field.data.upper())

    def validate_cover_image_url(self, field):
        try:
            parts = urlsplit(field.data)
            valid = parts.scheme in {"http", "https"} and parts.hostname and not parts.username
        except ValueError:
            valid = False
        if not valid:
            raise ValidationError("Enter a full HTTP or HTTPS image URL.")


class AuthorForm(FlaskForm):
    name = StringField("Name", filters=[clean], validators=[DataRequired(), Length(max=255)])
    biography = TextAreaField("Biography", filters=[clean], validators=[Optional(), Length(max=20000)])


class GenreForm(FlaskForm):
    name = StringField("Name", filters=[clean], validators=[DataRequired(), Length(max=100)])
    slug = StringField("URL slug", filters=[clean], validators=[
        DataRequired(), Length(max=120), Regexp(r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        message="Use lowercase letters, digits and single hyphens.")
    ])
    parent_id = SelectField("Parent genre", coerce=int)
