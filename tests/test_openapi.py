"""El OpenAPI genera el cliente de la app (dart-dio, D57, D79)."""

from fastapi.testclient import TestClient

# El generador nombra MemoriesApi la clase raíz del paquete memories_api y
# <Tag>Api cada grupo: una etiqueta "memories" no compila.
CLIENT_ROOT_TAG = "memories"


def test_ninguna_etiqueta_choca_con_la_clase_raiz_del_cliente(
    client: TestClient,
) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    tags = {
        tag
        for operations in paths.values()
        for operation in operations.values()
        for tag in operation.get("tags", [])
    }

    assert "memory" in tags
    assert CLIENT_ROOT_TAG not in tags
