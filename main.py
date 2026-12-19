from flask import Flask, render_template, redirect, make_response, request
from flask_login import (
    LoginManager,
    login_user,
    login_required,
    logout_user,
    current_user,
)

from data import db_session
from data.users import User
from data.login_form import LoginForm
from data.register import RegisterForm
from data.posts import Post

import cloudinary
import cloudinary.uploader
import os
from random import shuffle


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
login_manager = LoginManager()
login_manager.init_app(app)

cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
    secure=True,
)

# Initialize the database when imported by Gunicorn as well as when run directly.
db_session.global_init(os.environ.get("DATABASE_PATH", "db/data.db"))


@app.route("/")
def base():
    return render_template("index.html")


@login_manager.user_loader
def load_user(user_id):
    db_sess = db_session.create_session()
    return db_sess.get(User, user_id)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        db_sess = db_session.create_session()
        user = db_sess.query(User).filter(User.email == form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            return redirect("/")
        return render_template(
            "login.html", message="Wrong login or password", form=form
        )
    return render_template("login.html", title="Authorization", form=form)


@app.route("/register", methods=["GET", "POST"])
def reqister():
    form = RegisterForm()
    if form.validate_on_submit():
        if form.password.data != form.password_again.data:
            return render_template(
                "register.html",
                title="Register",
                form=form,
                message="Passwords don't match",
            )
        db_sess = db_session.create_session()
        if db_sess.query(User).filter(User.email == form.email.data).first():
            return render_template(
                "register.html",
                title="Register",
                form=form,
                message="This user already exists",
            )
        user = User(
            name=form.name.data,
            surname=form.surname.data,
            username=form.username.data,
            email=form.email.data,
        )
        user.set_password(form.password.data)
        db_sess.add(user)
        db_sess.commit()
        return redirect("/login")
    return render_template("register.html", title="Регистрация", form=form)


@app.route("/profile/<int:user_id>")
def profile(user_id):
    db_sess = db_session.create_session()
    user = db_sess.query(User).filter(User.id == user_id).first()
    if not user:
        return "Пользователь не найден", 404
    user_posts = db_sess.query(Post).filter(Post.user_id == user_id).order_by(Post.id.desc()).all()
    return render_template("profile.html", user=user, posts=user_posts)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect("/")


@app.route("/create_post", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        text = request.form.get("text")
        file = request.files.get("file")

        if file:
            upload_result = cloudinary.uploader.upload(file)
            image_url = upload_result.get("secure_url")

            db_sess = db_session.create_session()
            post = Post(text=text, image_url=image_url, user_id=current_user.id)
            db_sess.add(post)
            db_sess.commit()
            return redirect("/")

    return render_template("create_post.html", title="Создание поста")


@app.route("/post/<int:id>", methods=["GET", "POST"])
@login_required
def post(id):
    db_sess = db_session.create_session()
    post = db_sess.query(Post).filter(Post.id == id).first()

    if not post:
        return "Пост не найден", 404

    return render_template("post.html", post=post)


@app.route("/see_posts")
@login_required
def see_posts():
    db_sess = db_session.create_session()
    posts = db_sess.query(Post).order_by(Post.id.desc()).all()
    shuffle(posts)
    user_ids = {post.user_id for post in posts}
    users = db_sess.query(User).filter(User.id.in_(user_ids)).all()
    username_by_id = {user.id: user.username for user in users}
    db_sess.close()
    return render_template("see_posts.html", posts=posts, username_by_id=username_by_id)


@app.route("/edit_profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    db_sess = db_session.create_session()
    user = db_sess.query(User).filter(User.id == current_user.id).first()

    if request.method == "POST":
        user.name = request.form.get("name")
        user.surname = request.form.get("surname")
        user.username = request.form.get("username")
        user.email = request.form.get("email")
        
        file = request.files.get("avatar")
        if file:
            upload_result = cloudinary.uploader.upload(file)
            user.avatar_url = upload_result.get("secure_url")

        db_sess.commit()
        return redirect(f"/profile/{user.id}")

    return render_template("edit_profile.html", user=user)


@app.route("/search")
def search_user():
    username = request.args.get("username")
    if not username:
        return redirect("/")

    db_sess = db_session.create_session()
    user = db_sess.query(User).filter(User.username.contains(username)).first()

    if user:
        return redirect(f"/profile/{user.id}")
    else:
        return redirect("/")
    
@app.route("/delete_profile", methods=["POST"])
@login_required
def delete_profile():
    db_sess = db_session.create_session()
    user = db_sess.query(User).filter(User.id == current_user.id).first()
    if user:
        db_sess.query(Post).filter(Post.user_id == current_user.id).delete()
        db_sess.delete(user)
        db_sess.commit()
        logout_user()
        return redirect("/")
    
    return "Ошибка при удалении", 404


@app.context_processor
def utility_processor():
    def get_username_by_id(user_id):
        db_sess = db_session.create_session()
        user = db_sess.get(User, user_id)
        if user:
            return user.username
        else:
            return "Неизвестный", 404

    return dict(get_username_by_id=get_username_by_id)


if __name__ == "__main__":
    app.run()
