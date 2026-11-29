"""Controller de textos legales: la política de privacidad vigente (D84).

Vive en auth porque auth es dueño del consentimiento (RN-50), pero la ruta va
en /api/v1/legal: no es parte de la sesión.
"""

from fastapi import APIRouter, Response

from app.modules.auth.adapters.controllers.dependencies import UseCases
from app.modules.auth.adapters.presenters.responses import PrivacyPolicyResponse

legal_router = APIRouter(prefix="/api/v1/legal", tags=["legal"])


@legal_router.get("/privacy-policy")
def get_privacy_policy(
    use_cases: UseCases, response: Response
) -> PrivacyPolicyResponse:
    """Versión y texto (Markdown sencillo) de la política vigente. Pública."""
    policy = use_cases.get_privacy_policy().execute()
    # Sin caché guardada: el registro guarda la versión vigente del servidor,
    # así que nadie debe leer un texto viejo justo después de un cambio (RN-50).
    response.headers["Cache-Control"] = "no-cache"
    return PrivacyPolicyResponse(version=policy.version, text=policy.text)
