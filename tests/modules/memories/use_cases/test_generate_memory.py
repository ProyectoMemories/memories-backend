"""GenerateMemory (HU-01, HU-02, RN-31, RN-33, RN-56, RN-57, RN-59)."""

import uuid

import pytest

from app.modules.memories.entities.errors import (
    InvalidMemoryError,
    MemoryNotFoundError,
    MemoryPermissionDeniedError,
    TooManyMemoriesError,
)
from app.modules.memories.entities.memory import (
    ItemChoice,
    ItemKind,
    MemoryOutput,
    MemoryStatus,
)
from tests.modules.memories.use_cases.kit import MemoriesKit


@pytest.fixture
def kit() -> MemoriesKit:
    return MemoriesKit()


def test_guarda_los_elementos_en_orden_y_queda_generandose(kit: MemoriesKit) -> None:
    beach = kit.photo("En la playa")
    alone = kit.text()
    sunset = kit.photo()

    shown = kit.generate(
        [
            ItemChoice(photo_id=beach.id, with_description=True),
            ItemChoice(description_id=alone.id),
            ItemChoice(photo_id=sunset.id),
        ]
    )

    memory = shown.view.memory
    assert (memory.status, memory.output_type) == (
        MemoryStatus.GENERATING,
        MemoryOutput.BOOK,
    )
    assert (memory.photo_count, memory.text_count) == (2, 2)
    assert shown.can_delete
    assert kit.unit_of_work.commits == 1
    items = kit.memories.items_of(memory.id)
    assert [(i.position, i.kind) for i in items] == [
        (1, ItemKind.PHOTO_WITH_DESCRIPTION),
        (2, ItemKind.DESCRIPTION),
        (3, ItemKind.PHOTO),
    ]
    assert items[0].description_id == beach.description_id


def test_solo_fotos_es_un_collage(kit: MemoriesKit) -> None:
    shown = kit.generate([ItemChoice(photo_id=kit.photo("con texto").id)])
    assert shown.view.memory.output_type is MemoryOutput.COLLAGE


def test_un_editor_genera_y_un_lector_no(kit: MemoriesKit) -> None:
    choice = [ItemChoice(photo_id=kit.photo().id)]
    assert kit.generate(choice, user=kit.editor).view.memory.creator_id == kit.editor
    with pytest.raises(MemoryPermissionDeniedError):
        kit.generate(choice, user=kit.viewer)


def test_alguien_de_afuera_recibe_404(kit: MemoriesKit) -> None:
    with pytest.raises(MemoryNotFoundError):
        kit.generate([ItemChoice(photo_id=kit.photo().id)], user=uuid.uuid4())


@pytest.mark.parametrize("of", ["foto", "texto"])
def test_un_elemento_de_otro_album_es_422_sin_decir_si_existe(
    kit: MemoriesKit, of: str
) -> None:
    other_album = uuid.uuid4()
    if of == "foto":
        choice = ItemChoice(photo_id=kit.photo(album_id=other_album).id)
    else:
        text = kit.text()
        kit.content.texts[text.id] = (other_album, text)
        choice = ItemChoice(description_id=text.id)
    with pytest.raises(InvalidMemoryError) as of_other:
        kit.generate([choice])
    with pytest.raises(InvalidMemoryError) as unknown:
        kit.generate([ItemChoice(photo_id=uuid.uuid4())])
    assert of_other.value.message == unknown.value.message


def test_con_su_texto_en_una_foto_sin_texto_es_422(kit: MemoriesKit) -> None:
    with pytest.raises(InvalidMemoryError):
        kit.generate([ItemChoice(photo_id=kit.photo().id, with_description=True)])


def test_el_texto_de_una_foto_no_va_como_suelto(kit: MemoriesKit) -> None:
    photo = kit.photo("En la playa")
    assert photo.description_id is not None
    with pytest.raises(InvalidMemoryError):
        kit.generate([ItemChoice(description_id=photo.description_id)])


def test_valida_titulo_y_elementos_antes_de_consultar(kit: MemoriesKit) -> None:
    with pytest.raises(InvalidMemoryError):
        kit.generate([ItemChoice(photo_id=kit.photo().id)], title="  ")
    with pytest.raises(InvalidMemoryError):
        kit.generate([])
    assert kit.memories.memories == {}


def test_al_llegar_al_tope_es_too_many_memories(kit: MemoriesKit) -> None:
    photo = kit.photo()
    for _ in range(kit.limits.max_memories_per_user):
        kit.generate([ItemChoice(photo_id=photo.id)])
    with pytest.raises(TooManyMemoriesError):
        kit.generate([ItemChoice(photo_id=photo.id)])
    assert kit.memories.locked  # contó con el bloqueo de la persona
