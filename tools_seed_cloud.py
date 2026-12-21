"""Populate the connected database with the bundled editorial gallery."""
from main import db_session
from gallery_data import seed_gallery
from content_import import seed_nasa_collection

if __name__ == "__main__":
    seed_gallery()
    seed_nasa_collection()
    print("Галерея добавлена.")
