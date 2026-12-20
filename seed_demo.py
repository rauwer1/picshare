"""Populate the local PicShare database with optional sample content."""
from getpass import getpass

from main import app  # Initializes the database and creates missing tables.
from data import db_session
from data.users import User
from data.posts import Post
from data.social import Follow, Like, Repost

PEOPLE = [
    ("Алина", "Соколова", "Свет над горами", "Тихий вечер у воды"),
    ("Марк", "Ветров", "Город просыпается", "Неон после дождя"),
    ("София", "Лесная", "Холмы на рассвете", "Солнечная долина"),
    ("Лев", "Морозов", "Песчаные линии", "Ветер в степи"),
    ("Ева", "Лунная", "Небо над озером", "Розовый закат"),
    ("Тимур", "Речной", "Мосты и огни", "Ночной проспект"),
    ("Мира", "Полякова", "Туманные вершины", "Синие дали"),
    ("Илья", "Березин", "Тёплый квартал", "Окна в сумерках"),
    ("Ника", "Орлова", "Коралловые облака", "Путь к морю"),
    ("Артём", "Левин", "Лесные склоны", "Первые лучи"),
    ("Вера", "Зорина", "Лавандовый горизонт", "Вечерние огни"),
    ("Даниил", "Каменев", "Каменные пики", "Панорама города"),
    ("Лена", "Тихая", "Река на закате", "Золотые холмы"),
    ("Роман", "Крылов", "Городские силуэты", "Свет в переулках"),
    ("Майя", "Северова", "Северное небо", "Долина ветров"),
    ("Стас", "Рощин", "Поля после дождя", "Солнечный склон"),
    ("Юна", "Мельник", "Облака над водой", "Персиковый вечер"),
    ("Глеб", "Синицын", "Башни вдали", "Утренний трамвай"),
    ("Даша", "Романова", "Медные горы", "Светлая тропа"),
    ("Назар", "Туманов", "Голубая бухта", "Туманное утро"),
    ("Лия", "Лебедева", "Абрикосовый закат", "Тихие волны"),
    ("Павел", "Яров", "Линии горизонта", "Квартал в огнях"),
    ("Кира", "Белова", "Фиолетовые холмы", "Звёзды над полем"),
    ("Олег", "Радин", "Последний свет", "Дорога среди гор"),
]


def seed():
    password = getpass("Пароль для новых демо-аккаунтов: ")
    if not password:
        raise SystemExit("Пароль не должен быть пустым.")
    with app.app_context(), db_session.create_session() as db:
        users = []
        posts = []
        for i, (name, surname, first, second) in enumerate(PEOPLE, 1):
            email = f"demo{i:02d}@picshare.example"
            user = db.query(User).filter_by(email=email).first()
            if user is None:
                user = User(name=name, surname=surname, username=f"demo_frame_{i:02d}",
                            email=email, avatar_url="")
                user.set_password(password)
                db.add(user)
                db.flush()
            users.append(user)
            for offset, title in enumerate((first, second)):
                scene = (i - 1) * 2 + offset
                image = f"/art/{scene}.svg"
                post = db.query(Post).filter_by(user_id=user.id, image_url=image).first()
                if post is None:
                    post = Post(text=f"{title} · Демонстрационная иллюстрация", image_url=image, user_id=user.id)
                    db.add(post)
                    db.flush()
                posts.append(post)
        for i, user in enumerate(users):
            for shift in (1, 3, 5):
                other = users[(i + shift) % len(users)]
                if not db.get(Follow, (user.id, other.id)):
                    db.add(Follow(follower_id=user.id, following_id=other.id))
            for shift in (3, 7):
                post = posts[(i * 2 + shift) % len(posts)]
                if not db.get(Like, (user.id, post.id)):
                    db.add(Like(user_id=user.id, post_id=post.id))
            post = posts[(i * 2 + 5) % len(posts)]
            if not db.get(Repost, (user.id, post.id)):
                db.add(Repost(user_id=user.id, post_id=post.id))
        db.commit()
    print("Готово. В базе есть 24 демо-аккаунта и 48 демонстрационных публикаций.")
    print("Для входа в новый демо-аккаунт используйте demo01@picshare.example и заданный пароль.")


if __name__ == "__main__":
    seed()
