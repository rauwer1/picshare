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
