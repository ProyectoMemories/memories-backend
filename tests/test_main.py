"""Raíz de composición: qué adaptadores elige create_app."""

import pytest
from pydantic import SecretStr

from app.main import create_app
from app.shared.adapters.rate_limit import InMemoryRateLimiter
from app.shared.adapters.redis_rate_limiter import RedisRateLimiter
from tests.conftest import FakeEmailSender, make_settings


def test_con_redis_url_cuenta_en_redis() -> None:
    settings = make_settings().model_copy(
        update={"redis_url": SecretStr("redis://127.0.0.1:6379/0")}
    )

    app = create_app(settings, email_sender=FakeEmailSender())

    assert isinstance(app.state.rate_limiter, RedisRateLimiter)


def test_sin_redis_url_cuenta_en_memoria() -> None:
    app = create_app(make_settings(), email_sender=FakeEmailSender())

    assert isinstance(app.state.rate_limiter, InMemoryRateLimiter)


def test_las_pruebas_cuentan_en_memoria_aunque_el_env_traiga_redis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Quien sigue el README tiene REDIS_URL en su .env; las pruebas no deben usarlo."""
    monkeypatch.setenv("REDIS_URL", "redis://:clave@127.0.0.1:6380/0")

    app = create_app(make_settings(), email_sender=FakeEmailSender())

    assert isinstance(app.state.rate_limiter, InMemoryRateLimiter)


def test_las_invitaciones_tienen_su_propio_contador_de_10() -> None:
    """D96: 10 invitaciones por minuto por cuenta, aparte del límite de auth."""
    app = create_app(make_settings(), email_sender=FakeEmailSender())
    limiter = app.state.invitation_rate_limiter

    assert limiter is not app.state.rate_limiter
    assert all(limiter.hit("album_invite:ana") is None for _ in range(10))
    assert limiter.hit("album_invite:ana") is not None
    assert app.state.rate_limiter.hit("album_invite:ana") is None
