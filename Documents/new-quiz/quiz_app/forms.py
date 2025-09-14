from datetime import datetime
from flask_wtf import FlaskForm
from wtforms import (
    StringField, PasswordField, SubmitField, TextAreaField,
    IntegerField, BooleanField, SelectField, SelectMultipleField, DateTimeField
)
from wtforms.validators import DataRequired, Length, Email, EqualTo, Optional, NumberRange


class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=150)])
    email = StringField('Email', validators=[Optional(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')


class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=150)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6, max=128)])
    remember = BooleanField('Remember me')
    submit = SubmitField('Login')


class QuizCreateForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=2000)])
    duration_minutes = IntegerField('Duration (minutes)', validators=[Optional(), NumberRange(min=1, max=1000)])
    start_time = DateTimeField('Start Time (YYYY-mm-dd HH:MM)', validators=[Optional()], format='%Y-%m-%d %H:%M')
    end_time = DateTimeField('End Time (YYYY-mm-dd HH:MM)', validators=[Optional()], format='%Y-%m-%d %H:%M')
    submit = SubmitField('Create')


class EditQuizForm(QuizCreateForm):
    is_active = BooleanField('Active')
    submit = SubmitField('Update')


class QuestionForm(FlaskForm):
    question_type = SelectField('Type', choices=[('mcq', 'Multiple Choice'), ('tf', 'True/False')], validators=[DataRequired()])
    text = TextAreaField('Question Text', validators=[DataRequired(), Length(max=2000)])
    option_a = StringField('Option A', validators=[Optional(), Length(max=255)])
    option_b = StringField('Option B', validators=[Optional(), Length(max=255)])
    option_c = StringField('Option C', validators=[Optional(), Length(max=255)])
    option_d = StringField('Option D', validators=[Optional(), Length(max=255)])
    correct_answer = SelectField('Correct Answer', choices=[('A','A'),('B','B'),('C','C'),('D','D'),('True','True'),('False','False')], validators=[DataRequired()])
    points = IntegerField('Points', default=1, validators=[Optional(), NumberRange(min=1, max=100)])
    submit = SubmitField('Add Question')


class AssignQuizForm(FlaskForm):
    students = SelectMultipleField('Assign to Students', choices=[], coerce=str)
    submit = SubmitField('Save Assignments')
