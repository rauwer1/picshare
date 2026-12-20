import os
from collections import Counter
from pathlib import Path
from uuid import uuid4

import cloudinary
import cloudinary.uploader
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from sqlalchemy import or_

from data import db_session
from data.login_form import LoginForm
from data.posts import Post
from data.register import RegisterForm
from data.social import Follow, Like, Repost
from data.users import User

# Resolve project folders relative to this file, regardless of the launch directory.
BASE_DIR = Path(__file__).resolve().parent
app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
    static_url_path="/static",
)

# Send the same stylesheet and script with every rendered page. This avoids
# missing or stale asset requests when the app is opened locally.
site_css = (BASE_DIR / "static" / "css" / "style.css").read_text(encoding="utf-8")
site_js = (BASE_DIR / "static" / "js" / "app.js").read_text(encoding="utf-8")
app.jinja_env.globals.update(
    site_style_tag=f"<style>\n{site_css}\n</style>",
    site_script_tag=f"<script>\n{site_js}\n</script>",
)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
login_manager = LoginManager(app)
cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
    secure=True,
)
db_session.global_init(os.environ.get("DATABASE_PATH", str(BASE_DIR / "db" / "data.db")))


@login_manager.user_loader
def load_user(user_id):
    with db_session.create_session() as db:
        return db.get(User, int(user_id))


def viewer_id():
    return current_user.id if current_user.is_authenticated else None


def save_image(file):
    if os.environ.get("CLOUDINARY_CLOUD_NAME"):
        return cloudinary.uploader.upload(file)["secure_url"]
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif"}:
        abort(400, "Выберите изображение JPG, PNG, GIF, WebP или AVIF")
    folder = Path(app.static_folder) / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex + suffix
    file.save(folder / name)
    return url_for("static", filename="uploads/" + name)


def card_data(db, posts, viewer, repost_authors=None):
    """Build the same view data for feed, profile and post pages."""
    users = {u.id: u for u in db.query(User).all()}
    likes = db.query(Like).all()
    reposts = db.query(Repost).all()
    follows = db.query(Follow).filter_by(follower_id=viewer).all() if viewer else []
    liked = {item.post_id for item in likes if item.user_id == viewer}
    reposted = {item.post_id for item in reposts if item.user_id == viewer}
    following = {item.following_id for item in follows}
    like_counts = Counter(item.post_id for item in likes)
    repost_counts = Counter(item.post_id for item in reposts)
    cards = []
    for post in posts:
        author = users.get(post.user_id)
        if not author:
            continue
        actor_id = (repost_authors or {}).get(post.id)
        cards.append(dict(post=post, author=author, liked=post.id in liked,
                          reposted=post.id in reposted, following=author.id in following,
                          likes=like_counts[post.id], reposts=repost_counts[post.id],
                          actor=users.get(actor_id)))
    return cards


def feed(following_only=False):
    viewer = viewer_id()
    if following_only and not viewer:
        return redirect(url_for("login"))
    with db_session.create_session() as db:
        following = {r.following_id for r in db.query(Follow).filter_by(follower_id=viewer).all()} if viewer else set()
        posts = db.query(Post).order_by(Post.id.desc()).all()
        reposts = db.query(Repost).order_by(Repost.created_at.desc()).all()
        if following_only:
            posts = [p for p in posts if p.user_id in following or p.user_id == viewer]
            reposts = [r for r in reposts if r.user_id in following or r.user_id == viewer]
        all_posts = db.query(Post).all()
        all_cards = {c["post"].id: c for c in card_data(db, all_posts, viewer)}
        cards = [all_cards[p.id] for p in posts if p.id in all_cards]
        # Reposts appear as separate activity entries.
        users = {u.id: u for u in db.query(User).all()}
        activity = []
        for repost in reposts:
            if repost.post_id in all_cards and repost.user_id in users:
                activity.append(dict(all_cards[repost.post_id], actor=users[repost.user_id]))
        suggestions = [u for u in users.values() if u.id != viewer and u.id not in following][:5]
        return render_template("see_posts.html", cards=activity + cards, following_only=following_only,
                               suggestions=suggestions, following=following, viewer=viewer)


@app.route("/")
def base():
    return feed()


@app.route("/see_posts")
def see_posts():
    return feed()


@app.route("/following")
def following_feed():
    return feed(True)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        with db_session.create_session() as db:
            user = db.query(User).filter_by(email=form.email.data).first()
            if user and user.check_password(form.password.data):
                login_user(user, remember=form.remember_me.data)
                return redirect(url_for("base"))
        return render_template("login.html", form=form, message="Неверный email или пароль")
    return render_template("login.html", form=form)


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if form.password.data != form.password_again.data:
            return render_template("register.html", form=form, message="Пароли не совпадают")
        with db_session.create_session() as db:
            if db.query(User).filter_by(email=form.email.data).first() or db.query(User).filter_by(username=form.username.data).first():
                return render_template("register.html", form=form, message="Этот email или логин уже занят")
            user = User(name=form.name.data, surname=form.surname.data,
                        username=form.username.data, email=form.email.data)
            user.set_password(form.password.data)
            db.add(user)
            db.commit()
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("base"))


@app.route("/profile/<int:user_id>")
def profile(user_id):
    viewer = viewer_id()
    with db_session.create_session() as db:
        user = db.get(User, user_id)
        if not user:
            abort(404)
        posts = db.query(Post).filter_by(user_id=user_id).order_by(Post.id.desc()).all()
        cards = card_data(db, posts, viewer)
        following = bool(viewer and db.get(Follow, (viewer, user_id)))
        followers = db.query(Follow).filter_by(following_id=user_id).count()
        following_count = db.query(Follow).filter_by(follower_id=user_id).count()
        return render_template("profile.html", user=user, cards=cards, following=following,
                               followers=followers, following_count=following_count, viewer=viewer)


@app.route("/create_post", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        file = request.files.get("file")
        if file and file.filename:
            image_url = save_image(file)
            with db_session.create_session() as db:
                db.add(Post(text=request.form.get("text", ""), image_url=image_url, user_id=current_user.id))
                db.commit()
            return redirect(url_for("base"))
    return render_template("create_post.html")


@app.route("/post/<int:id>")
def post(id):
    viewer = viewer_id()
    with db_session.create_session() as db:
        item = db.get(Post, id)
        if not item:
            abort(404)
        return render_template("post.html", card=card_data(db, [item], viewer)[0])


@app.route("/social/<action>/<int:target>", methods=["POST"])
def social_action(action, target):
    if not current_user.is_authenticated:
        return jsonify(error="Войдите в аккаунт"), 401
    viewer = current_user.id
    with db_session.create_session() as db:
        if action == "follow":
            if target == viewer or not db.get(User, target):
                return jsonify(error="Подписка недоступна"), 400
            item = db.get(Follow, (viewer, target))
            active = item is None
            if item:
                db.delete(item)
            else:
                db.add(Follow(follower_id=viewer, following_id=target))
            db.commit()
            return jsonify(active=active)
        if action not in {"like", "repost"}:
            abort(404)
        if not db.get(Post, target):
            abort(404)
        model = Like if action == "like" else Repost
        item = db.get(model, (viewer, target))
        active = item is None
        if item:
            db.delete(item)
        else:
            db.add(model(user_id=viewer, post_id=target))
        db.commit()
        count = db.query(model).filter_by(post_id=target).count()
        return jsonify(active=active, count=count)


@app.route("/edit_profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    with db_session.create_session() as db:
        user = db.get(User, current_user.id)
        if request.method == "POST":
            for field in ("name", "surname", "username", "email"):
                setattr(user, field, request.form.get(field, ""))
            file = request.files.get("avatar")
            if file and file.filename:
                user.avatar_url = save_image(file)
            db.commit()
            return redirect(url_for("profile", user_id=user.id))
        return render_template("edit_profile.html", user=user)


@app.route("/search")
def search_user():
    query = request.args.get("username", "").strip()
    if query:
        with db_session.create_session() as db:
            user = db.query(User).filter(User.username.contains(query)).first()
            if user:
                return redirect(url_for("profile", user_id=user.id))
    return redirect(url_for("base"))


@app.route("/delete_profile", methods=["POST"])
@login_required
def delete_profile():
    viewer = current_user.id
    with db_session.create_session() as db:
        user = db.get(User, viewer)
        post_ids = [p.id for p in db.query(Post).filter_by(user_id=viewer).all()]
        db.query(Like).filter(or_(Like.user_id == viewer, Like.post_id.in_(post_ids))).delete(synchronize_session=False)
        db.query(Repost).filter(or_(Repost.user_id == viewer, Repost.post_id.in_(post_ids))).delete(synchronize_session=False)
        db.query(Follow).filter(or_(Follow.follower_id == viewer, Follow.following_id == viewer)).delete(synchronize_session=False)
        db.query(Post).filter_by(user_id=viewer).delete()
        if user:
            db.delete(user)
        db.commit()
    logout_user()
    return redirect(url_for("base"))


@app.route("/art/<int:scene>.svg")
def art(scene):
    palettes = [
        ("#243b6b", "#f7a58d", "#8e79ba", "#f8d9a1"),
        ("#205d66", "#9edac4", "#397e7d", "#ffe4a3"),
        ("#653d69", "#f5a9a0", "#ac6688", "#ffe4bb"),
        ("#273b56", "#91c5df", "#537e9a", "#f4d28f"),
        ("#774b46", "#f4ba82", "#b66e60", "#ffe6b4"),
        ("#344a6e", "#c3a9e3", "#766ca6", "#f9d1c7"),
    ]
    colors = palettes[scene % len(palettes)]
    response = app.make_response(render_template("art.svg", colors=colors, motif=scene % 4, variant=scene))
    response.mimetype = "image/svg+xml"
    return response


if __name__ == "__main__":
    app.run()
