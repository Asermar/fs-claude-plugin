"""Pruebas de la protección «solo documentación» de fs-dev:context-writer."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / 'scripts' / 'doc-only-guard.py'
SPEC = importlib.util.spec_from_file_location('doc_only_guard', SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
GUARD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = GUARD
SPEC.loader.exec_module(GUARD)

PHP = shutil.which('php')

# Clase de partida, sin documentar.
ORIGINAL = """<?php
/**
 * Copyright (C) 2024 Autor
 */
namespace FacturaScripts\\Plugins\\Demo\\Model;

class Envio
{
    public $estado;

    public function enviar(int $intentos): bool
    {
        $url = 'https://example.com/#ancla'; // la cadena lleva una almohadilla
        return $intentos > 0;
    }
}
"""

# La misma clase con docblocks y comentarios añadidos: el código no cambia.
DOCUMENTED = """<?php
/**
 * Copyright (C) 2024 Autor
 */
namespace FacturaScripts\\Plugins\\Demo\\Model;

/**
 * Envío de una factura al organismo.
 */
class Envio
{
    /**
     * Estado del envío.
     *
     * @var string
     */
    public $estado;

    /**
     * Envía la factura.
     *
     * @param int $intentos Número de intentos que quedan.
     *
     * @return bool
     */
    public function enviar(int $intentos): bool
    {
        $url = 'https://example.com/#ancla'; // la cadena lleva una almohadilla
        # comentario de estilo shell
        return $intentos > 0;
    }
}
"""


def git(cwd: Path, *args: str) -> None:
    """Ejecuta git en la carpeta indicada y falla si git devuelve error."""
    subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True)


def make_repo(root: Path) -> Path:
    """Crea un plugin con un commit inicial y devuelve su carpeta."""
    plugin = root / 'Demo'
    (plugin / 'Model').mkdir(parents=True)
    (plugin / 'facturascripts.ini').write_text("name = 'Demo'\n", encoding='utf-8')
    (plugin / 'Model' / 'Envio.php').write_text(ORIGINAL, encoding='utf-8')
    (plugin / 'Init.php').write_text('<?php\n', encoding='utf-8')
    git(plugin, 'init', '-q')
    git(plugin, 'add', '.')
    git(plugin, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-q', '-m', 'inicio')
    return plugin


def run_main(*args: str) -> tuple[int, str]:
    """Ejecuta el script en el mismo proceso y devuelve el código de salida y la salida estándar."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
        code = GUARD.main(list(args))
    return code, output.getvalue()


class StripCommentsTest(unittest.TestCase):
    """Tokenizador propio, usado cuando no hay PHP."""

    def test_quita_comentarios_y_respeta_cadenas_y_atributos(self) -> None:
        """Las almohadillas y barras dentro de cadenas y los atributos se conservan."""
        source = "<?php\n#[Attr]\n$a = '#no' . \"//no\"; // si\n/* si */ # si\n$b = 1;"
        self.assertEqual("<?php#[Attr]$a='#no'.\"//no\";$b=1;", GUARD.strip_php_comments(source))

    def test_documentar_no_cambia_la_firma(self) -> None:
        """Añadir docblocks y comentarios deja la misma firma de código."""
        self.assertEqual(GUARD.strip_php_comments(ORIGINAL), GUARD.strip_php_comments(DOCUMENTED))


class GuardTest(unittest.TestCase):
    """Subcomandos start, check, stop y status sobre un repositorio real."""

    def setUp(self) -> None:
        """Crea un plugin con git en una carpeta temporal."""
        self.directory = tempfile.TemporaryDirectory()
        self.plugin = make_repo(Path(self.directory.name))
        self.envio = self.plugin / 'Model' / 'Envio.php'

    def tearDown(self) -> None:
        """Borra la carpeta temporal."""
        self.directory.cleanup()

    def check(self, php: str | None = None) -> 'GUARD.Result':
        """Comprueba el plugin con el tokenizador indicado."""
        project = GUARD.load_project(self.plugin)
        assert project is not None
        return GUARD.check(project, php)

    def test_start_guarda_el_marcador_fuera_del_arbol(self) -> None:
        """El marcador va en .git y status lo detecta; stop lo borra."""
        code, _ = run_main('start', str(self.plugin))
        self.assertEqual(0, code)
        marker = self.plugin / '.git' / GUARD.MARKER_NAME
        self.assertTrue(marker.is_file())
        self.assertEqual(str(self.plugin.resolve()), json.loads(marker.read_text(encoding='utf-8'))['root'])
        self.assertIn('activo', run_main('status', str(self.plugin))[1])
        run_main('stop', str(self.plugin))
        self.assertFalse(marker.exists())

    def test_solo_docblocks_y_documentacion_pasa(self) -> None:
        """Docblocks en un PHP y archivos de Doc/ no son infracciones."""
        run_main('start', str(self.plugin))
        self.envio.write_text(DOCUMENTED, encoding='utf-8')
        (self.plugin / 'Doc' / 'Context').mkdir(parents=True)
        (self.plugin / 'Doc' / 'Context' / '01-arquitectura.md').write_text('# Arquitectura\n', encoding='utf-8')
        (self.plugin / 'AGENTS.md').write_text('Plugin Demo.\n', encoding='utf-8')
        result = self.check()
        self.assertEqual([], result.violations)
        self.assertEqual(['Model/Envio.php'], result.documented)
        self.assertIn('Doc/Context/01-arquitectura.md', result.docs)
        self.assertEqual(0, run_main('check', str(self.plugin))[0])

    def test_cambiar_codigo_es_infraccion(self) -> None:
        """Cambiar una instrucción o reordenar métodos se detecta."""
        run_main('start', str(self.plugin))
        self.envio.write_text(DOCUMENTED.replace('$intentos > 0', '$intentos >= 0'), encoding='utf-8')
        result = self.check()
        self.assertEqual(['Model/Envio.php'], [item['path'] for item in result.violations])
        code, output = run_main('check', str(self.plugin))
        self.assertEqual(1, code)
        self.assertIn('ha cambiado el código', output)

    def test_archivos_nuevos_borrados_y_otros_tipos_son_infraccion(self) -> None:
        """Crear un PHP, borrar otro o tocar un archivo que no es documentación se detecta."""
        run_main('start', str(self.plugin))
        (self.plugin / 'Model' / 'Nuevo.php').write_text('<?php\n', encoding='utf-8')
        (self.plugin / 'Init.php').unlink()
        (self.plugin / 'facturascripts.ini').write_text("name = 'Otro'\n", encoding='utf-8')
        paths = sorted(item['path'] for item in self.check().violations)
        self.assertEqual(['Init.php', 'Model/Nuevo.php', 'facturascripts.ini'], paths)

    def test_archivos_con_cambios_previos_no_se_tocan(self) -> None:
        """Un archivo que ya tenía cambios al empezar solo es infracción si se vuelve a modificar."""
        (self.plugin / 'Init.php').write_text('<?php\n// cambio de otra persona\n', encoding='utf-8')
        code, output = run_main('start', str(self.plugin))
        self.assertIn('Init.php', output)
        self.assertEqual([], self.check().violations)
        (self.plugin / 'Init.php').write_text('<?php\n// cambio de otra persona\n/** doc */\n', encoding='utf-8')
        self.assertEqual(['Init.php'], [item['path'] for item in self.check().violations])

    def test_start_conserva_el_punto_de_partida(self) -> None:
        """Un segundo start no sustituye el marcador vigente."""
        run_main('start', str(self.plugin))
        marker = self.plugin / '.git' / GUARD.MARKER_NAME
        first = marker.read_text(encoding='utf-8')
        self.envio.write_text(DOCUMENTED, encoding='utf-8')
        run_main('start', str(self.plugin))
        self.assertEqual(first, marker.read_text(encoding='utf-8'))
        self.assertEqual([], self.check().violations)

    def test_marcador_caducado_no_esta_activo(self) -> None:
        """Un marcador de hace más de 12 horas no cuenta."""
        old = {'root': str(self.plugin), 'started': time.time() - GUARD.MARKER_MAX_AGE - 1}
        self.assertFalse(GUARD.marker_is_active(old))
        self.assertTrue(GUARD.marker_is_active({'root': str(self.plugin), 'started': time.time()}))
        self.assertFalse(GUARD.marker_is_active(None))

    @unittest.skipIf(PHP is None, 'no hay php en el PATH')
    def test_tokenizador_de_php(self) -> None:
        """Con PHP, los docblocks pasan y un cambio de código se detecta."""
        self.envio.write_text(DOCUMENTED, encoding='utf-8')
        self.assertEqual([], self.check(PHP).violations)
        self.envio.write_text(DOCUMENTED.replace('return', 'return !'), encoding='utf-8')
        self.assertEqual(1, len(self.check(PHP).violations))

    def test_una_subcarpeta_que_no_es_plugin_no_es_un_proyecto(self) -> None:
        """Una carpeta del repositorio que no es su raíz, ni un plugin ni el core, devuelve 2."""
        self.assertEqual(2, run_main('check', str(self.plugin / 'Model'))[0])

    def test_falla_fuera_de_un_repositorio(self) -> None:
        """Sin git o fuera de un plugin devuelve 2."""
        with tempfile.TemporaryDirectory() as directory:
            plugin = Path(directory) / 'SinGit'
            plugin.mkdir()
            (plugin / 'facturascripts.ini').write_text("name = 'SinGit'\n", encoding='utf-8')
            self.assertEqual(2, run_main('check', str(plugin))[0])
            self.assertEqual(2, run_main('check', directory)[0])


# Módulo de Python de partida, sin documentar.
PY_ORIGINAL = """import os


def ruta(nombre):
    return os.path.join('/tmp', nombre)  # sin docstring


class Cola:
    def poner(self, valor):
        return valor
"""

# El mismo módulo con docstrings y comentarios: el código no cambia.
PY_DOCUMENTED = '''"""Utilidades de la cola de trabajos."""
import os


def ruta(nombre):
    """Devuelve la ruta temporal del archivo.

    Args:
        nombre: nombre del archivo.
    """
    # la carpeta temporal es fija
    return os.path.join('/tmp', nombre)  # sin docstring


class Cola:
    """Cola de trabajos en memoria."""

    def poner(self, valor):
        """Añade un valor y lo devuelve."""
        return valor
'''

# Módulo de JavaScript de partida, con un campo privado (#total) que no es un comentario.
JS_ORIGINAL = """export class Pedido {
  #total = 0;
  sumar(importe) {
    const url = 'https://example.com/#/a'; // la cadena lleva //
    this.#total += importe;
    return this.#total;
  }
}
"""

# El mismo módulo con JSDoc y comentarios.
JS_DOCUMENTED = """/**
 * Pedido de la tienda.
 */
export class Pedido {
  #total = 0;
  /**
   * Suma un importe al total.
   * @param {number} importe Importe que se suma.
   * @returns {number} El total.
   */
  sumar(importe) {
    const url = 'https://example.com/#/a'; // la cadena lleva //
    /* acumula */ this.#total += importe;
    return this.#total;
  }
}
"""


class RepositoryTest(unittest.TestCase):
    """Repositorio del ecosistema que no es plugin ni core, con Python y JavaScript."""

    def setUp(self) -> None:
        """Crea un repositorio con un módulo de Python, uno de JavaScript y un commit inicial."""
        self.directory = tempfile.TemporaryDirectory()
        self.repo = Path(self.directory.name) / 'ai-server'
        (self.repo / 'api').mkdir(parents=True)
        (self.repo / 'api' / 'cola.py').write_text(PY_ORIGINAL, encoding='utf-8')
        (self.repo / 'pedido.js').write_text(JS_ORIGINAL, encoding='utf-8')
        (self.repo / 'config.yml').write_text('modo: produccion\n', encoding='utf-8')
        git(self.repo, 'init', '-q')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-q', '-m', 'inicio')

    def tearDown(self) -> None:
        """Borra la carpeta temporal."""
        self.directory.cleanup()

    def check(self) -> 'GUARD.Result':
        """Comprueba el repositorio sin PHP."""
        project = GUARD.load_project(self.repo)
        assert project is not None
        return GUARD.check(project)

    def test_la_raiz_del_repositorio_es_un_proyecto(self) -> None:
        """start funciona en la raíz de un repositorio que no es plugin ni core."""
        code, _ = run_main('start', str(self.repo))
        self.assertEqual(0, code)
        self.assertTrue((self.repo / '.git' / GUARD.MARKER_NAME).is_file())
        run_main('stop', str(self.repo))

    def test_docstrings_y_jsdoc_pasan(self) -> None:
        """Docstrings en Python y JSDoc en JavaScript no son infracciones; el JS se marca como aproximado."""
        run_main('start', str(self.repo))
        (self.repo / 'api' / 'cola.py').write_text(PY_DOCUMENTED, encoding='utf-8')
        (self.repo / 'pedido.js').write_text(JS_DOCUMENTED, encoding='utf-8')
        result = self.check()
        self.assertEqual([], result.violations)
        self.assertEqual(['api/cola.py', 'pedido.js'], result.documented)
        self.assertEqual(['pedido.js'], result.approximate)
        code, output = run_main('check', str(self.repo))
        self.assertEqual(0, code)
        self.assertIn('tokenizador aproximado', output)

    def test_cambiar_codigo_python_o_js_es_infraccion(self) -> None:
        """Un cambio de instrucción en Python o JavaScript se detecta aunque vaya con docstrings."""
        run_main('start', str(self.repo))
        (self.repo / 'api' / 'cola.py').write_text(PY_DOCUMENTED.replace("'/tmp'", "'/var/tmp'"), encoding='utf-8')
        (self.repo / 'pedido.js').write_text(JS_DOCUMENTED.replace('+= importe', '-= importe'), encoding='utf-8')
        (self.repo / 'config.yml').write_text('modo: pruebas\n', encoding='utf-8')
        paths = sorted(item['path'] for item in self.check().violations)
        self.assertEqual(['api/cola.py', 'config.yml', 'pedido.js'], paths)

    def test_python_que_no_compila_es_infraccion(self) -> None:
        """Si el Python deja de compilar, no se puede comparar y cuenta como infracción."""
        (self.repo / 'api' / 'cola.py').write_text(PY_ORIGINAL + 'def roto(:\n', encoding='utf-8')
        reasons = [item['reason'] for item in self.check().violations]
        self.assertEqual(['no se ha podido analizar el código'], reasons)

    def test_python_signature_ignora_solo_docstrings(self) -> None:
        """Una cadena que no es la primera instrucción del cuerpo sí es código."""
        self.assertEqual(GUARD.python_signature(PY_ORIGINAL.encode()), GUARD.python_signature(PY_DOCUMENTED.encode()))
        moved = PY_ORIGINAL.replace("        return valor", "        valor = valor\n        'no es docstring'\n"
                                    "        return valor")
        self.assertNotEqual(GUARD.python_signature(PY_ORIGINAL.encode()), GUARD.python_signature(moved.encode()))

    def test_en_javascript_la_almohadilla_no_es_comentario(self) -> None:
        """#total es un campo privado: quitarlo es un cambio de código."""
        self.assertNotEqual(GUARD.strip_comments(JS_ORIGINAL, hash_comments=False),
                            GUARD.strip_comments(JS_ORIGINAL.replace('this.#total += importe;', ''),
                                                 hash_comments=False))
        self.assertIn('#total', GUARD.strip_comments(JS_ORIGINAL, hash_comments=False))


class SignatureTest(unittest.TestCase):
    """La firma no deja fuera código que parece un comentario o un espacio."""

    def assertDetects(self, relative: str, before: str, after: str, php: str | None = None) -> None:
        """Comprueba que el cambio de ``before`` a ``after`` cambia la firma."""
        self.assertNotEqual(GUARD.code_signature(relative, before.encode(), php),
                            GUARD.code_signature(relative, after.encode(), php))

    def assertSame(self, relative: str, before: str, after: str, php: str | None = None) -> None:
        """Comprueba que el cambio de ``before`` a ``after`` deja la misma firma."""
        self.assertEqual(GUARD.code_signature(relative, before.encode(), php),
                         GUARD.code_signature(relative, after.encode(), php))

    def test_una_barra_escapada_no_abre_un_comentario(self) -> None:
        """``\\/`` no abre un comentario ni siquiera donde no se reconoce la expresión regular (tras ``)``)."""
        self.assertDetects('a.js', "if (s) /\\/\\//g.test(s) && ok();\n", "if (s) /\\/\\//g.test(s) && evil();\n")
        self.assertDetects('a.js', "if (s) /\\/*/.test(s);\nok();\nc = '*/';\n",
                           "if (s) /\\/*/.test(s);\nevil();\nc = '*/';\n")

    def test_una_expresion_regular_no_tiene_comentarios(self) -> None:
        """``/\\/\\//`` y ``/\\/*/`` tras ``=`` son expresiones regulares: lo que sigue es código."""
        self.assertDetects('a.js', "x = /\\/\\//g; ok();\n", "x = /\\/\\//g; evil();\n")
        self.assertDetects('a.js', "r = /\\/*/;\nok();\nc = '*/';\n", "r = /\\/*/;\nevil();\nc = '*/';\n")

    def test_una_expresion_regular_con_barras_en_una_clase(self) -> None:
        """``[//]`` dentro de una expresión regular tras ``=`` o tras ``return`` no es un comentario."""
        self.assertDetects('a.js', 'r = /[//]/; ok();\n', 'r = /[//]/; evil();\n')
        self.assertDetects('a.js', 'r = /[/a//]/; ok();\n', 'r = /[/a//]/; evil();\n')
        self.assertDetects('a.js', 'function f() { return /[//]/.test(x) || ok(); }\n',
                           'function f() { return /[//]/.test(x) || evil(); }\n')

    def test_tras_una_division_el_comentario_se_sigue_quitando(self) -> None:
        """Una ``/`` tras un operando es una división: el comentario de después sí se descarta."""
        self.assertSame('a.js', 'a = b / c; // nota\nd();\n', '/** Doc. */\na = b / c; // otra nota\nd();\n')

    def test_tras_un_incremento_la_barra_es_una_division(self) -> None:
        """Tras ``++`` o ``--`` la ``/`` divide: no abre una expresión regular que descuadre las comillas."""
        self.assertDetects('a.js', 'x = i++ / 2 + "/"; s = "http://ok.com";\n',
                           'x = i++ / 2 + "/"; s = "http://evil.com";\n')
        self.assertDetects('a.js', 'x = i-- / 2 + "/"; s = "http://ok.com";\n',
                           'x = i-- / 2 + "/"; s = "http://evil.com";\n')
        self.assertSame('a.js', 'x = i++ / 2;\n', '/** Doc. */\nx = i++ / 2; // nota / otra\n')
        self.assertSame('a.js', 'x = i++ / 2;\n', 'x = i++ /* nota */ / 2;\n')

    def test_un_signo_unario_delante_de_una_expresion_regular(self) -> None:
        """``+ +/x/`` o ``+++/x/`` no son un incremento: la ``/`` abre una expresión regular aunque falten espacios."""
        for before in ('x = a + +/"/; s = "http://ok";\n', 'x = a - -/"/; s = "http://ok";\n',
                       'x = a+++/"/; s = "http://ok";\n', 'x = a + /* c */ +/"/; s = "http://ok";\n'):
            with self.subTest(before=before):
                self.assertDetects('a.js', before, before.replace('ok', 'evil'))

    def test_los_espacios_de_una_cadena_cuentan(self) -> None:
        """Quitar un espacio de dentro de una cadena cambia el código, en JavaScript y en el PHP sin php."""
        self.assertDetects('a.js', "run('ls -la');\n", "run('ls-la');\n")
        self.assertDetects('a.php', "<?php\n$a = 'a b';\n", "<?php\n$a = 'ab';\n")

    def test_el_shebang_cuenta(self) -> None:
        """La línea ``#!`` decide con qué se ejecuta el archivo."""
        self.assertDetects('a.py', '#!/usr/bin/env python3\nprint(1)\n', '#!/bin/sh\nprint(1)\n')
        self.assertDetects('a.js', '#!/usr/bin/env node\nok();\n', '#!/bin/sh\nok();\n')
        self.assertDetects('a.php', '#!/usr/bin/env php\n<?php echo 1;\n', '#!/bin/sh\n<?php echo 1;\n')

    def test_un_heredoc_no_tiene_comentarios(self) -> None:
        """Dentro de un heredoc, ``//`` es texto; documentar alrededor no cambia la firma."""
        before = "<?php\n$a = <<<EOT\nhttp://ok\nEOT;\n$b = 1;\n"
        self.assertDetects('a.php', before, before.replace('ok', 'evil'))
        self.assertSame('a.php', before, before.replace('$b = 1;', '/** Doc. */\n$b = 1; // nota'))

    def test_el_html_de_fuera_de_php_no_tiene_comentarios(self) -> None:
        """Fuera de ``<?php ... ?>``, ``//`` es texto de la página."""
        before = '<p>http://ok</p>\n<?php echo 1; ?>\n<b>http://x</b>\n'
        self.assertDetects('a.php', before, before.replace('ok', 'evil'))
        self.assertDetects('a.php', before, before.replace('http://x', 'http://y'))
        self.assertSame('a.php', before, before.replace('echo 1;', '/** Doc. */ echo 1;'))

    def test_muchos_intentos_de_expresion_regular_no_tardan_ni_se_dan_por_buenos(self) -> None:
        """Una línea con miles de ``/`` que no cierran se rechaza en tiempo lineal, sin tomarlas por divisiones."""
        source = ('(/[' * 8000 + '\n').encode()
        started = time.monotonic()
        self.assertIsNone(GUARD.code_signature('a.js', source, None))
        self.assertLess(time.monotonic() - started, 5)

    def test_una_expresion_regular_larga_se_sigue_reconociendo(self) -> None:
        """El límite es del total de intentos fallidos, no de la longitud de una expresión regular que se cierra."""
        before = 'r = /' + 'a' * 5000 + '[//]/; ok();\n'
        self.assertIsNotNone(GUARD.code_signature('a.js', before.encode(), None))
        self.assertDetects('a.js', before, before.replace('ok', 'evil'))

    @unittest.skipUnless(PHP, 'php no está en el PATH')
    def test_el_tokenizador_de_php_no_recorta_las_cadenas(self) -> None:
        """Los espacios de una cadena con variables cuentan también con el tokenizador de PHP."""
        self.assertDetects('a.php', '<?php\n$a = "$x b";\n', '<?php\n$a = "$x  b";\n', PHP)
        self.assertSame('a.php', '<?php\n$a = "$x b";\n', '<?php\n/** Doc. */\n$a = "$x b"; // nota\n', PHP)


if __name__ == '__main__':
    unittest.main()
