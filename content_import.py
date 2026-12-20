"""Import the bundled editorial collection once into the site's database."""
import json
from pathlib import Path
import secrets

from sqlalchemy.exc import IntegrityError
from data import db_session
from data.posts import ImportBatch, Post, PostAttribution
from data.users import User

ROOT = Path(__file__).resolve().parent
BATCH = "nasa-russian-collection-v1"
EDITORS = {
    "earth": ("Земля с орбиты", "earth_orbit_notes"),
    "station": ("Орбитальный журнал", "station_notes"),
    "planets": ("Планетный атлас", "planet_atlas"),
    "sky": ("Дальний свет", "deep_sky_notes"),
}
TOPICS = {
    "Земля": "earth", "Погода": "earth", "Города": "earth",
    "История": "station", "Исследования": "station", "Еда": "station", "Растения": "station",
    "Марс": "planets", "Планеты": "planets", "Небо": "sky", "Далёкий космос": "sky",
}


def seed_nasa_collection():
    rows = json.loads((ROOT / "content/nasa_posts.json").read_text(encoding="utf-8"))
    with db_session.create_session() as db:
        if db.get(ImportBatch, BATCH):
            return
        db.add(ImportBatch(name=BATCH))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return
        editors = {}
        for key, (name, username) in EDITORS.items():
            user = User(name=name, surname="", username=username, avatar_url="",
                        email=f"{username}-{secrets.token_hex(4)}@picshare.example")
            user.set_password(secrets.token_urlsafe(32))
            db.add(user)
            db.flush()
            editors[key] = user.id
        for row in rows:
            filename = Path(row["image"]).name
            image_url = "/static/gallery/nasa/" + filename
            post = Post(user_id=editors[TOPICS[row["category"]]], image_url=image_url,
                        text=row["title"] + "\n\n" + row["text"])
            db.add(post)
            db.flush()
            db.add(PostAttribution(post_id=post.id, credit=row["image_credit"],
                                   source=row["image_source"], category=row["category"]))
        db.commit()
