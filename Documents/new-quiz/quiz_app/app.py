import os
import sys
from datetime import datetime, timedelta

from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

# Ensure local imports resolve when running from project root
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from models import db, User, Quiz, Question, QuizAttempt, AttemptAnswer, QuizAssignment
from forms import (
    RegisterForm, LoginForm, QuizCreateForm, QuestionForm,
    AssignQuizForm, EditQuizForm
)


def create_app():
    app = Flask(__name__, static_folder=os.path.join(BASE_DIR, 'static'), template_folder=os.path.join(BASE_DIR, 'templates'))
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-this-in-production')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'db.sqlite3')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = 'login'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    with app.app_context():
        db.create_all()
        _ensure_default_admin()

    # --------- Routes ---------

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            if current_user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('student_dashboard'))
        return render_template('landing.html')

    # --- Authentication ---
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('index'))
        form = RegisterForm()
        if form.validate_on_submit():
            if User.query.filter((User.username == form.username.data) | (User.email == form.email.data)).first():
                flash('Username or email already exists', 'danger')
            else:
                user = User(
                    username=form.username.data.strip(),
                    email=form.email.data.strip(),
                    role='student'
                )
                user.password_hash = generate_password_hash(form.password.data)
                db.session.add(user)
                db.session.commit()
                flash('Registration successful. Please log in.', 'success')
                return redirect(url_for('login'))
        return render_template('register.html', form=form)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('index'))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data.strip()).first()
            if user and check_password_hash(user.password_hash, form.password.data):
                login_user(user, remember=form.remember.data)
                flash('Logged in successfully', 'success')
                next_page = request.args.get('next')
                return redirect(next_page or url_for('index'))
            flash('Invalid credentials', 'danger')
        return render_template('login.html', form=form)

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('Logged out successfully', 'success')
        return redirect(url_for('login'))

    # --- Admin ---
    @app.route('/admin')
    @login_required
    def admin_dashboard():
        _require_admin()
        quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
        return render_template('admin/dashboard.html', quizzes=quizzes)

    @app.route('/admin/quizzes/create', methods=['GET', 'POST'])
    @login_required
    def create_quiz():
        _require_admin()
        form = QuizCreateForm()
        if form.validate_on_submit():
            quiz = Quiz(
                title=form.title.data.strip(),
                description=form.description.data.strip(),
                duration_minutes=form.duration_minutes.data or None,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                is_active=True
            )
            db.session.add(quiz)
            db.session.commit()
            flash('Quiz created', 'success')
            return redirect(url_for('admin_dashboard'))
        return render_template('admin/quiz_form.html', form=form, mode='create')

    @app.route('/admin/quizzes/<int:quiz_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_quiz(quiz_id):
        _require_admin()
        quiz = Quiz.query.get_or_404(quiz_id)
        form = EditQuizForm(obj=quiz)
        if form.validate_on_submit():
            quiz.title = form.title.data.strip()
            quiz.description = form.description.data.strip()
            quiz.duration_minutes = form.duration_minutes.data or None
            quiz.start_time = form.start_time.data
            quiz.end_time = form.end_time.data
            quiz.is_active = form.is_active.data
            db.session.commit()
            flash('Quiz updated', 'success')
            return redirect(url_for('admin_dashboard'))
        return render_template('admin/quiz_form.html', form=form, mode='edit')

    @app.route('/admin/quizzes/<int:quiz_id>/delete', methods=['POST'])
    @login_required
    def delete_quiz(quiz_id):
        _require_admin()
        quiz = Quiz.query.get_or_404(quiz_id)
        # delete child records
        AttemptAnswer.query.filter(AttemptAnswer.attempt_id.in_(db.session.query(QuizAttempt.id).filter_by(quiz_id=quiz.id))).delete(synchronize_session=False)
        QuizAttempt.query.filter_by(quiz_id=quiz.id).delete()
        Question.query.filter_by(quiz_id=quiz.id).delete()
        QuizAssignment.query.filter_by(quiz_id=quiz.id).delete()
        db.session.delete(quiz)
        db.session.commit()
        flash('Quiz deleted', 'success')
        return redirect(url_for('admin_dashboard'))

    @app.route('/admin/quizzes/<int:quiz_id>/questions', methods=['GET', 'POST'])
    @login_required
    def manage_questions(quiz_id):
        _require_admin()
        quiz = Quiz.query.get_or_404(quiz_id)
        form = QuestionForm()
        if form.validate_on_submit():
            q = Question(
                quiz_id=quiz.id,
                text=form.text.data.strip(),
                question_type=form.question_type.data,
                option_a=form.option_a.data.strip() if form.option_a.data else None,
                option_b=form.option_b.data.strip() if form.option_b.data else None,
                option_c=form.option_c.data.strip() if form.option_c.data else None,
                option_d=form.option_d.data.strip() if form.option_d.data else None,
                correct_answer=form.correct_answer.data,
                points=form.points.data or 1
            )
            db.session.add(q)
            db.session.commit()
            flash('Question added', 'success')
            return redirect(url_for('manage_questions', quiz_id=quiz.id))
        questions = Question.query.filter_by(quiz_id=quiz.id).order_by(Question.id.asc()).all()
        return render_template('admin/questions.html', quiz=quiz, form=form, questions=questions)

    @app.route('/admin/questions/<int:question_id>/delete', methods=['POST'])
    @login_required
    def delete_question(question_id):
        _require_admin()
        q = Question.query.get_or_404(question_id)
        quiz_id = q.quiz_id
        AttemptAnswer.query.filter_by(question_id=q.id).delete()
        db.session.delete(q)
        db.session.commit()
        flash('Question deleted', 'success')
        return redirect(url_for('manage_questions', quiz_id=quiz_id))

    @app.route('/admin/quizzes/<int:quiz_id>/assign', methods=['GET', 'POST'])
    @login_required
    def assign_quiz(quiz_id):
        _require_admin()
        quiz = Quiz.query.get_or_404(quiz_id)
        students = User.query.filter_by(role='student').order_by(User.username.asc()).all()
        current_assignees = {a.user_id for a in QuizAssignment.query.filter_by(quiz_id=quiz.id).all()}
        form = AssignQuizForm()
        form.students.choices = [(str(s.id), f"{s.username} ({s.email or 'no-email'})") for s in students]
        if request.method == 'GET':
            form.students.data = [str(uid) for uid in current_assignees]
        if form.validate_on_submit():
            selected_ids = {int(uid) for uid in form.students.data}
            # remove unselected
            QuizAssignment.query.filter(QuizAssignment.quiz_id == quiz.id, ~QuizAssignment.user_id.in_(selected_ids)).delete(synchronize_session=False)
            # add new
            for uid in selected_ids - current_assignees:
                db.session.add(QuizAssignment(quiz_id=quiz.id, user_id=uid))
            db.session.commit()
            flash('Assignments updated', 'success')
            return redirect(url_for('admin_dashboard'))
        return render_template('admin/assign.html', quiz=quiz, form=form)

    @app.route('/admin/quizzes/<int:quiz_id>/attempts')
    @login_required
    def view_attempts(quiz_id):
        _require_admin()
        quiz = Quiz.query.get_or_404(quiz_id)
        attempts = QuizAttempt.query.filter_by(quiz_id=quiz.id).order_by(QuizAttempt.started_at.desc()).all()
        return render_template('admin/attempts.html', quiz=quiz, attempts=attempts)

    # --- Student ---
    @app.route('/dashboard')
    @login_required
    def student_dashboard():
        if current_user.role != 'student':
            return redirect(url_for('admin_dashboard'))
        # Quizzes assigned to the current user and active
        assigned_ids = [a.quiz_id for a in QuizAssignment.query.filter_by(user_id=current_user.id).all()]
        quizzes = Quiz.query.filter(Quiz.id.in_(assigned_ids), Quiz.is_active == True).order_by(Quiz.created_at.desc()).all()
        attempts_by_quiz = {a.quiz_id: a for a in QuizAttempt.query.filter_by(user_id=current_user.id).all()}
        now = datetime.now()
        return render_template('student/dashboard.html', quizzes=quizzes, attempts_by_quiz=attempts_by_quiz, now=now)

    @app.route('/quiz/<int:quiz_id>/start', methods=['POST'])
    @login_required
    def start_quiz(quiz_id):
        quiz = Quiz.query.get_or_404(quiz_id)
        _ensure_student_access(quiz)
        attempt = QuizAttempt.query.filter_by(quiz_id=quiz.id, user_id=current_user.id, is_submitted=False).first()
        if not attempt:
            attempt = QuizAttempt(quiz_id=quiz.id, user_id=current_user.id, started_at=datetime.utcnow(), is_submitted=False)
            db.session.add(attempt)
            db.session.commit()
        return redirect(url_for('take_quiz', quiz_id=quiz.id))

    @app.route('/quiz/<int:quiz_id>/take', methods=['GET', 'POST'])
    @login_required
    def take_quiz(quiz_id):
        quiz = Quiz.query.get_or_404(quiz_id)
        _ensure_student_access(quiz)
        attempt = QuizAttempt.query.filter_by(quiz_id=quiz.id, user_id=current_user.id, is_submitted=False).first()
        if not attempt:
            # Either not started or already submitted
            attempt = QuizAttempt.query.filter_by(quiz_id=quiz.id, user_id=current_user.id).order_by(QuizAttempt.started_at.desc()).first()
            if not attempt:
                flash('Please start the quiz first', 'warning')
                return redirect(url_for('student_dashboard'))
            else:
                return redirect(url_for('view_result', attempt_id=attempt.id))

        # Check time constraints
        if quiz.start_time and datetime.now() < quiz.start_time:
            flash('Quiz is not yet available', 'warning')
            return redirect(url_for('student_dashboard'))
        if quiz.end_time and datetime.now() > quiz.end_time:
            # auto finalize with current answers (none saved in this simple model)
            _finalize_attempt(attempt, quiz)
            flash('Quiz has ended. Your attempt was auto-submitted.', 'info')
            return redirect(url_for('view_result', attempt_id=attempt.id))

        remaining_seconds = None
        if quiz.duration_minutes:
            elapsed = (datetime.utcnow() - attempt.started_at).total_seconds()
            total = quiz.duration_minutes * 60
            remaining_seconds = max(0, int(total - elapsed))
            if remaining_seconds == 0:
                _finalize_attempt(attempt, quiz)
                flash('Time is up. Your attempt was auto-submitted.', 'info')
                return redirect(url_for('view_result', attempt_id=attempt.id))

        questions = Question.query.filter_by(quiz_id=quiz.id).order_by(Question.id.asc()).all()

        if request.method == 'POST':
            # Score and submit
            score, total_points = _grade_submission(quiz, request.form)
            attempt.score = score
            attempt.total_points = total_points
            attempt.is_submitted = True
            attempt.submitted_at = datetime.utcnow()
            # Store answers
            AttemptAnswer.query.filter_by(attempt_id=attempt.id).delete()
            for q in questions:
                selected = request.form.get(f'q_{q.id}')
                is_correct = _is_correct(q, selected)
                db.session.add(AttemptAnswer(
                    attempt_id=attempt.id,
                    question_id=q.id,
                    selected_answer=selected,
                    is_correct=is_correct
                ))
            db.session.commit()
            flash('Submission received', 'success')
            return redirect(url_for('view_result', attempt_id=attempt.id))

        return render_template('quiz.html', quiz=quiz, questions=questions, attempt=attempt, remaining_seconds=remaining_seconds)

    @app.route('/result/<int:attempt_id>')
    @login_required
    def view_result(attempt_id):
        attempt = QuizAttempt.query.get_or_404(attempt_id)
        if attempt.user_id != current_user.id and current_user.role != 'admin':
            abort(403)
        quiz = Quiz.query.get_or_404(attempt.quiz_id)
        answers = AttemptAnswer.query.filter_by(attempt_id=attempt.id).all()
        questions = Question.query.filter_by(quiz_id=quiz.id).order_by(Question.id.asc()).all()
        return render_template('result.html', attempt=attempt, quiz=quiz, answers=answers, questions=questions)

    return app


# --------- Helpers ---------

def _ensure_default_admin():
    """Create a default admin if none exists."""
    if not User.query.filter_by(role='admin').first():
        admin = User(username='admin', email='admin@example.com', role='admin')
        admin.password_hash = generate_password_hash('admin123')
        db.session.add(admin)
        db.session.commit()
        print('Created default admin -> username: admin, password: admin123')


def _require_admin():
    if not current_user.is_authenticated or current_user.role != 'admin':
        abort(403)


def _ensure_student_access(quiz: Quiz):
    if current_user.role != 'student':
        abort(403)
    # must be assigned
    if not QuizAssignment.query.filter_by(quiz_id=quiz.id, user_id=current_user.id).first():
        abort(403)
    # availability window
    now = datetime.now()
    if quiz.start_time and now < quiz.start_time:
        abort(403)
    if quiz.end_time and now > quiz.end_time:
        abort(403)
    if not quiz.is_active:
        abort(403)


def _is_correct(q: Question, selected: str) -> bool:
    if not selected:
        return False
    return selected == q.correct_answer


def _grade_submission(quiz: Quiz, form_data) -> tuple:
    questions = Question.query.filter_by(quiz_id=quiz.id).all()
    score = 0
    total_points = 0
    for q in questions:
        total_points += q.points
        selected = form_data.get(f'q_{q.id}')
        if _is_correct(q, selected):
            score += q.points
    return score, total_points


if __name__ == '__main__':
    app = create_app()
    # In production use a real server (e.g., gunicorn / waitress). For dev only:
    app.run(host='0.0.0.0', port=5000, debug=True)
