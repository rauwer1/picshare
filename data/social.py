import datetime
import sqlalchemy as sa
from .db_session import SqlAlchemyBase


class Like(SqlAlchemyBase):
    __tablename__ = "likes"
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True)
    post_id = sa.Column(sa.Integer, sa.ForeignKey("posts.id"), primary_key=True)


class Follow(SqlAlchemyBase):
    __tablename__ = "follows"
    follower_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True)
    following_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True)


class Repost(SqlAlchemyBase):
    __tablename__ = "reposts"
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True)
    post_id = sa.Column(sa.Integer, sa.ForeignKey("posts.id"), primary_key=True)
    created_at = sa.Column(sa.DateTime, default=datetime.datetime.utcnow, nullable=False)


class Comment(SqlAlchemyBase):
    __tablename__ = "comments"
    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False)
    post_id = sa.Column(sa.Integer, sa.ForeignKey("posts.id"), nullable=False, index=True)
    text = sa.Column(sa.String(1000), nullable=False)
    created_at = sa.Column(sa.DateTime, default=datetime.datetime.utcnow, nullable=False)


class CommentLike(SqlAlchemyBase):
    __tablename__ = "comment_likes"
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True)
    comment_id = sa.Column(sa.Integer, sa.ForeignKey("comments.id"), primary_key=True)


class Notification(SqlAlchemyBase):
    __tablename__ = "notifications"
    id = sa.Column(sa.Integer, primary_key=True)
    recipient_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False, index=True)
    actor_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False)
    is_read = sa.Column(sa.Boolean, default=False, nullable=False)
    created_at = sa.Column(sa.DateTime, default=datetime.datetime.utcnow, nullable=False)

