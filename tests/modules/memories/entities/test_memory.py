"""Reglas de los recuerdos (RN-31, RN-33, RN-36, RN-56, RN-57; P1 de M1)."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.memories.entities.errors import InvalidMemoryError
from app.modules.memories.entities.memory import (
    MAX_TITLE_LENGTH,
    ItemChoice,
    ItemKind,
    MemberRole,
    Memory,
    MemoryItem,
    MemoryOutput,
    MemoryStatus,
    can_generate,
    check_choices,
    memory_title,
    output_type_for,
)

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
ALBUM = uuid.uuid4()
ANA = uuid.uuid4()
LUIS = uuid.uuid4()
TIMEOUT = timedelta(minutes=10)


def _photo(position: int = 1, text: uuid.UUID | None = None) -> MemoryItem:
    kind = ItemKind.PHOTO if text is None else ItemKind.PHOTO_WITH_DESCRIPTION
    return MemoryItem(position, kind, uuid.uuid4(), text)


def _text(position: int = 1) -> MemoryItem:
    return MemoryItem(position, ItemKind.DESCRIPTION, None, uuid.uuid4())


def _memory(creator: uuid.UUID | None = ANA) -> Memory:
    generated = Memory.generate(
        album_id=ALBUM, creator_id=ANA, title="Viaje", items=[_photo()], now=NOW
    )
    return replace(generated, creator_id=creator)


def test_el_titulo_va_sin_los_bordes() -> None:
    assert memory_title("  Amanecer \n") == "Amanecer"


@pytest.mark.parametrize("raw", ["", "   ", "a" * (MAX_TITLE_LENGTH + 1)])
def test_rechaza_un_titulo_vacio_o_largo(raw: str) -> None:
    with pytest.raises(InvalidMemoryError):
        memory_title(raw)


def test_acepta_100_caracteres_con_espacios() -> None:
    assert memory_title(f"  {'á' * MAX_TITLE_LENGTH}  ") == "á" * MAX_TITLE_LENGTH


def test_generan_el_dueno_y_los_editores() -> None:
    assert can_generate(MemberRole.OWNER)
    assert can_generate(MemberRole.EDITOR)
    assert not can_generate(MemberRole.VIEWER)


def test_elementos_validos() -> None:
    check_choices(
        [
            ItemChoice(photo_id=uuid.uuid4(), with_description=True),
            ItemChoice(description_id=uuid.uuid4()),
            ItemChoice(photo_id=uuid.uuid4()),
        ],
        max_photos=10,
    )


@pytest.mark.parametrize(
    "choices",
    [
        [],
        [ItemChoice()],
        [ItemChoice(photo_id=uuid.uuid4(), description_id=uuid.uuid4())],
        [ItemChoice(description_id=uuid.uuid4(), with_description=True)],
    ],
)
def test_rechaza_vacio_o_mal_formado(choices: list[ItemChoice]) -> None:
    with pytest.raises(InvalidMemoryError):
        check_choices(choices, max_photos=10)


def test_rechaza_un_elemento_repetido() -> None:
    photo, text = uuid.uuid4(), uuid.uuid4()
    for choices in (
        [ItemChoice(photo_id=photo), ItemChoice(photo_id=photo, with_description=True)],
        [ItemChoice(description_id=text), ItemChoice(description_id=text)],
    ):
        with pytest.raises(InvalidMemoryError):
            check_choices(choices, max_photos=10)


def test_tope_de_fotos_configurable() -> None:
    choices = [ItemChoice(photo_id=uuid.uuid4()) for _ in range(3)]
    check_choices(choices, max_photos=3)
    with pytest.raises(InvalidMemoryError, match="hasta 2 fotos"):
        check_choices(choices, max_photos=2)


def test_los_textos_no_cuentan_para_el_tope() -> None:
    choices = [ItemChoice(photo_id=uuid.uuid4())] + [
        ItemChoice(description_id=uuid.uuid4()) for _ in range(5)
    ]
    check_choices(choices, max_photos=1)


def test_solo_fotos_es_collage_y_con_textos_libro() -> None:
    assert output_type_for([_photo(1), _photo(2)]) is MemoryOutput.COLLAGE
    assert output_type_for([_photo(1), _text(2)]) is MemoryOutput.BOOK
    assert output_type_for([_photo(1, uuid.uuid4())]) is MemoryOutput.BOOK
    assert output_type_for([_text(1)]) is MemoryOutput.BOOK


def test_generar_cuenta_fotos_y_textos_y_empieza_generandose() -> None:
    items = [_photo(1, uuid.uuid4()), _text(2), _photo(3)]
    memory = Memory.generate(
        album_id=ALBUM, creator_id=ANA, title=" Viaje ", items=items, now=NOW
    )

    assert memory.title == "Viaje"
    assert memory.status is MemoryStatus.GENERATING
    assert memory.output_type is MemoryOutput.BOOK
    assert (memory.photo_count, memory.text_count, memory.page_count) == (2, 2, 0)
    assert memory.generated_at == NOW


def test_generandose_por_mucho_tiempo_se_ve_como_fallido() -> None:
    memory = _memory()
    assert memory.shown_status(NOW + timedelta(minutes=9), TIMEOUT) is (
        MemoryStatus.GENERATING
    )
    assert memory.shown_status(NOW + timedelta(minutes=11), TIMEOUT) is (
        MemoryStatus.FAILED
    )
    ready = replace(memory, status=MemoryStatus.READY)
    assert ready.shown_status(NOW + timedelta(days=1), TIMEOUT) is MemoryStatus.READY


def test_quien_puede_borrar() -> None:
    memory = _memory()
    assert memory.can_be_deleted_by(LUIS, MemberRole.OWNER)
    assert memory.can_be_deleted_by(ANA, MemberRole.EDITOR)
    assert not memory.can_be_deleted_by(LUIS, MemberRole.EDITOR)
    assert not memory.can_be_deleted_by(ANA, MemberRole.VIEWER)


def test_sin_creador_solo_el_dueno() -> None:
    orphan = _memory(creator=None)
    assert orphan.can_be_deleted_by(LUIS, MemberRole.OWNER)
    assert not orphan.can_be_deleted_by(ANA, MemberRole.EDITOR)
