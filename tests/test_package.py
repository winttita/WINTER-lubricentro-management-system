"""El paquete de release debe incluir todos los modulos que usa la app."""
import ast
import asyncio
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _modulos_usados():
    """Modulos de la raiz importados, directa o indirectamente, por la app."""
    pendientes = [ROOT / "app.py", *(ROOT / "pages").glob("*.py")]
    usados = {"app.py"}
    while pendientes:
        arbol = ast.parse(pendientes.pop().read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                nombres = [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom):
                nombres = [nodo.module or ""]
            else:
                continue
            for nombre in nombres:
                archivo = f"{nombre}.py"
                if archivo not in usados and (ROOT / archivo).is_file():
                    usados.add(archivo)
                    pendientes.append(ROOT / archivo)
    return usados


def _copiados(ruta, prefijo):
    lineas = (ROOT / ruta).read_text(encoding="utf-8").splitlines()
    return "\n".join(li for li in lineas if li.strip().lower().startswith(prefijo))


@pytest.mark.parametrize("ruta, prefijo, plantilla", [
    (".github/workflows/release.yml", "copy-item", "Copy-Item {} "),
    ("build/build_windows.bat", "copy", '"%ROOT%\\{}"'),
])
def test_paquete_incluye_todos_los_modulos(ruta, prefijo, plantilla):
    copiados = _copiados(ruta, prefijo)
    faltan = sorted(m for m in _modulos_usados() if plantilla.format(m) not in copiados)
    assert not faltan, f"{ruta} no copia: {faltan}"


def test_launcher_solo_escucha_en_la_propia_pc():
    launcher = (ROOT / "build" / "launcher.py").read_text(encoding="utf-8")
    assert 'STREAMLIT_ADDRESS = "127.0.0.1"' in launcher
    assert '"--server.address", STREAMLIT_ADDRESS' in launcher


def test_las_versiones_instaladas_sirven_imagenes():
    """streamlit 1.60 con starlette 1.10 o posterior no entrega imágenes (logo)."""
    from starlette.responses import Response
    from streamlit.web.server.starlette.starlette_gzip_middleware import MediaAwareGZipMiddleware

    enviados = []

    async def recibir():
        return {"type": "http.request"}

    async def enviar(mensaje):
        enviados.append(mensaje["type"])

    app = MediaAwareGZipMiddleware(Response(b"x" * 5000, media_type="image/png"))
    peticion = {"type": "http", "method": "GET", "path": "/", "headers": [(b"accept-encoding", b"gzip")]}
    asyncio.run(app(peticion, recibir, enviar))
    assert enviados == ["http.response.start", "http.response.body"]
