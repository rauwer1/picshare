"""Exercise the comment and follower flows with a temporary database."""
import os
from pathlib import Path
import sys
import tempfile
import unittest


class SocialFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        os.environ["DATABASE_PATH"] = str(Path(cls.temp.name) / "test.db")
        os.environ["PICSHARE_SKIP_GALLERY"] = "1"
        os.environ["PICSHARE_SKIP_COLLECTION"] = "1"
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from main import app
        from data import db_session
        from data.users import User
        from data.posts import Post
        cls.app = app
        cls.app.config.update(TESTING=True)
        with db_session.create_session() as db:
            first = User(username="first", email="first@example.test", avatar_url="")
            second = User(username="second", email="second@example.test", avatar_url="")
            db.add_all([first, second])
            db.flush()
            cls.first, cls.second = first.id, second.id
            post = Post(user_id=first.id, text="Example", image_url="/art/0.svg")
            db.add(post)
            db.flush()
            cls.post_id = post.id
            db.commit()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_follow_comment_and_like(self):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(self.second)
            session["_fresh"] = True
        response = client.post(f"/social/follow/{self.first}")
        self.assertTrue(response.get_json()["active"])
        response = client.post(f"/post/{self.post_id}/comments", data={"text": "Nice view"})
        self.assertEqual(response.status_code, 302)
        from data import db_session
        from data.social import Comment
        with db_session.create_session() as db:
            comment_id = db.query(Comment).filter_by(post_id=self.post_id).one().id
        response = client.post(f"/social/comment_like/{comment_id}")
        self.assertEqual(response.get_json()["count"], 1)
        self.assertIn(b"Nice view", client.get(f"/post/{self.post_id}").data)
        with client.session_transaction() as session:
            session["_user_id"] = str(self.first)
        self.assertIn(b"notification-count", client.get("/notifications").data)
        client.post("/notifications")
        self.assertNotIn(b"notification-count", client.get("/notifications").data)
        response = client.post(f"/social/follow/{self.second}")
        self.assertTrue(response.get_json()["friends"])
        self.assertEqual(client.get(f"/profile/{self.first}/connections/friends").status_code, 200)
        self.assertEqual(client.get(f"/profile/{self.second}/connections/friends").status_code, 403)
        self.assertEqual(client.get(f"/profile/{self.second}/connections/followers").status_code, 200)

    def test_people_search(self):
        client = self.app.test_client()
        response = client.get("/search/suggestions", query_string={"q": "@FIRST"})
        self.assertEqual(response.get_json()["people"][0]["id"], self.first)
        response = client.get("/search", query_string={"username": "first"})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"first", response.data)
        self.assertIn(b"second", response.data)
        response = client.get("/search", query_string={"username": "missing"})
        self.assertEqual(response.status_code, 200)

    def test_multiple_photo_post(self):
        from io import BytesIO
        from unittest.mock import patch
        from werkzeug.datastructures import MultiDict
        from data import db_session
        from data.posts import Post, PostImage
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(self.first)
            session["_fresh"] = True
        files = MultiDict([("file", (BytesIO(b"image"), f"{i}.png")) for i in range(3)])
        with patch("main.save_image", side_effect=lambda file: "/uploads/" + file.filename):
            response = client.post("/create_post", data=files, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 302)
        with db_session.create_session() as db:
            post = db.query(Post).order_by(Post.id.desc()).first()
            images = db.query(PostImage).filter_by(post_id=post.id).order_by(PostImage.position).all()
            self.assertEqual([image.image_url for image in images], [f"/uploads/{i}.png" for i in range(3)])

    def test_owner_can_delete_post(self):
        from data import db_session
        from data.posts import Post, PostImage, PostAttribution
        from data.social import Comment, CommentLike, Like, Repost
        with db_session.create_session() as db:
            post = Post(user_id=self.first, text="Delete me", image_url="/art/1.svg")
            db.add(post)
            db.flush()
            post_id = post.id
            comment = Comment(user_id=self.second, post_id=post_id, text="Comment")
            db.add(comment)
            db.flush()
            db.add_all([PostImage(post_id=post_id, position=0, image_url="/art/1.svg"),
                        PostAttribution(post_id=post_id, credit="NASA", source="https://example.test", category="Earth"),
                        CommentLike(user_id=self.first, comment_id=comment.id),
                        Like(user_id=self.second, post_id=post_id),
                        Repost(user_id=self.second, post_id=post_id)])
            db.commit()
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(self.second)
            session["_fresh"] = True
        self.assertEqual(client.post(f"/post/{post_id}/delete").status_code, 403)
        with client.session_transaction() as session:
            session["_user_id"] = str(self.first)
        self.assertIn(b"post-delete", client.get(f"/post/{post_id}").data)
        self.assertEqual(client.post(f"/post/{post_id}/delete").status_code, 302)
        with db_session.create_session() as db:
            self.assertIsNone(db.get(Post, post_id))
            self.assertFalse(db.query(PostImage).filter_by(post_id=post_id).all())
            self.assertFalse(db.query(PostAttribution).filter_by(post_id=post_id).all())

    def test_analytics_dashboard(self):
        from unittest.mock import patch, Mock
        settings = {
            "PICSHARE_ADMIN_USER_ID": str(self.first),
            "UMAMI_PUBLIC_URL": "https://stats.example.test",
            "UMAMI_INTERNAL_URL": "http://umami:3000",
            "UMAMI_WEBSITE_ID": "12345678-1234-1234-1234-123456789abc",
            "UMAMI_API_KEY": "test-key",
        }
        client = self.app.test_client()
        with patch.dict(os.environ, settings):
            self.assertIn(b"script.js", client.get("/").data)
            with client.session_transaction() as session:
                session["_user_id"] = str(self.second)
                session["_fresh"] = True
            self.assertEqual(client.get("/admin/analytics").status_code, 403)
            with client.session_transaction() as session:
                session["_user_id"] = str(self.first)
            response = Mock()
            response.json.return_value = {"visitors": 12, "visits": 18, "pageviews": 42}
            with patch("analytics.requests.get", return_value=response):
                page = client.get("/admin/analytics?period=30d")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"42", page.data)
            self.assertNotIn(b"test-key", page.data)

    def test_z_collection_import_is_once(self):
        from content_import import seed_nasa_collection
        from data import db_session
        from data.posts import PostAttribution, ImportBatch
        with db_session.create_session() as db:
            initial = db.query(PostAttribution).count()
        seed_nasa_collection()
        with db_session.create_session() as db:
            self.assertEqual(db.query(PostAttribution).count(), initial + 30)
            self.assertIsNotNone(db.get(ImportBatch, "nasa-russian-collection-v1"))
            imported = db.query(PostAttribution).first()
            post_id = imported.post_id
        page = self.app.test_client().get(f"/post/{post_id}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Редакционная подборка", page.get_data(as_text=True))
        with db_session.create_session() as db:
            db.delete(db.get(PostAttribution, post_id))
            db.commit()
        seed_nasa_collection()
        with db_session.create_session() as db:
            self.assertEqual(db.query(PostAttribution).count(), initial + 29)


if __name__ == "__main__":
    unittest.main()
