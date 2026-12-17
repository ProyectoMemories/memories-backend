"""Un lugar que devuelve el buscador (A4b, HU-24, RN-35, D99).

No se guarda: la app lo muestra en la lista y, al elegirlo, arma el
`PhotoLocation` de la foto con el nombre corto que la persona ve (P5).
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Place:
    name: str  # "Machu Picchu"
    detail: str  # "Aguas Calientes, Cusco, Perú": sin calle ni código postal
    latitude: Decimal
    longitude: Decimal
