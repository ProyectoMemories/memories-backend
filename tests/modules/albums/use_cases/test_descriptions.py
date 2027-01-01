"""Casos de uso de las descripciones (A5, HU-35 a HU-39) con dobles.

Victor es el dueño, Ana editora y Luis lector (photo_scene.Photos).
Reglas: RN-15, RN-36, RN-54, RN-60, RN-64, RN-90, RN-91, RN-94; D60, D93,
D106, D109.
"""

import uuid
from dataclasses import replace
from datetime import timedelta

import pytest

from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    DescriptionNotFoundError,
    InvalidDescriptionError,
    InvalidTextOrderError,
    PhotoNotFoundError,
    TextOrderChangedError,
    TextOrderOutdatedError,
)
from app.modules.albums.use_cases.arrange_texts import ArrangeTexts
from app.modules.albums.use_cases.change_description import ChangeDescription
from app.modules.albums.use_cases.delete_description import DeleteDescription
from app.modules.albums.use_cases.description_ports import (
    DescriptionPage,
    DescriptionView,
)
from app.modules.albums.use_cases.list_descriptions import ListDescriptions
from app.modules.albums.use_cases.set_photo_description import SetPhotoDescription
from app.modules.albums.use_cases.write_description import WriteDescription
from tests.modules.albums.use_cases.photo_scene import Photos


class Texts:
    def __init__(self, photos: Photos) -> None:
        kit = photos.scene.kit
        self.photos = photos
        self.kit = kit
        self.album = photos.album
        self.gateway = kit.descriptions
        uow = kit.unit_of_work
        self.write_case = WriteDescription(kit.albums, self.gateway, uow, kit.clock)
        self.list_case = ListDescriptions(kit.albums, self.gateway)
        self.photo_case = SetPhotoDescription(
            kit.albums, kit.photos, self.gateway, uow, kit.clock
        )
        self.change_case = ChangeDescription(kit.albums, kit.photos, self.gateway, uow)
        self.delete_case = DeleteDescription(kit.albums, self.gateway, uow)
        self.arrange_case = ArrangeTexts(kit.albums, self.gateway, uow)

    def write(self, user: uuid.UUID, text: str = "Un día de playa") -> DescriptionView:
        return self.write_case.execute(user, self.album, text)

    def on_photo(
        self, user: uuid.UUID, photo_id: uuid.UUID, text: str = "La foto"
    ) -> DescriptionView:
        return self.photo_case.execute(user, self.album, photo_id, text)

    def list(self, user: uuid.UUID) -> DescriptionPage:
        return self.list_case.execute(user, self.album, None)

    def change(
        self, user: uuid.UUID, description_id: uuid.UUID, text: str
    ) -> DescriptionView:
        return self.change_case.execute(user, self.album, description_id, text)

    def delete(self, user: uuid.UUID, description_id: uuid.UUID) -> None:
        self.delete_case.execute(user, self.album, description_id)


@pytest.fixture
def texts(photos: Photos) -> Texts:
    return Texts(photos)


def _outsider(texts: Texts) -> uuid.UUID:
    return texts.kit.people.register("pedro@ejemplo.pe", "Pedro")


# HU-35 · escribir un texto suelto


def test_el_dueno_y_el_editor_escriben_un_texto_suelto(texts: Texts) -> None:
    mine = texts.write(texts.photos.owner, "  De Victor  ")
    hers = texts.write(texts.photos.editor, "De Ana")

    assert mine.description.text == "De Victor"
    assert mine.description.photo_id is None
    assert mine.author is not None
    assert mine.author.username == "victor"
    assert (mine.can_change, mine.can_delete) == (True, True)
    assert hers.author is not None
    assert hers.author.username == "ana"
    assert texts.kit.unit_of_work.commits >= 2


def test_el_lector_no_escribe_y_el_de_afuera_no_ve_el_album(texts: Texts) -> None:
    with pytest.raises(AlbumPermissionDeniedError):
        texts.write(texts.photos.viewer)
    with pytest.raises(AlbumNotFoundError):
        texts.write(_outsider(texts))
    assert texts.gateway.descriptions == {}


@pytest.mark.parametrize("text", ["", "   ", "a" * 2001])
def test_un_texto_vacio_o_largo_no_se_guarda(texts: Texts, text: str) -> None:
    with pytest.raises(InvalidDescriptionError):
        texts.write(texts.photos.owner, text)
    assert texts.gateway.descriptions == {}


# HU-36 · ver los textos sueltos


def test_todos_los_miembros_ven_los_sueltos_del_primero_escrito(texts: Texts) -> None:
    old = texts.write(texts.photos.owner, "Primero")
    texts.kit.now += timedelta(minutes=1)
    new = texts.write(texts.photos.editor, "Segundo")
    photo = texts.photos.upload()
    texts.on_photo(texts.photos.owner, photo.photo.id)

    page = texts.list(texts.photos.viewer)

    ids = [view.description.id for view in page.items]
    # Sin ordenar, el primero que se escribió va primero (RN-94, Pt2 de A5b).
    assert ids == [old.description.id, new.description.id]
    assert all(not v.can_change and not v.can_delete for v in page.items)
    assert page.next_cursor is None


def test_cada_uno_ve_lo_que_puede_hacer_con_cada_texto(texts: Texts) -> None:
    texts.write(texts.photos.owner, "De Victor")

    seen_by_ana = texts.list(texts.photos.editor).items[0]
    seen_by_victor = texts.list(texts.photos.owner).items[0]

    assert (seen_by_ana.can_change, seen_by_ana.can_delete) == (False, False)
    assert (seen_by_victor.can_change, seen_by_victor.can_delete) == (True, True)


def test_los_sueltos_van_de_a_30(texts: Texts) -> None:
    for number in range(31):
        texts.kit.now += timedelta(seconds=1)
        texts.write(texts.photos.owner, f"Texto {number}")

    first = texts.list(texts.photos.owner)
    second = texts.list_case.execute(texts.photos.owner, texts.album, first.next_cursor)

    assert len(first.items) == 30
    assert first.next_cursor is not None
    assert [v.description.text for v in second.items] == ["Texto 30"]
    assert second.next_cursor is None


def test_el_de_afuera_no_ve_los_textos(texts: Texts) -> None:
    with pytest.raises(AlbumNotFoundError):
        texts.list(_outsider(texts))


def test_el_album_cuenta_sus_textos_sueltos(texts: Texts) -> None:
    texts.write(texts.photos.owner)
    texts.write(texts.photos.editor)
    photo = texts.photos.upload()
    texts.on_photo(texts.photos.owner, photo.photo.id)

    detail = texts.kit.get_album().execute(texts.photos.viewer, texts.album)

    assert detail.standalone_description_count == 2  # P4: sin el de la foto


# HU-37 · el texto de una foto


def test_quien_subio_la_foto_le_pone_texto_y_la_foto_lo_trae(texts: Texts) -> None:
    photo = texts.photos.upload(texts.photos.editor)

    written = texts.on_photo(texts.photos.editor, photo.photo.id, " Atardecer ")

    assert written.description.photo_id == photo.photo.id
    assert written.can_change
    listed = texts.photos.list_case.execute(texts.photos.editor, texts.album, None)
    shown = listed.items[0].description
    assert shown is not None
    assert shown.description.text == "Atardecer"
    assert (shown.can_change, shown.can_delete) == (True, True)


def test_el_lector_ve_el_texto_de_la_foto_sin_botones(texts: Texts) -> None:
    photo = texts.photos.upload()
    texts.on_photo(texts.photos.owner, photo.photo.id)

    listed = texts.photos.list_case.execute(texts.photos.viewer, texts.album, None)

    shown = listed.items[0].description
    assert shown is not None
    assert (shown.can_change, shown.can_delete) == (False, False)


def test_un_editor_no_escribe_en_la_foto_de_otro(texts: Texts) -> None:
    photo = texts.photos.upload(texts.photos.owner)

    with pytest.raises(AlbumPermissionDeniedError):
        texts.on_photo(texts.photos.editor, photo.photo.id)
    with pytest.raises(AlbumPermissionDeniedError):
        texts.on_photo(texts.photos.viewer, photo.photo.id)


def test_escribir_otra_vez_reemplaza_el_texto(texts: Texts) -> None:
    photo = texts.photos.upload(texts.photos.editor)
    first = texts.on_photo(texts.photos.editor, photo.photo.id, "Primero")

    second = texts.on_photo(texts.photos.editor, photo.photo.id, "Segundo")

    assert second.description.id == first.description.id
    assert second.description.text == "Segundo"
    assert len(texts.gateway.descriptions) == 1


def test_solo_el_dueno_reemplaza_el_texto_de_otra_persona(texts: Texts) -> None:
    photo = texts.photos.upload(texts.photos.editor)
    texts.on_photo(texts.photos.owner, photo.photo.id, "De Victor")

    with pytest.raises(AlbumPermissionDeniedError):
        texts.on_photo(texts.photos.editor, photo.photo.id, "De Ana")
    replaced = texts.on_photo(texts.photos.owner, photo.photo.id, "Otra vez Victor")

    assert replaced.description.text == "Otra vez Victor"


def test_el_dueno_reemplaza_el_texto_del_editor_y_queda_como_autor(
    texts: Texts,
) -> None:
    photo = texts.photos.upload(texts.photos.editor)
    texts.on_photo(texts.photos.editor, photo.photo.id, "De Ana")

    replaced = texts.on_photo(texts.photos.owner, photo.photo.id, "De Victor")

    assert replaced.description.written_by == texts.photos.owner


def test_una_foto_de_otro_album_da_404(texts: Texts) -> None:
    with pytest.raises(PhotoNotFoundError):
        texts.on_photo(texts.photos.owner, uuid.uuid4())


def test_borrar_la_foto_borra_su_texto(texts: Texts) -> None:
    photo = texts.photos.upload()
    written = texts.on_photo(texts.photos.owner, photo.photo.id)

    texts.photos.delete_case.execute(texts.photos.owner, texts.album, photo.photo.id)

    assert written.description.id not in texts.gateway.descriptions  # RN-64


# HU-38 · corregir un texto (RN-90)


def test_su_autor_lo_corrige(texts: Texts) -> None:
    written = texts.write(texts.photos.editor, "Con un eror")

    changed = texts.change(texts.photos.editor, written.description.id, "Sin error")

    assert changed.description.text == "Sin error"
    assert changed.description.id == written.description.id


def test_el_dueno_no_corrige_lo_que_escribio_otra_persona(texts: Texts) -> None:
    written = texts.write(texts.photos.editor, "De Ana")

    with pytest.raises(AlbumPermissionDeniedError):
        texts.change(texts.photos.owner, written.description.id, "De Victor")
    with pytest.raises(AlbumPermissionDeniedError):
        texts.change(texts.photos.viewer, written.description.id, "De Luis")


def test_corregir_revisa_el_largo_y_el_album(texts: Texts) -> None:
    written = texts.write(texts.photos.owner)

    with pytest.raises(InvalidDescriptionError):
        texts.change(texts.photos.owner, written.description.id, "  ")
    with pytest.raises(DescriptionNotFoundError):
        texts.change(texts.photos.owner, uuid.uuid4(), "Hola")
    with pytest.raises(AlbumNotFoundError):
        texts.change(_outsider(texts), written.description.id, "Hola")


def test_corregir_sin_cambios_no_guarda(texts: Texts) -> None:
    written = texts.write(texts.photos.owner, "Igual")
    commits = texts.kit.unit_of_work.commits

    texts.change(texts.photos.owner, written.description.id, " Igual ")

    assert texts.kit.unit_of_work.commits == commits


def test_corregir_el_texto_de_una_foto_dice_si_puede_reemplazarlo(
    texts: Texts,
) -> None:
    photo = texts.photos.upload(texts.photos.editor)
    written = texts.on_photo(texts.photos.editor, photo.photo.id, "Uno")

    changed = texts.change(texts.photos.editor, written.description.id, "Dos")

    assert changed.description.photo_id == photo.photo.id
    assert changed.can_change


# HU-39 · borrar un texto


def test_lo_borran_su_autor_o_el_dueno(texts: Texts) -> None:
    hers = texts.write(texts.photos.editor, "De Ana")
    other = texts.write(texts.photos.editor, "Otro de Ana")

    texts.delete(texts.photos.editor, hers.description.id)
    texts.delete(texts.photos.owner, other.description.id)

    assert texts.gateway.descriptions == {}


def test_un_editor_no_borra_lo_ajeno_y_el_lector_nada(texts: Texts) -> None:
    mine = texts.write(texts.photos.owner, "De Victor")

    with pytest.raises(AlbumPermissionDeniedError):
        texts.delete(texts.photos.editor, mine.description.id)
    with pytest.raises(AlbumPermissionDeniedError):
        texts.delete(texts.photos.viewer, mine.description.id)
    with pytest.raises(AlbumNotFoundError):
        texts.delete(_outsider(texts), mine.description.id)
    assert mine.description.id in texts.gateway.descriptions


def test_borrar_un_texto_que_no_existe_da_404(texts: Texts) -> None:
    with pytest.raises(DescriptionNotFoundError):
        texts.delete(texts.photos.owner, uuid.uuid4())


def test_sin_cuenta_del_autor_solo_el_dueno_lo_borra(texts: Texts) -> None:
    hers = texts.write(texts.photos.editor, "De Ana")
    texts.gateway.descriptions[hers.description.id] = replace(
        hers.description, written_by=None
    )  # RN-15: la cuenta se eliminó

    listed = texts.list(texts.photos.owner).items[0]
    with pytest.raises(AlbumPermissionDeniedError):
        texts.delete(texts.photos.editor, hers.description.id)
    texts.delete(texts.photos.owner, hers.description.id)

    assert listed.author is None
    assert (listed.can_change, listed.can_delete) == (False, True)


def test_corregir_y_borrar_bloquean_el_album(texts: Texts) -> None:
    written = texts.write(texts.photos.editor, "De Ana")
    texts.kit.albums.locked.clear()

    texts.change(texts.photos.editor, written.description.id, "Otra")
    texts.delete(texts.photos.editor, written.description.id)

    assert texts.kit.albums.locked == [texts.album, texts.album]  # RN-90, RN-91


# HU-46 y HU-47 · ordenar los textos sueltos (A5b, RN-94)


def _three_texts(texts: Texts) -> list[uuid.UUID]:
    return [texts.write(texts.photos.owner, w).description.id for w in "ABC"]


def _listed_texts(texts: Texts) -> list[uuid.UUID]:
    return [v.description.id for v in texts.list(texts.photos.viewer).items]


def _text_version(texts: Texts) -> int:
    return texts.kit.albums.albums[texts.album].text_order_version


def test_el_dueno_y_el_editor_ordenan_los_textos(texts: Texts) -> None:
    a, b, c = _three_texts(texts)

    texts.arrange_case.execute(texts.photos.owner, texts.album, [c, a, b])
    assert _listed_texts(texts) == [c, a, b]
    texts.arrange_case.execute(texts.photos.editor, texts.album, [b, c, a])

    assert _listed_texts(texts) == [b, c, a]
    assert _text_version(texts) == 2
    # El orden de las fotos no cambia (cada sección tiene el suyo).
    assert texts.kit.albums.albums[texts.album].order_version == 0
    assert texts.album in texts.kit.albums.locked


def test_el_lector_no_ordena_los_textos_y_el_de_afuera_recibe_404(
    texts: Texts,
) -> None:
    ids = _three_texts(texts)

    with pytest.raises(AlbumPermissionDeniedError):
        texts.arrange_case.execute(texts.photos.viewer, texts.album, ids[::-1])
    with pytest.raises(AlbumNotFoundError):
        texts.arrange_case.execute(_outsider(texts), texts.album, ids[::-1])
    assert _listed_texts(texts) == ids


def test_si_los_textos_cambiaron_no_guarda_el_orden(texts: Texts) -> None:
    a, b, c = _three_texts(texts)
    photo = texts.photos.upload()
    of_photo = texts.on_photo(texts.photos.owner, photo.photo.id).description.id

    for wanted in ([a, b], [a, b, c, uuid.uuid4()], [a, b, c, of_photo]):
        with pytest.raises(TextOrderOutdatedError):
            texts.arrange_case.execute(texts.photos.owner, texts.album, wanted)
    with pytest.raises(InvalidTextOrderError):
        texts.arrange_case.execute(texts.photos.owner, texts.album, [a, b, c, a])

    assert _text_version(texts) == 0
    assert _listed_texts(texts) == [a, b, c]


def test_un_texto_nuevo_va_al_final_con_el_album_bloqueado(texts: Texts) -> None:
    a, b, c = _three_texts(texts)
    texts.arrange_case.execute(texts.photos.owner, texts.album, [c, b, a])
    texts.delete(texts.photos.owner, b)
    locked = texts.kit.albums.locked
    locked.clear()

    new = texts.write(texts.photos.editor, "D").description.id

    assert locked == [texts.album]
    assert _listed_texts(texts) == [c, a, new]


def test_un_cursor_de_textos_de_antes_de_ordenar_se_rechaza(texts: Texts) -> None:
    ids = [
        texts.write(texts.photos.owner, f"Texto {n}").description.id for n in range(31)
    ]
    first = texts.list(texts.photos.owner)
    assert first.next_cursor is not None

    texts.arrange_case.execute(texts.photos.editor, texts.album, ids[::-1])

    with pytest.raises(TextOrderChangedError):
        texts.list_case.execute(texts.photos.owner, texts.album, first.next_cursor)
