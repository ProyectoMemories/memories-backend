"""Restricciones clave del modelo físico v1.8.

Cada prueba confirma que la base rechaza un dato inválido con la restricción
exacta del modelo, o que un borrado hace lo que dicen las reglas de negocio.
"""

import uuid
from typing import Any

import psycopg
import pytest

from tests.db.conftest import (
    assert_violates,
    new_album,
    new_memory,
    new_photo,
    new_user,
)


def _one(cursor: psycopg.Cursor[tuple[Any, ...]]) -> tuple[Any, ...]:
    """La única fila que debe devolver la consulta."""
    row = cursor.fetchone()
    assert row is not None
    return row


# ─── Cuentas ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("username", ["joey.flores", "ana_rios", "Luis2026"])
def test_acepta_nombres_de_usuario_validos(
    conn: psycopg.Connection, username: str
) -> None:
    new_user(conn, username)


@pytest.mark.parametrize(
    "username", [".joey", "joey.", "jo..ey", "jo", "joé", "x" * 31, "con espacio"]
)
def test_rechaza_nombres_de_usuario_invalidos(
    conn: psycopg.Connection, username: str
) -> None:
    # RN-10, D40
    with pytest.raises(psycopg.errors.CheckViolation) as error, conn.transaction():
        new_user(conn, username)
    assert error.value.diag.constraint_name == "ck_app_user_username_format"


def test_usuario_y_correo_unicos_sin_importar_mayusculas(
    conn: psycopg.Connection,
) -> None:
    # RN-09
    new_user(conn, "joey", "joey@correo.com")
    with pytest.raises(psycopg.errors.UniqueViolation) as error, conn.transaction():
        new_user(conn, "JOEY")
    assert error.value.diag.constraint_name == "uq_app_user_username_ci"

    user_id = new_user(conn, "ana")
    assert_violates(
        conn,
        "uq_app_user_email_ci",
        "UPDATE app_user SET email = 'JOEY@correo.com' WHERE id = %s",
        (user_id,),
    )


def test_cuenta_suspendida_exige_fecha_de_suspension(
    conn: psycopg.Connection,
) -> None:
    # RN-16, RN-17
    user_id = new_user(conn)
    assert_violates(
        conn,
        "ck_app_user_suspended",
        "UPDATE app_user SET status = 'suspended', email_verified_at = now() "
        "WHERE id = %s",
        (user_id,),
    )


def test_cuenta_activa_exige_correo_verificado_pero_suspendida_no(
    conn: psycopg.Connection,
) -> None:
    # v1.6, D92: una cuenta sin verificar se puede suspender.
    user_id = new_user(conn)
    assert_violates(
        conn,
        "ck_app_user_verified",
        "UPDATE app_user SET status = 'active' WHERE id = %s",
        (user_id,),
    )
    conn.execute(
        "UPDATE app_user SET status = 'suspended', suspended_at = now() WHERE id = %s",
        (user_id,),
    )


def test_updated_at_se_actualiza_solo(conn: psycopg.Connection) -> None:
    user_id = new_user(conn)
    conn.execute(
        "UPDATE app_user SET updated_at = '2000-01-01' WHERE id = %s", (user_id,)
    )
    (updated_at,) = _one(
        conn.execute("SELECT updated_at FROM app_user WHERE id = %s", (user_id,))
    )

    # El trigger reemplaza cualquier valor por now() en cada UPDATE.
    assert updated_at.year > 2000


def test_editar_foto_y_cambiar_rol_actualizan_updated_at(
    conn: psycopg.Connection,
) -> None:
    # D64: la fecha y el lugar de una foto se pueden editar (photo.updated_at) y
    # el dueño puede cambiar el rol de un miembro (RN-69, album_member.updated_at).
    owner_id = new_user(conn)
    member_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    photo_id = new_photo(conn, album_id, owner_id)
    conn.execute(
        "INSERT INTO album_member (album_id, user_id, role, updated_at) "
        "VALUES (%s, %s, 'viewer', '2000-01-01')",
        (album_id, member_id),
    )
    conn.execute(
        "UPDATE photo SET updated_at = '2000-01-01' WHERE id = %s", (photo_id,)
    )
    conn.execute(
        "UPDATE album_member SET role = 'editor' WHERE album_id = %s AND user_id = %s",
        (album_id, member_id),
    )

    (photo_updated_at,) = _one(
        conn.execute("SELECT updated_at FROM photo WHERE id = %s", (photo_id,))
    )
    (member_updated_at,) = _one(
        conn.execute(
            "SELECT updated_at FROM album_member WHERE album_id = %s AND user_id = %s",
            (album_id, member_id),
        )
    )
    assert photo_updated_at.year > 2000
    assert member_updated_at.year > 2000


# ─── Sesiones (D56) ───────────────────────────────────────────────────────


def test_sesion_hash_unico_y_vencimiento_posterior(conn: psycopg.Connection) -> None:
    user_id = new_user(conn)
    insert = (
        "INSERT INTO user_session (id, user_id, refresh_token_hash, platform, "
        "expires_at) VALUES (%s, %s, %s, 'web', %s)"
    )
    conn.execute(insert, (uuid.uuid4(), user_id, "hash-1", "2099-01-01"))

    assert_violates(
        conn,
        "uq_user_session_refresh_token",
        insert,
        (uuid.uuid4(), user_id, "hash-1", "2099-01-01"),
    )
    assert_violates(
        conn,
        "ck_user_session_expiry",
        insert,
        (uuid.uuid4(), user_id, "hash-2", "2000-01-01"),
    )


# ─── Álbum ────────────────────────────────────────────────────────────────


def test_album_tiene_exactamente_una_categoria(conn: psycopg.Connection) -> None:
    # RN-63, D35
    owner_id = new_user(conn)
    insert = (
        "INSERT INTO album (id, owner_id, name, base_category, custom_category) "
        "VALUES (%s, %s, %s, %s, %s)"
    )
    assert_violates(
        conn,
        "ck_album_one_category",
        insert,
        (uuid.uuid4(), owner_id, "Sin categoría", None, None),
    )
    assert_violates(
        conn,
        "ck_album_one_category",
        insert,
        (uuid.uuid4(), owner_id, "Dos categorías", "travel", "Mi viaje"),
    )


def test_nombre_de_album_unico_por_dueno(conn: psycopg.Connection) -> None:
    # RN-21
    owner_id = new_user(conn)
    other_owner_id = new_user(conn)
    new_album(conn, owner_id, "Viaje de promoción")

    with pytest.raises(psycopg.errors.UniqueViolation) as error, conn.transaction():
        new_album(conn, owner_id, "VIAJE DE PROMOCIÓN")
    assert error.value.diag.constraint_name == "uq_album_owner_name_ci"

    new_album(conn, other_owner_id, "Viaje de promoción")  # otro dueño: sí puede


def test_portada_debe_ser_foto_del_mismo_album(conn: psycopg.Connection) -> None:
    # RN-23, D29
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    other_album_id = new_album(conn, owner_id)
    foreign_photo_id = new_photo(conn, other_album_id, owner_id)

    assert_violates(
        conn,
        "fk_album_cover_photo",
        "UPDATE album SET cover_photo_id = %s WHERE id = %s",
        (foreign_photo_id, album_id),
    )


# ─── Fotos (RN-37 a RN-39, RN-55) ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("column", "value", "constraint"),
    [
        ("size_bytes", 5_242_881, "ck_photo_size"),
        ("mime_type", "image/gif", "ck_photo_mime_type"),
        ("latitude", -12.0464, "ck_photo_coordinates_pair"),
        ("position", 0, "ck_photo_position"),
    ],
)
def test_rechaza_fotos_invalidas(
    conn: psycopg.Connection, column: str, value: object, constraint: str
) -> None:
    owner_id = new_user(conn)
    photo_id = new_photo(conn, new_album(conn, owner_id), owner_id)
    assert_violates(
        conn,
        constraint,
        f"UPDATE photo SET {column} = %s WHERE id = %s",  # noqa: S608
        (value, photo_id),
    )


def test_la_version_del_orden_nace_en_cero_y_no_es_negativa(
    conn: psycopg.Connection,
) -> None:
    # D104: sube con cada orden guardado.
    album_id = new_album(conn, new_user(conn))
    query = "SELECT order_version FROM album WHERE id = %s"
    assert _one(conn.execute(query, (album_id,))) == (0,)
    assert_violates(
        conn,
        "ck_album_order_version",
        "UPDATE album SET order_version = -1 WHERE id = %s",
        (album_id,),
    )


def test_dos_fotos_no_comparten_posicion_pero_se_pueden_intercambiar(
    conn: psycopg.Connection,
) -> None:
    # RN-88: el UNIQUE se revisa al final de la sentencia, no fila por fila.
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    first, second = (new_photo(conn, album_id, owner_id) for _ in range(2))

    assert_violates(
        conn,
        "uq_photo_album_position",
        "UPDATE photo SET position = 2 WHERE id = %s",
        (first,),
    )
    conn.execute(
        "UPDATE photo SET position = 3 - position WHERE album_id = %s", (album_id,)
    )

    rows = conn.execute(
        "SELECT id FROM photo WHERE album_id = %s ORDER BY position", (album_id,)
    ).fetchall()
    assert rows == [(second,), (first,)]


def _standalone(
    conn: psycopg.Connection, album_id: uuid.UUID, by: uuid.UUID, position: int
) -> uuid.UUID:
    description_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO description (id, album_id, written_by, text, position) "
        "VALUES (%s, %s, %s, 'Un día de playa', %s)",
        (description_id, album_id, by, position),
    )
    return description_id


def test_la_version_del_orden_de_textos_nace_en_cero_y_no_es_negativa(
    conn: psycopg.Connection,
) -> None:
    # RN-94, D109: sube con cada orden de textos guardado.
    album_id = new_album(conn, new_user(conn))
    query = "SELECT text_order_version FROM album WHERE id = %s"
    assert _one(conn.execute(query, (album_id,))) == (0,)
    assert_violates(
        conn,
        "ck_album_text_order_version",
        "UPDATE album SET text_order_version = -1 WHERE id = %s",
        (album_id,),
    )


def test_solo_los_textos_sueltos_tienen_lugar(conn: psycopg.Connection) -> None:
    # RN-94: el suelto lleva posición (desde 1); el de una foto, no.
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    photo_id = new_photo(conn, album_id, owner_id)

    assert_violates(
        conn,
        "ck_description_standalone_position",
        "INSERT INTO description (id, album_id, written_by, text) "
        "VALUES (%s, %s, %s, 'Sin lugar')",
        (uuid.uuid4(), album_id, owner_id),
    )
    assert_violates(
        conn,
        "ck_description_standalone_position",
        "INSERT INTO description (id, album_id, photo_id, written_by, text, "
        "position) VALUES (%s, %s, %s, %s, 'De la foto', 1)",
        (uuid.uuid4(), album_id, photo_id, owner_id),
    )
    assert_violates(
        conn,
        "ck_description_position",
        "INSERT INTO description (id, album_id, written_by, text, position) "
        "VALUES (%s, %s, %s, 'Cero', 0)",
        (uuid.uuid4(), album_id, owner_id),
    )


def test_dos_textos_no_comparten_lugar_pero_se_pueden_intercambiar(
    conn: psycopg.Connection,
) -> None:
    # RN-94: el UNIQUE es diferible, como el de las fotos.
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    first = _standalone(conn, album_id, owner_id, 1)
    second = _standalone(conn, album_id, owner_id, 2)
    # Otro álbum puede usar las mismas posiciones.
    _standalone(conn, new_album(conn, owner_id, "Otro"), owner_id, 1)

    assert_violates(
        conn,
        "uq_description_album_position",
        "UPDATE description SET position = 2 WHERE id = %s",
        (first,),
    )
    conn.execute(
        "UPDATE description SET position = 3 - position WHERE album_id = %s",
        (album_id,),
    )

    rows = conn.execute(
        "SELECT id FROM description WHERE album_id = %s ORDER BY position",
        (album_id,),
    ).fetchall()
    assert rows == [(second,), (first,)]


def test_mes_sin_dia_exige_el_dia_1(conn: psycopg.Connection) -> None:
    # RN-62, RN-85: con mes y año se guarda el 1; con día, cualquiera.
    owner_id = new_user(conn)
    photo_id = new_photo(conn, new_album(conn, owner_id), owner_id)
    assert_violates(
        conn,
        "ck_photo_taken_on_first_day",
        "UPDATE photo SET taken_on = '2026-03-15' WHERE id = %s",
        (photo_id,),
    )
    conn.execute(
        "UPDATE photo SET taken_on = '2026-03-15', taken_on_precision = 'day' "
        "WHERE id = %s",
        (photo_id,),
    )
    conn.execute("UPDATE photo SET taken_on = '2026-01-01' WHERE id = %s", (photo_id,))


def test_solo_anio_exige_el_1_de_enero(conn: psycopg.Connection) -> None:
    # RN-85 (D102): con solo el año se guarda el 1 de enero.
    owner_id = new_user(conn)
    photo_id = new_photo(conn, new_album(conn, owner_id), owner_id)
    assert_violates(
        conn,
        "ck_photo_taken_on_first_day",
        "UPDATE photo SET taken_on_precision = 'year' WHERE id = %s",
        (photo_id,),
    )
    conn.execute(
        "UPDATE photo SET taken_on = '2026-01-01', taken_on_precision = 'year' "
        "WHERE id = %s",
        (photo_id,),
    )


def test_nivel_de_la_fecha_valido(conn: psycopg.Connection) -> None:
    # RN-85: solo year, month o day; nunca vacío (D102).
    owner_id = new_user(conn)
    photo_id = new_photo(conn, new_album(conn, owner_id), owner_id)
    assert_violates(
        conn,
        "ck_photo_taken_on_precision",
        "UPDATE photo SET taken_on_precision = 'week' WHERE id = %s",
        (photo_id,),
    )
    with pytest.raises(psycopg.errors.NotNullViolation), conn.transaction():
        conn.execute(
            "UPDATE photo SET taken_on_precision = NULL WHERE id = %s", (photo_id,)
        )


def test_borrar_foto_respeta_las_reglas(conn: psycopg.Connection) -> None:
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    photo_id = new_photo(conn, album_id, owner_id)
    description_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO description (id, album_id, photo_id, written_by, text) "
        "VALUES (%s, %s, %s, %s, 'Llegamos justo para el amanecer.')",
        (description_id, album_id, photo_id, owner_id),
    )
    conn.execute(
        "UPDATE album SET cover_photo_id = %s WHERE id = %s", (photo_id, album_id)
    )
    memory_id = new_memory(conn, album_id, owner_id)
    conn.execute(
        "INSERT INTO memory_item (id, memory_id, album_id, position, item_kind, "
        "photo_id) VALUES (%s, %s, %s, 1, 'photo', %s)",
        (uuid.uuid4(), memory_id, album_id, photo_id),
    )

    conn.execute("DELETE FROM photo WHERE id = %s", (photo_id,))

    # RN-64: su descripción ligada se borra con ella.
    assert not conn.execute(
        "SELECT 1 FROM description WHERE id = %s", (description_id,)
    ).fetchone()
    # RN-24: el álbum se queda sin portada.
    assert conn.execute(
        "SELECT cover_photo_id FROM album WHERE id = %s", (album_id,)
    ).fetchone() == (None,)
    # RN-58: el recuerdo y su elemento siguen; solo pierden la referencia.
    assert conn.execute(
        "SELECT photo_id FROM memory_item WHERE memory_id = %s", (memory_id,)
    ).fetchall() == [(None,)]


# ─── Recuerdo (D37, RN-56) ────────────────────────────────────────────────


def test_elementos_del_recuerdo(conn: psycopg.Connection) -> None:
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    photo_id = new_photo(conn, album_id, owner_id)
    foreign_photo_id = new_photo(conn, new_album(conn, owner_id), owner_id)
    memory_id = new_memory(conn, album_id, owner_id)
    insert = (
        "INSERT INTO memory_item (id, memory_id, album_id, position, item_kind, "
        "photo_id, description_id) VALUES (%s, %s, %s, %s, %s, %s, %s)"
    )
    conn.execute(
        insert, (uuid.uuid4(), memory_id, album_id, 1, "photo", photo_id, None)
    )

    # Dos elementos no pueden ocupar la misma posición.
    assert_violates(
        conn,
        "uq_memory_item_position",
        insert,
        (uuid.uuid4(), memory_id, album_id, 1, "photo", photo_id, None),
    )
    # Una foto de otro álbum no puede entrar al recuerdo (D32).
    assert_violates(
        conn,
        "fk_memory_item_photo",
        insert,
        (uuid.uuid4(), memory_id, album_id, 2, "photo", foreign_photo_id, None),
    )
    # Un elemento de tipo "photo" no lleva descripción.
    assert_violates(
        conn,
        "ck_memory_item_kind_photo",
        insert,
        (uuid.uuid4(), memory_id, album_id, 3, "photo", photo_id, uuid.uuid4()),
    )


def test_un_solo_enlace_activo_por_recuerdo(conn: psycopg.Connection) -> None:
    # RN-46
    owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    memory_id = new_memory(conn, album_id, owner_id)
    insert = (
        "INSERT INTO memory_link (id, memory_id, token_hash, created_by, expires_at) "
        "VALUES (%s, %s, %s, %s, now() + interval '7 days')"
    )
    first_link_id = uuid.uuid4()
    conn.execute(insert, (first_link_id, memory_id, "token-1", owner_id))

    assert_violates(
        conn,
        "uq_memory_link_active",
        insert,
        (uuid.uuid4(), memory_id, "token-2", owner_id),
    )

    # Al anular el primero, se puede crear uno nuevo.
    conn.execute(
        "UPDATE memory_link SET revoked_at = now() WHERE id = %s", (first_link_id,)
    )
    conn.execute(insert, (uuid.uuid4(), memory_id, "token-2", owner_id))


# ─── Borrar una cuenta (RN-14, RN-15) ─────────────────────────────────────


def test_borrar_cuenta_borra_sus_albumes_y_conserva_lo_subido_a_otros(
    conn: psycopg.Connection,
) -> None:
    user_id = new_user(conn)
    other_owner_id = new_user(conn)
    own_album_id = new_album(conn, user_id)
    other_album_id = new_album(conn, other_owner_id)
    photo_in_other_album = new_photo(conn, other_album_id, user_id)

    conn.execute("DELETE FROM app_user WHERE id = %s", (user_id,))

    assert not conn.execute(
        "SELECT 1 FROM album WHERE id = %s", (own_album_id,)
    ).fetchone()
    assert conn.execute(
        "SELECT uploaded_by FROM photo WHERE id = %s", (photo_in_other_album,)
    ).fetchone() == (None,)


# ─── Etiquetas (RN-41, RN-73, RN-74, D94) ────────────────────────────────


def _tag(conn: psycopg.Connection, name: str) -> uuid.UUID:
    tag_id = uuid.uuid4()
    conn.execute("INSERT INTO tag (id, name) VALUES (%s, %s)", (tag_id, name))
    return tag_id


def _put_tag(conn: psycopg.Connection, album_id: uuid.UUID, tag_id: uuid.UUID) -> None:
    conn.execute(
        "INSERT INTO album_tag (album_id, tag_id) VALUES (%s, %s)", (album_id, tag_id)
    )


def _tag_exists(conn: psycopg.Connection, tag_id: uuid.UUID) -> bool:
    return (
        conn.execute("SELECT 1 FROM tag WHERE id = %s", (tag_id,)).fetchone()
        is not None
    )


@pytest.mark.parametrize("name", ["cusco", "perú", "ñandú", "viaje_2026", "x" * 50])
def test_acepta_etiquetas_validas(conn: psycopg.Connection, name: str) -> None:
    _tag(conn, name)


@pytest.mark.parametrize(
    ("name", "constraint"),
    [
        ("Cusco", "ck_tag_name_lowercase"),
        ("PERÚ", "ck_tag_name_lowercase"),
        ("con espacio", "ck_tag_name_format"),
        ("con-guion", "ck_tag_name_format"),
        ("", "ck_tag_name_format"),
        ("x" * 51, "ck_tag_name_format"),
    ],
)
def test_rechaza_etiquetas_invalidas(
    conn: psycopg.Connection, name: str, constraint: str
) -> None:
    assert_violates(
        conn,
        constraint,
        "INSERT INTO tag (id, name) VALUES (%s, %s)",
        (uuid.uuid4(), name),
    )


def test_quitar_la_ultima_etiqueta_la_borra_y_si_otro_la_usa_no(
    conn: psycopg.Connection,
) -> None:
    owner_id = new_user(conn)
    album_a = new_album(conn, owner_id)
    album_b = new_album(conn, owner_id)
    cusco = _tag(conn, "cusco")
    _put_tag(conn, album_a, cusco)
    _put_tag(conn, album_b, cusco)

    conn.execute("DELETE FROM album_tag WHERE album_id = %s", (album_a,))
    assert _tag_exists(conn, cusco)

    conn.execute("DELETE FROM album_tag WHERE album_id = %s", (album_b,))
    assert not _tag_exists(conn, cusco)


def test_borrar_el_album_borra_sus_etiquetas_sin_uso(conn: psycopg.Connection) -> None:
    owner_id = new_user(conn)
    other_owner_id = new_user(conn)
    album_id = new_album(conn, owner_id)
    other_album_id = new_album(conn, other_owner_id)
    solo = _tag(conn, "solo_mia")
    shared = _tag(conn, "compartida")
    _put_tag(conn, album_id, solo)
    _put_tag(conn, album_id, shared)
    _put_tag(conn, other_album_id, shared)

    conn.execute("DELETE FROM album WHERE id = %s", (album_id,))

    assert not _tag_exists(conn, solo)
    assert _tag_exists(conn, shared)


def test_purgar_la_cuenta_borra_las_etiquetas_de_sus_albumes(
    conn: psycopg.Connection,
) -> None:
    # Dos álbumes de la misma cuenta con la misma etiqueta: la cascada borra
    # las dos filas de album_tag y la etiqueta se va con la última.
    owner_id = new_user(conn)
    first = new_album(conn, owner_id)
    second = new_album(conn, owner_id)
    tag_id = _tag(conn, "anayluis")
    _put_tag(conn, first, tag_id)
    _put_tag(conn, second, tag_id)

    conn.execute("DELETE FROM app_user WHERE id = %s", (owner_id,))

    assert not _tag_exists(conn, tag_id)
