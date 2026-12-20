from flask_wtf import FlaskForm
from wtforms import SubmitField, StringField, PasswordField
from wtforms.fields import EmailField
from wtforms.validators import DataRequired, Regexp


class RegisterForm(FlaskForm):
    email = EmailField('Email', validators=[
        DataRequired(message="Укажите email"),
        Regexp(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", message="Введите email в формате name@example.com"),
    ])
    password = PasswordField('Password', validators=[DataRequired()])
    password_again = PasswordField('Repeat password', validators=[DataRequired()])
    surname = StringField('Surname', validators=[DataRequired()])
    name = StringField('Name', validators=[DataRequired()])
    username = StringField('Username', validators=[DataRequired()])
    submit = SubmitField('Submit')

