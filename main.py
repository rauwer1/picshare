import os
from collections import Counter
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import cloudinary
import cloudinary.uploader
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from sqlalchemy import or_

from data import db_session
from data.login_form import LoginForm
from data.posts import Post, PostImage, PostAttribution
from data.register import RegisterForm
from data.social import Comment, CommentLike, Follow, Like, Notification, Repost
from data.users import User
from gallery_data import CREDITS, seed_gallery
from content_import import seed_nasa_collection
from people_search import find_people, recommend_people
from analytics import analytics

# Resolve project folders relative to this file, regardless of the launch directory.
BASE_DIR = Path(__file__).resolve().parent
app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
    static_url_path="/static",
)
app.register_blueprint(analytics)

# Version static URLs by content so edited styles are fetched on the next page load.
def asset_version(filename):
    return sha256((BASE_DIR / "static" / filename).read_bytes()).hexdigest()[:12]


app.jinja_env.globals["asset_version"] = asset_version
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
login_manager = LoginManager(app)
cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
    secure=True,
)
database_path = os.environ.get("DATABASE_PATH", str(BASE_DIR / "db" / "data.db"))
if os.environ.get("VERCEL") and not os.environ.get("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is required on Vercel")
if not os.environ.get("DATABASE_URL"):
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
db_session.global_init(database_path)
if not os.environ.get("VERCEL") and not os.environ.get("PICSHARE_SKIP_GALLERY"):
    seed_gallery()
if not os.environ.get("VERCEL") and not os.environ.get("PICSHARE_SKIP_COLLECTION"):
    seed_nasa_collection()


@login_manager.user_loader
def load_user(user_id):
    with db_session.create_session() as db:
        return db.get(User, int(user_id))


def viewer_id():
    return current_user.id if current_user.is_authenticated else None


@app.context_processor
def notification_badge():
    if not current_user.is_authenticated:
        return {"unread_notifications": 0}
    with db_session.create_session() as db:
        count = db.query(Notification).filter_by(recipient_id=current_user.id, is_read=False).count()
    return {"unread_notifications": count}


def save_image(file):
    if os.environ.get("CLOUDINARY_CLOUD_NAME"):
        return cloudinary.uploader.upload(file)["secure_url"]
    if os.environ.get("VERCEL"):
        abort(503, "Хранилище фотографий пока не подключено.")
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
    images = {}
    for image in db.query(PostImage).order_by(PostImage.post_id, PostImage.position).all():
        images.setdefault(image.post_id, []).append(image.image_url)
    attributions = {item.post_id: item for item in db.query(PostAttribution).all()}
    cards = []
    for post in posts:
        author = users.get(post.user_id)
        if not author:
            continue
        actor_id = (repost_authors or {}).get(post.id)
        attribution = attributions.get(post.id)
        credit = ({"source": attribution.source, "credit": attribution.credit,
                   "category": attribution.category, "collection": True}
                  if attribution else CREDITS.get(post.image_url))
        cards.append(dict(post=post, author=author, liked=post.id in liked,
                          reposted=post.id in reposted, following=author.id in following,
                          likes=like_counts[post.id], reposts=repost_counts[post.id],
                          actor=users.get(actor_id), credit=credit,
                          images=images.get(post.id) or ([post.image_url] if post.image_url else [])))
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
        return render_template("index.html", cards=activity + cards, following_only=following_only,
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
        friends_with_viewer = bool(following and db.get(Follow, (user_id, viewer)))
        followers = db.query(Follow).filter_by(following_id=user_id).count()
        following_count = db.query(Follow).filter_by(follower_id=user_id).count()
        friends = []
        friend_count = 0
        if viewer == user_id:
            friends = connection_users(db, user_id, "friends")
            friend_count = len(friends)
        return render_template("profile.html", user=user, cards=cards, following=following,
                               followers=followers, following_count=following_count, viewer=viewer,
                               friends=friends[:6], friend_count=friend_count,
                               friends_with_viewer=friends_with_viewer)


def connection_users(db, user_id, kind):
    outgoing = {row.following_id for row in db.query(Follow).filter_by(follower_id=user_id).all()}
    incoming = {row.follower_id for row in db.query(Follow).filter_by(following_id=user_id).all()}
    ids = {"following": outgoing, "followers": incoming, "friends": outgoing & incoming}[kind]
    return db.query(User).filter(User.id.in_(ids)).order_by(User.username).all()


@app.route("/profile/<int:user_id>/connections/<kind>")
def connections(user_id, kind):
    if kind not in {"followers", "following", "friends"}:
        abort(404)
    viewer = viewer_id()
    if kind == "friends" and viewer != user_id:
        abort(403)
    with db_session.create_session() as db:
        user = db.get(User, user_id)
        if not user:
            abort(404)
        people = connection_users(db, user_id, kind)
        following = {row.following_id for row in db.query(Follow).filter_by(follower_id=viewer).all()} if viewer else set()
        return render_template("connections.html", user=user, people=people, kind=kind,
                               viewer=viewer, following=following)


@app.route("/create_post", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        files = [file for file in request.files.getlist("file") if file.filename]
        if files:
            image_urls = [save_image(file) for file in files]
            with db_session.create_session() as db:
                item = Post(text=request.form.get("text", ""), image_url=image_urls[0], user_id=current_user.id)
                db.add(item)
                db.flush()
                db.add_all(PostImage(post_id=item.id, position=index, image_url=url)
                           for index, url in enumerate(image_urls))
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
        comments = db.query(Comment).filter_by(post_id=id).order_by(Comment.created_at, Comment.id).all()
        authors = {u.id: u for u in db.query(User).all()}
        likes = db.query(CommentLike).filter(CommentLike.comment_id.in_([c.id for c in comments])).all()
        counts = Counter(l.comment_id for l in likes)
        liked = {l.comment_id for l in likes if l.user_id == viewer}
        entries = [dict(comment=c, author=authors.get(c.user_id), likes=counts[c.id], liked=c.id in liked)
                   for c in comments]
        return render_template("post.html", card=card_data(db, [item], viewer)[0], comments=entries)


@app.route("/post/<int:id>/comments", methods=["POST"])
@login_required
def add_comment(id):
    text = request.form.get("text", "").strip()
    if not text or len(text) > 1000:
        return redirect(url_for("post", id=id, comment_error=1, _anchor="comments"))
    with db_session.create_session() as db:
        if not db.get(Post, id):
            abort(404)
        comment = Comment(post_id=id, user_id=current_user.id, text=text)
        db.add(comment)
        db.commit()
        comment_id = comment.id
    return redirect(url_for("post", id=id, _anchor=f"comment-{comment_id}"))


@app.route("/post/<int:id>/delete", methods=["POST"])
@login_required
def delete_post(id):
    with db_session.create_session() as db:
        post = db.get(Post, id)
        if not post:
            abort(404)
        if post.user_id != current_user.id:
            abort(403)
        comment_ids = [comment.id for comment in db.query(Comment).filter_by(post_id=id).all()]
        db.query(CommentLike).filter(CommentLike.comment_id.in_(comment_ids)).delete(synchronize_session=False)
        db.query(Comment).filter_by(post_id=id).delete(synchronize_session=False)
        for model in (Like, Repost, PostImage, PostAttribution):
            db.query(model).filter_by(post_id=id).delete(synchronize_session=False)
        db.delete(post)
        db.commit()
    return redirect(url_for("profile", user_id=current_user.id))


@app.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    with db_session.create_session() as db:
        if request.method == "POST":
            db.query(Notification).filter_by(recipient_id=current_user.id).update({"is_read": True})
            db.commit()
            return redirect(url_for("notifications"))
        notices = db.query(Notification).filter_by(recipient_id=current_user.id).order_by(Notification.id.desc()).all()
        actors = {u.id: u for u in db.query(User).all()}
        return render_template("notifications.html", notices=notices, actors=actors)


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
                db.add(Notification(recipient_id=target, actor_id=viewer))
            db.commit()
            mutual = active and bool(db.get(Follow, (target, viewer)))
            return jsonify(active=active, friends=mutual)
        if action == "comment_like":
            if not db.get(Comment, target):
                abort(404)
            item = db.get(CommentLike, (viewer, target))
            active = item is None
            if item:
                db.delete(item)
            else:
                db.add(CommentLike(user_id=viewer, comment_id=target))
            db.commit()
            count = db.query(CommentLike).filter_by(comment_id=target).count()
            return jsonify(active=active, count=count)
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
    query = request.args.get("username", "").strip()[:100]
    viewer = viewer_id()
    with db_session.create_session() as db:
        users = db.query(User).all()
        matches = find_people(users, query)
        recommendations, following = recommend_people(db, users, matches, query, viewer)
        return render_template("search.html", query=query, matches=matches,
                               recommendations=recommendations, following=following, viewer=viewer)


@app.route("/search/suggestions")
def search_suggestions():
    query = request.args.get("q", "").strip()[:100]
    if not query:
        return jsonify(people=[])
    with db_session.create_session() as db:
        people = find_people(db.query(User).all(), query)[:6]
        return jsonify(people=[dict(id=user.id, username=user.username,
                                    name=" ".join(filter(None, [user.name, user.surname])),
                                    avatar=user.avatar_url or "",
                                    url=url_for("profile", user_id=user.id)) for user in people])


@app.route("/delete_profile", methods=["POST"])
@login_required
def delete_profile():
    viewer = current_user.id
    with db_session.create_session() as db:
        user = db.get(User, viewer)
        post_ids = [p.id for p in db.query(Post).filter_by(user_id=viewer).all()]
        comment_ids = [c.id for c in db.query(Comment).filter(or_(Comment.user_id == viewer, Comment.post_id.in_(post_ids))).all()]
        db.query(CommentLike).filter(or_(CommentLike.user_id == viewer, CommentLike.comment_id.in_(comment_ids))).delete(synchronize_session=False)
        db.query(Comment).filter(Comment.id.in_(comment_ids)).delete(synchronize_session=False)
        db.query(Notification).filter(or_(Notification.recipient_id == viewer, Notification.actor_id == viewer)).delete(synchronize_session=False)
        db.query(Like).filter(or_(Like.user_id == viewer, Like.post_id.in_(post_ids))).delete(synchronize_session=False)
        db.query(Repost).filter(or_(Repost.user_id == viewer, Repost.post_id.in_(post_ids))).delete(synchronize_session=False)
        db.query(PostImage).filter(PostImage.post_id.in_(post_ids)).delete(synchronize_session=False)
        db.query(PostAttribution).filter(PostAttribution.post_id.in_(post_ids)).delete(synchronize_session=False)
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
