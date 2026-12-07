"""Pruebas del script que genera el índice de la documentación técnica de fs-dev."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / 'scripts' / 'build-docs-index.py'
SPEC = importlib.util.spec_from_file_location('build_docs_index', SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
INDEX = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = INDEX
SPEC.loader.exec_module(INDEX)

# Carpetas reales de documentación incluidas en fs-dev y fs-user que llevan índice.
REPO = Path(__file__).parents[2]
INDEXED_DIRS = (
    REPO / 'fs-dev' / 'references' / 'docs',
    REPO / 'fs-user' / 'references' / 'docs',
    REPO / 'fs-user' / 'references' / 'projects',
)


def run_main(*args: str) -> int:
    """Ejecuta el script en el mismo proceso, sin mostrar su salida, y devuelve el código de salida."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return INDEX.main(list(args))


def write(folder: Path, name: str, text: str) -> None:
    """Escribe un documento de prueba en UTF-8."""
    (folder / name).write_text(text, encoding='utf-8')


class BuildDocsIndexTest(unittest.TestCase):
    """Comprueba la generación y la verificación del índice."""

    def setUp(self) -> None:
        """Crea una carpeta temporal de documentación."""
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self) -> None:
        """Borra la carpeta temporal."""
        self.tmp.cleanup()

    def test_genera_una_linea_por_documento_ordenada_por_nombre(self) -> None:
        """Cada documento aparece con su título decodificado y su número de líneas."""
        write(self.folder, 'b-doc.md', '---\nid: 2\ntitle: Ver &quot;todo&quot; &amp;amp; más\n---\nTexto\nMás\n')
        write(self.folder, 'a-doc.md', '---\ntitle: "Primero"\n---\n# Primero\n')
        self.assertEqual(0, run_main(str(self.folder)))
        content = (self.folder / 'INDICE.md').read_text(encoding='utf-8')
        lines = [line for line in content.splitlines() if line.startswith('- ')]
        self.assertEqual(['- `a-doc.md` — Primero (4)', '- `b-doc.md` — Ver "todo" & más (6)'], lines)

    def test_sin_titulo_usa_el_nombre_y_no_se_indexa_a_si_mismo(self) -> None:
        """Un documento sin frontmatter usa su nombre y el propio índice no aparece."""
        write(self.folder, 'suelto.md', 'Sin frontmatter\n')
        self.assertEqual(0, run_main(str(self.folder)))
        self.assertEqual(0, run_main(str(self.folder)))
        content = (self.folder / 'INDICE.md').read_text(encoding='utf-8')
        self.assertIn('- `suelto.md` — suelto (1)', content)
        self.assertNotIn('`INDICE.md`', content)

    def test_check_detecta_indice_ausente_o_desactualizado(self) -> None:
        """--check devuelve 1 sin índice o con un documento nuevo, y 0 si coincide."""
        write(self.folder, 'uno.md', '---\ntitle: Uno\n---\n')
        self.assertEqual(1, run_main(str(self.folder), '--check'))
        self.assertFalse((self.folder / 'INDICE.md').exists())
        self.assertEqual(0, run_main(str(self.folder)))
        self.assertEqual(0, run_main(str(self.folder), '--check'))
        write(self.folder, 'dos.md', '---\ntitle: Dos\n---\n')
        self.assertEqual(1, run_main(str(self.folder), '--check'))

    def test_argumentos_invalidos(self) -> None:
        """Sin carpeta o con una carpeta inexistente devuelve 2."""
        self.assertEqual(2, run_main())
        self.assertEqual(2, run_main(str(self.folder / 'no-existe')))

    def test_fichas_de_plugins_con_resumen_compatibilidad_y_dependencias(self) -> None:
        """Las fichas del catálogo se indexan con resumen, versiones del core y plugins requeridos."""
        write(self.folder, 'POS.md', '---\nname: POS\nmincore: 2026.65\nmaxcore: 2026.72\nrequire: \n---\n'
                                     'Agrega un **punto de venta** (TPV). Con arqueos.\n\n* Más\n')
        write(self.folder, 'alias.md', '---\nname: Alias\nmincore: 2025\nmaxcore: \nrequire: Base,Otro\n---\n'
                                       '# Alias 1.00\n\nGestiona nombres alternativos de clientes y productos en todo el programa '
                                       'sin duplicar fichas ni perder el historial de documentos\n')
        write(self.folder, 'Vacio.md', '---\nname: Vacio\n---\n')
        self.assertEqual(0, run_main(str(self.folder)))
        content = (self.folder / 'INDICE.md').read_text(encoding='utf-8')
        self.assertTrue(content.startswith('# Índice del catálogo de plugins'))
        lines = [line for line in content.splitlines() if line.startswith('- ')]
        self.assertEqual('- `alias.md` — Alias: Gestiona nombres alternativos de clientes y productos en todo el programa '
                         'sin duplicar fichas ni perder el hi… [core 2025; requiere Base,Otro]', lines[0])
        self.assertEqual('- `POS.md` — POS: Agrega un punto de venta (TPV). [core 2026.65–2026.72]', lines[1])
        self.assertEqual('- `Vacio.md` — Vacio', lines[2])

    def test_carpeta_mixta_usa_la_cabecera_de_documentacion(self) -> None:
        """Si hay artículos y fichas mezclados, la cabecera es la de documentación."""
        write(self.folder, 'a.md', '---\ntitle: Artículo\n---\n')
        write(self.folder, 'B.md', '---\nname: B\n---\nHace cosas útiles con facturas\n')
        self.assertEqual(0, run_main(str(self.folder)))
        content = (self.folder / 'INDICE.md').read_text(encoding='utf-8')
        self.assertTrue(content.startswith('# Índice de la documentación'))

    def test_los_indices_incluidos_estan_actualizados(self) -> None:
        """Los INDICE.md distribuidos coinciden con la documentación incluida."""
        for folder in INDEXED_DIRS:
            with self.subTest(folder=folder.relative_to(REPO).as_posix()):
                self.assertEqual(0, run_main(str(folder), '--check'),
                                 f'Regenera el índice con scripts/build-docs-index.py {folder.relative_to(REPO).as_posix()}')


if __name__ == '__main__':
    unittest.main()
