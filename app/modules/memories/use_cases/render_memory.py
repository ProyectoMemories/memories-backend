"""Caso de uso: armar las páginas de un recuerdo después de responder (P1).

Baja los originales, arma las páginas, las sube a S3 y pasa a "listo". Si
algo falla, o si lo borraron o pasó el plazo mientras se armaba, borra lo que
alcanzó a subir y lo deja "fallido". Si la base falla, el plazo lo muestra
fallido y la limpieza recoge lo subido.
"""

import logging
import uuid
from collections.abc import Sequence
from datetime import timedelta

from app.modules.memories.entities.memory import (
    Memory,
    MemoryItem,
    MemoryOutput,
    MemoryStatus,
    page_file_key,
    thumbnail_key,
)
from app.modules.memories.use_cases.book_entries import book_entries
from app.modules.memories.use_cases.page_ports import (
    PageContent,
    PagePhoto,
    PageRenderer,
    PageStorage,
    PageStorageError,
    RenderedPage,
    UnreadablePhotoError,
)
from app.modules.memories.use_cases.ports import (
    AlbumContent,
    AlbumContentFound,
    ContentPhoto,
    MemoryGateway,
)
from app.shared.entities.clock import Clock
from app.shared.entities.ids import new_id
from app.shared.use_cases.ports import UnitOfWork

logger = logging.getLogger(__name__)


class MissingContentError(Exception):
    """Se borró una foto o un texto entre el pedido y el armado."""


# Lo que se espera que falle: se registra sin traceback.
_EXPECTED_ERRORS = (MissingContentError, PageStorageError, UnreadablePhotoError)


class RenderMemory:
    def __init__(  # noqa: PLR0913 (los puertos que usa el armado)
        self,
        content: AlbumContent,
        memories: MemoryGateway,
        storage: PageStorage,
        renderer: PageRenderer,
        unit_of_work: UnitOfWork,
        clock: Clock,
        timeout: timedelta,
    ) -> None:
        self._content = content
        self._memories = memories
        self._storage = storage
        self._renderer = renderer
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._timeout = timeout

    def execute(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> None:
        memory = self._memories.find(album_id, memory_id)
        if memory is None or memory.status is not MemoryStatus.GENERATING:
            return  # lo borraron antes de empezar
        uploaded: list[str] = []
        try:
            pages = self._render(memory)
            keys = self._upload(memory.id, pages, uploaded)
        except _EXPECTED_ERRORS as error:
            # Solo el tipo y el id: nunca textos ni nombres (design §3).
            logger.warning("Recuerdo %s fallido: %s", memory.id, type(error).__name__)
            self._give_up(memory.id, uploaded)
            return
        except Exception:
            # Cualquier otro error (Pillow, un bug): fallido al momento, sin
            # dejar a la app esperando el plazo (HU-03).
            logger.exception("Recuerdo %s fallido por un error inesperado", memory.id)
            self._give_up(memory.id, uploaded)
            return
        self._finish(memory.id, keys, uploaded)

    def _finish(
        self, memory_id: uuid.UUID, keys: list[str], uploaded: list[str]
    ) -> None:
        now = self._clock()
        if self._memories.mark_ready(memory_id, keys, now, now - self._timeout):
            self._unit_of_work.commit()
            return
        # Lo borraron mientras se armaba, o pasó el plazo y ya se ve fallido.
        self._give_up(memory_id, uploaded)

    def _render(self, memory: Memory) -> list[RenderedPage]:
        items = self._memories.items_of(memory.id)
        if not items:  # lo borraron entre find e items_of
            raise MissingContentError
        contents = self._contents(memory.album_id, items)
        if memory.output_type is MemoryOutput.COLLAGE:
            photos = [c.photo for c in contents if c.photo is not None]
            return [self._renderer.collage(photos)]
        return self._renderer.book(book_entries(contents))

    def _contents(
        self, album_id: uuid.UUID, items: Sequence[MemoryItem]
    ) -> list[PageContent]:
        """Lo de cada elemento tal como está ahora en el álbum."""
        found = self._content.find(
            album_id,
            [i.photo_id for i in items if i.photo_id is not None],
            [i.description_id for i in items if i.description_id and not i.has_photo],
        )
        # Lo que sigue (S3 y Pillow) tarda: se suelta la conexión de la base
        # antes, para no dejarla en una transacción abierta.
        self._unit_of_work.commit()
        return [self._content_of(item, found) for item in items]

    def _content_of(self, item: MemoryItem, found: AlbumContentFound) -> PageContent:
        photo = None
        if item.has_photo:
            photo = found.photos.get(item.photo_id) if item.photo_id else None
            if photo is None:
                raise MissingContentError
        text = _text_of(item, photo, found)
        if photo is None:
            return PageContent(None, text)
        return PageContent(PagePhoto(self._content.photo_file(photo.file_key)), text)

    def _upload(
        self, memory_id: uuid.UUID, pages: Sequence[RenderedPage], uploaded: list[str]
    ) -> list[str]:
        """Sube cada página y su miniatura; anota en [uploaded] lo que subió."""
        keys = []
        for page in pages:
            key = page_file_key(memory_id, new_id())
            for target, data in (
                (key, page.image),
                (thumbnail_key(key), page.thumbnail),
            ):
                self._storage.put(target, data)
                uploaded.append(target)
            keys.append(key)
        return keys

    def _give_up(self, memory_id: uuid.UUID, uploaded: list[str]) -> None:
        """Fallido (si sigue generándose) y sin lo que alcanzó a subir."""
        self._memories.mark_failed(memory_id)
        self._unit_of_work.commit()
        try:
            self._storage.delete(uploaded)
        except PageStorageError:
            logger.warning("Recuerdo %s: la limpieza recogerá lo subido", memory_id)


def _text_of(
    item: MemoryItem, photo: ContentPhoto | None, found: AlbumContentFound
) -> str | None:
    """El texto de la foto, si sigue siendo el mismo que se eligió, o el
    texto suelto."""
    if not item.has_text:
        return None
    if photo is not None:
        same = photo.description_id == item.description_id
        text = photo.description_text if same else None
    else:
        standalone = (
            found.texts.get(item.description_id) if item.description_id else None
        )
        text = standalone.text if standalone else None
    if not text:
        raise MissingContentError
    return text
