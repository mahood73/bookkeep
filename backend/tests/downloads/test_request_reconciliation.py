"""Completed imports reconcile outstanding requests without another download."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import models
from app.database import Base
from app.routers import requests

@pytest.fixture
def library(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'requests.db'}")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as db:
        book = models.Book(title='Summer Morning, Summer Night', author='Ray Bradbury', hardcover_id=13296)
        user = models.User(username='fixture', email='fixture@example.invalid')
        db.add_all([book, user])
        db.commit()
        yield db, book, user
    engine.dispose()

@pytest.mark.asyncio
@pytest.mark.parametrize('status', ['pending', 'approved', 'processing', 'not_found'])
@pytest.mark.parametrize('fmt', ['ebook', 'audiobook'])
async def test_completed_import_recovers_outstanding_request(library, monkeypatch, status, fmt):
    db, book, user = library
    req = models.BookRequest(book_id=book.id, user_id=user.id, format=fmt, status=status)
    other = models.BookRequest(book_id=book.id, user_id=user.id, format='audiobook' if fmt=='ebook' else 'ebook', status='approved')
    denied = models.BookRequest(book_id=book.id, user_id=user.id, format=fmt, status='denied')
    db.add_all([req, other, denied, models.DownloadTask(book_id=book.id, format=fmt, source='manual', state='complete', import_status='imported')])
    db.commit()
    invalidate = AsyncMock()
    batch = AsyncMock()
    monkeypatch.setattr(requests, 'delete_cached', invalidate)
    monkeypatch.setattr(requests, 'clear_cache_pattern', batch)
    await requests.update_processing_requests_status(db)
    assert req.status == 'available'
    assert getattr(book, f'{fmt}_available')
    assert other.status == 'approved' and denied.status == 'denied'
    invalidate.assert_awaited_once_with(requests.make_cache_key('requests_by_hardcover', hardcover_id=13296))
    batch.assert_awaited_once_with('requests_by_hardcover_batch:*')
    await requests.update_processing_requests_status(db)
    assert invalidate.await_count == 1
    assert db.query(models.DownloadTask).count() == 1

@pytest.mark.asyncio
@pytest.mark.parametrize('status', ['pending', 'approved', 'not_found'])
@pytest.mark.parametrize('state,import_status', [('complete','pending'), ('complete','failed'), ('error','imported'), ('downloading','pending')])
async def test_unfulfilled_requests_are_neither_completed_nor_timed_out(library, status, state, import_status):
    db, book, user = library
    req = models.BookRequest(book_id=book.id, user_id=user.id, format='ebook', status=status, created_at=datetime.now(timezone.utc)-timedelta(days=10))
    db.add_all([req, models.DownloadTask(book_id=book.id, format='ebook', source='manual', state=state, import_status=import_status)])
    db.commit()
    await requests.update_processing_requests_status(db)
    assert req.status == status
    assert not book.ebook_available

@pytest.mark.asyncio
async def test_processing_timeout_still_applies(library):
    db, book, user = library
    req = models.BookRequest(book_id=book.id, user_id=user.id, format='ebook', status='processing', created_at=datetime.now(timezone.utc)-timedelta(days=10))
    db.add(req)
    db.commit()
    await requests.update_processing_requests_status(db)
    assert req.status == 'not_found'
