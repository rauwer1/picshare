import sqlalchemy
from .db_session import SqlAlchemyBase

class Post(SqlAlchemyBase):
    __tablename__ = 'posts'
    
    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    text = sqlalchemy.Column(sqlalchemy.String, nullable=True)
    image_url = sqlalchemy.Column(sqlalchemy.String, nullable=True)
    user_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("users.id"))


class PostImage(SqlAlchemyBase):
    __tablename__ = "post_images"
    post_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("posts.id"), primary_key=True)
    position = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True)
    image_url = sqlalchemy.Column(sqlalchemy.String, nullable=False)


class PostAttribution(SqlAlchemyBase):
    __tablename__ = "post_attributions"
    post_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("posts.id"), primary_key=True)
    credit = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    source = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    category = sqlalchemy.Column(sqlalchemy.String, nullable=False)


class ImportBatch(SqlAlchemyBase):
    __tablename__ = "import_batches"
    name = sqlalchemy.Column(sqlalchemy.String, primary_key=True)
