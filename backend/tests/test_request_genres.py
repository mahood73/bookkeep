"""Request responses tolerate empty stored genres without changing stored values."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, models
from app.auth import get_current_user
from app.database import Base
from app.routers import requests


@pytest.fixture
def request_api(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'requests.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        user = models.User(
            username="reader", email="reader@example.com", is_admin=True
        )
        db.add(user)
        db.commit()
        user_id = user.id

    def get_db():
        with sessions() as db:
            yield db

    def current_user():
        with sessions() as db:
            return db.get(models.User, user_id)

    app = FastAPI()
    app.include_router(requests.router, prefix="/api/requests")
    app.dependency_overrides[database.get_db] = get_db
    app.dependency_overrides[get_current_user] = current_user
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, sessions, user_id
    engine.dispose()


def add_request(sessions, user_id, genres):
    with sessions() as db:
        book = models.Book(title="Fixture book", author="Fixture author", genres=genres)
        request = models.BookRequest(book=book, user_id=user_id, format="ebook")
        db.add(request)
        db.commit()
        return request.id, book.id


@pytest.mark.parametrize("route", ["list", "detail"])
@pytest.mark.parametrize(
    "stored, expected",
    [
        ("", []),
        (None, None),
        ("Fantasy", ["Fantasy"]),
        (" Fantasy, Science Fiction , ,", ["Fantasy", "Science Fiction"]),
        (" ,  , ", []),
    ],
)
def test_request_response_normalizes_genres(request_api, route, stored, expected):
    client, sessions, user_id = request_api
    request_id, book_id = add_request(sessions, user_id, stored)
    path = "/api/requests/?skip=0&limit=500" if route == "list" else f"/api/requests/{request_id}"

    response = client.get(path)

    assert response.status_code == 200, response.text
    payload = response.json()[0] if route == "list" else response.json()
    assert payload["id"] == request_id
    assert payload["book"]["genres"] == expected
    with sessions() as db:
        assert db.get(models.Book, book_id).genres == stored


def test_mixed_request_list_with_shared_book_keeps_all_rows(request_api):
    client, sessions, user_id = request_api
    empty_id, empty_book_id = add_request(sessions, user_id, "")
    null_id, _ = add_request(sessions, user_id, None)
    fantasy_id, fantasy_book_id = add_request(sessions, user_id, "Fantasy, Mystery")
    with sessions() as db:
        # Both formats share one ORM book; the second encounter sees a list.
        empty_audio = models.BookRequest(book_id=empty_book_id, user_id=user_id, format="audiobook")
        fantasy_audio = models.BookRequest(book_id=fantasy_book_id, user_id=user_id, format="audiobook")
        db.add_all([empty_audio, fantasy_audio])
        db.commit()
        expected = {
            empty_id: [], empty_audio.id: [], null_id: None,
            fantasy_id: ["Fantasy", "Mystery"], fantasy_audio.id: ["Fantasy", "Mystery"],
        }

    # Repeated fetches start fresh sessions and exercise the original stored data.
    for _ in range(2):
        response = client.get("/api/requests/?skip=0&limit=500")
        assert response.status_code == 200, response.text
        assert {row["id"]: row["book"]["genres"] for row in response.json()} == expected
