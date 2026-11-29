"""M5 OTP login: prefix rule (19), per-phone/per-IP limits and attempts (18)."""

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db import Base
from app.models import User
from app.services import otp
from tests.dbutil import create_database, db_url, drop_database

OTP_DB = "surplus_otp_test"


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(OTP_DB)
    engine = create_async_engine(db_url(OTP_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(OTP_DB)


class FakeSms:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, message: str) -> None:
        self.sent.append((to, message))

    def last_code(self) -> str:
        return re.search(r"\d{6}", self.sent[-1][1]).group()


def clock() -> FixedClock:
    return FixedClock(datetime(2026, 11, 30, 10, 0, tzinfo=UTC))


async def test_rejects_disallowed_prefix(factory: async_sessionmaker) -> None:
    async with factory() as session:
        with pytest.raises(AppError) as exc:
            await otp.request_otp(session, "+447700900000", "1.1.1.1", clock(), FakeSms())
        assert exc.value.code == "phone_not_allowed"


async def test_per_phone_code_limit(factory: async_sessionmaker) -> None:
    sms, c = FakeSms(), clock()
    async with factory() as session:
        for _ in range(3):  # OTP_MAX_PER_PHONE_PER_HOUR
            await otp.request_otp(session, "+38761000111", "1.1.1.1", c, sms)
        with pytest.raises(AppError) as exc:
            await otp.request_otp(session, "+38761000111", "1.1.1.1", c, sms)
        assert exc.value.code == "too_many_codes"


async def test_per_ip_code_limit(factory: async_sessionmaker) -> None:
    sms, c = FakeSms(), clock()
    async with factory() as session:
        for i in range(10):  # OTP_MAX_PER_IP_PER_HOUR, distinct phones so only the IP cap trips
            await otp.request_otp(session, f"+3876100{i:04d}", "9.9.9.9", c, sms)
        with pytest.raises(AppError) as exc:
            await otp.request_otp(session, "+38761009999", "9.9.9.9", c, sms)
        assert exc.value.code == "too_many_codes"


async def test_verify_happy_path_creates_user(factory: async_sessionmaker) -> None:
    sms, c = FakeSms(), clock()
    async with factory() as session:
        await otp.request_otp(session, "+38761234567", "1.1.1.1", c, sms)
        user = await otp.verify_otp(session, "+38761234567", sms.last_code(), c)
        assert isinstance(user, User)
        assert user.phone == "+38761234567"


async def test_verify_wrong_code_locks_after_max_attempts(factory: async_sessionmaker) -> None:
    sms, c = FakeSms(), clock()
    async with factory() as session:
        await otp.request_otp(session, "+38761234567", "1.1.1.1", c, sms)
        for _ in range(5):  # OTP_MAX_ATTEMPTS wrong tries
            with pytest.raises(AppError) as exc:
                await otp.verify_otp(session, "+38761234567", "000000", c)
            assert exc.value.code == "invalid_code"
        with pytest.raises(AppError) as exc:
            await otp.verify_otp(session, "+38761234567", "000000", c)
        assert exc.value.code == "too_many_attempts"


async def test_verify_expired_code(factory: async_sessionmaker) -> None:
    sms, c = FakeSms(), clock()
    async with factory() as session:
        await otp.request_otp(session, "+38761234567", "1.1.1.1", c, sms)
        code = sms.last_code()
        c.set(c.now() + timedelta(minutes=6))  # past OTP_TTL_MINUTES
        with pytest.raises(AppError) as exc:
            await otp.verify_otp(session, "+38761234567", code, c)
        assert exc.value.code == "invalid_code"
