"""Openly licensed photographs and original captions for the PicShare gallery."""
from data import db_session
from data.posts import Post
from data.users import User
import secrets


GALLERY = [
    dict(image="https://upload.wikimedia.org/wikipedia/commons/a/a7/Mountains_at_Dusk.jpg",
         source="https://commons.wikimedia.org/wiki/File:Landscape-2457010_960_720.jpg",
         credit="Kanenori · CC0",
         text="Сумерки в горах. Последний свет постепенно уступает место прохладным теням."),
    dict(image="https://upload.wikimedia.org/wikipedia/commons/thumb/b/bd/Mountain_Lake_Sunset.jpg/960px-Mountain_Lake_Sunset.jpg",
         source="https://commons.wikimedia.org/wiki/File:Mountain_Lake_Sunset.jpg",
         credit="420 Photography · CC0",
         text="Закат в Колорадо. Горное озеро отражает тёплые оттенки вечернего неба."),
    dict(image="https://upload.wikimedia.org/wikipedia/commons/thumb/f/f8/Mountain_Landscape_at_Sunset_-_Flickr_-_GlacierNPS.jpg/960px-Mountain_Landscape_at_Sunset_-_Flickr_-_GlacierNPS.jpg",
         source="https://commons.wikimedia.org/wiki/File:Mountain_Landscape_at_Sunset_-_Flickr_-_GlacierNPS.jpg",
         credit="GlacierNPS · Public domain",
         text="Вечер в национальном парке. Над тёмными силуэтами деревьев собираются выразительные облака."),
    dict(image="https://upload.wikimedia.org/wikipedia/commons/thumb/0/0d/Cloudy_countryside_sunset.jpg/960px-Cloudy_countryside_sunset.jpg",
         source="https://commons.wikimedia.org/wiki/File:Cloudy_countryside_sunset.jpg",
         credit="Brett Sayles · CC0",
         text="Облачный вечер за городом. Мягкий свет меняет цвета холмов на горизонте."),
]

CREDITS = {item["image"]: item for item in GALLERY}


def seed_gallery():
    """Add the gallery once while preserving existing posts and accounts."""
    with db_session.create_session() as db:
        user = db.query(User).filter_by(email="gallery@picshare.example").first()
        if not user:
            user = User(name="Галерея", surname="PicShare", username="picshare_gallery",
                        email="gallery@picshare.example", avatar_url="")
            user.set_password(secrets.token_urlsafe(32))
            db.add(user)
            db.flush()
        for item in GALLERY:
            if not db.query(Post).filter_by(user_id=user.id, image_url=item["image"]).first():
                db.add(Post(user_id=user.id, image_url=item["image"], text=item["text"]))
        db.commit()
