#!/usr/bin/env python3
"""Garantiza que un trabajo de documentación solo cambia documentación y comentarios.

Lo usa la skill ``fs-dev:context-writer`` cuando rellena ``Doc/Context/`` y añade
docblocks al código de un plugin o del core de FacturaScripts, o de un
repositorio de su ecosistema que no es ninguno de los dos (la raíz de cualquier
repositorio git: servidores, herramientas como fsmaker, apps...). El código no
puede cambiar en ningún concepto: en los archivos de código solo pueden cambiar
comentarios, docstrings y espacios, y fuera de ellos solo la documentación
(``Doc/``, ``AGENTS.md``, ``CLAUDE.md`` y ``.gitignore``).

Lenguajes que se comparan:

- PHP: con el tokenizador de PHP (``php`` en el PATH), descartando comentarios y
  espacios. Si no hay PHP, con un tokenizador propio que quita comentarios
  respetando cadenas, heredoc y el HTML de fuera de ``<?php``, y lo indica en el
  informe. Ese tokenizador propio es aproximado: no ve dentro de una interpolación
  compleja con comillas anidadas (``"{$a['"']}'//x"``), ni un heredoc cuya
  etiqueta lleve caracteres fuera del plano básico de Unicode (``<<<😀``).
- Python: con el árbol sintáctico de ``ast``, sin docstrings; los comentarios y
  espacios no forman parte de él. Ojo: si el programa lee los docstrings en
  tiempo de ejecución (``__doc__``), este cambio no se detecta.
- JavaScript y TypeScript: con un tokenizador propio que quita los comentarios
  ``//`` y ``/* */`` respetando cadenas y expresiones regulares literales; es
  aproximado y se indica en el informe. Reconoce una expresión regular por lo que
  va antes, así que no ve la que sigue a ``)`` o a un identificador
  (``if (x) /[//]/``). Tampoco ve el texto de JSX (``<p>http://x</p>``), ni una
  comilla invertida entre comillas dentro de ``${...}`` de una plantilla
  (`` `${'`'}'//x` ``): en los dos, una ``//`` abre un comentario. Y no ve los
  cambios de solo espacios que cambian el código (un salto de línea tras
  ``return``). Si los intentos de expresión regular que no se cierran recorren
  demasiado, el archivo no se compara y cuenta como infracción.

En los tres, la línea ``#!`` del principio también se compara, y los espacios de
dentro de las cadenas cuentan.

Cualquier otro archivo cambiado fuera de la documentación es una infracción.

Subcomandos:

- ``start <ruta>``: activa el modo «solo documentación». Guarda en la carpeta de
  git del repositorio (``git rev-parse --git-path``, nunca en el árbol de trabajo)
  un marcador con el commit actual y la huella de los archivos que ya tenían
  cambios sin confirmar. Mientras el marcador existe, el hook ``post-edit.py`` no
  actualiza el copyright ni ordena las clases de ese proyecto. Si ya estaba
  activo, conserva el marcador original.
- ``check <ruta>``: compara el árbol de trabajo con el punto de partida y lista
  las infracciones: un PHP cuyo código (sin comentarios ni espacios) ha cambiado,
  un archivo que ya tenía cambios y se ha vuelto a tocar, o cualquier otro archivo
  creado, borrado o modificado fuera de la documentación. Sin ``start`` previo
  compara con ``HEAD``.
- ``stop <ruta>``: borra el marcador y devuelve el hook a su comportamiento normal.
- ``status <ruta>``: indica si el modo está activo.

Uso:
    doc-only-guard.py {start,check,stop,status} [<ruta>] [--json]

Código de salida: 0 si todo está bien, 1 si ``check`` encuentra infracciones y 2
si la ruta no es un plugin ni el core dentro de un repositorio git ni la raíz de
un repositorio git.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# Nombre del marcador dentro de la carpeta de git del repositorio.
MARKER_NAME = 'fs-ai-doc-only.json'

# Horas tras las que un marcador olvidado deja de tener efecto en el hook.
MARKER_MAX_AGE = 12 * 3600

# Rutas de documentación, relativas a la raíz del proyecto, que se pueden cambiar libremente.
DOC_FILES = ('AGENTS.md', 'CLAUDE.md', '.gitignore')
DOC_FOLDERS = ('Doc/',)

# Extensiones de JavaScript y TypeScript, que se comparan sin comentarios con el tokenizador propio.
JS_SUFFIXES = ('.js', '.mjs', '.cjs', '.jsx', '.ts', '.mts', '.cts', '.tsx')

# Extensiones de código en las que se pueden añadir comentarios o docstrings sin cambiar el código.
CODE_SUFFIXES = ('.php', '.py') + JS_SUFFIXES

# Programa PHP que imprime en JSON los tokens del archivo indicado, sin comentarios ni espacios.
PHP_TOKENS = r'''
$skip = [T_COMMENT, T_DOC_COMMENT, T_WHITESPACE];
$trim = [T_OPEN_TAG, T_OPEN_TAG_WITH_ECHO, T_CLOSE_TAG];
$out = [];
foreach (token_get_all(file_get_contents($argv[1])) as $token) {
    if (is_array($token)) {
        if (in_array($token[0], $skip, true)) {
            continue;
        }
        // Solo se recortan las etiquetas de apertura y cierre, que llevan el salto de línea o el espacio de detrás;
        // las cadenas van enteras, con sus espacios.
        $text = in_array($token[0], $trim, true) ? trim($token[1]) : $token[1];
        if ($text !== '') {
            $out[] = token_name($token[0]) . ' ' . $text;
        }
        continue;
    }
    $out[] = $token;
}
echo json_encode($out);
'''


@dataclass
class Project:
    """Plugin, core o repositorio sobre el que se trabaja y su repositorio git.

    Attributes:
        root: carpeta raíz del plugin, del core o del repositorio.
        top: raíz del repositorio git que lo contiene.
        prefix: ruta de ``root`` relativa a ``top`` con ``/`` final, o vacía si coinciden.
        marker: ruta absoluta del marcador del modo «solo documentación».
    """

    root: Path
    top: Path
    prefix: str
    marker: Path

    def relative(self, repo_path: str) -> Optional[str]:
        """Convierte una ruta relativa al repositorio en relativa al proyecto, o ``None`` si queda fuera."""
        if not repo_path.startswith(self.prefix):
            return None
        return repo_path[len(self.prefix):]


@dataclass
class Result:
    """Resultado de la comprobación.

    Attributes:
        method: tokenizador usado para comparar el PHP (``php`` o ``python``).
        documented: archivos de código con cambios solo en comentarios o docstrings.
        docs: archivos de documentación cambiados.
        violations: infracciones encontradas, con la ruta y el motivo.
        approximate: archivos JavaScript o TypeScript comparados con el tokenizador aproximado.
    """

    method: str
    documented: list[str] = field(default_factory=list)
    docs: list[str] = field(default_factory=list)
    violations: list[dict] = field(default_factory=list)
    approximate: list[str] = field(default_factory=list)


def git(cwd: Path, *args: str, binary: bool = False) -> Optional[bytes | str]:
    """Ejecuta git en la carpeta indicada y devuelve su salida, o ``None`` si falla."""
    try:
        result = subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout if binary else result.stdout.decode('utf-8', errors='replace')


def is_project_root(root: Path) -> bool:
    """Indica si la carpeta es un plugin (``facturascripts.ini``) o el core (``Core/Kernel.php``)."""
    return (root / 'facturascripts.ini').is_file() or (root / 'Core' / 'Kernel.php').is_file()


def is_repo_root(root: Path, top: Path) -> bool:
    """Indica si la carpeta es la raíz de su repositorio git (un repositorio que no es plugin ni core)."""
    return root.resolve() == top


def marker_path(folder: Path) -> Optional[Path]:
    """Devuelve la ruta absoluta del marcador en el repositorio de la carpeta, o ``None`` si no es git."""
    output = git(folder, 'rev-parse', '--git-path', MARKER_NAME)
    if not output:
        return None
    path = Path(output.strip())
    return path if path.is_absolute() else (folder / path).resolve()


def load_project(root: Path) -> Optional[Project]:
    """Localiza el repositorio git del proyecto.

    Devuelve ``None`` si no hay git o si la carpeta no es un plugin ni el core y tampoco es la raíz de su
    repositorio: una subcarpeta cualquiera dejaría fuera parte del repositorio.
    """
    if not root.is_dir():
        return None
    top = git(root, 'rev-parse', '--show-toplevel')
    marker = marker_path(root)
    if not top or marker is None:
        return None
    top_path = Path(top.strip()).resolve()
    if not is_project_root(root) and not is_repo_root(root, top_path):
        return None
    prefix = root.resolve().relative_to(top_path).as_posix()
    return Project(root.resolve(), top_path, '' if prefix == '.' else prefix + '/', marker)


def digest(path: Path) -> Optional[str]:
    """Devuelve el SHA-256 del archivo, o ``None`` si no existe."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def changed_paths(project: Project) -> dict[str, str]:
    """Devuelve los archivos del proyecto con cambios respecto a ``HEAD`` y su estado de ``git status``."""
    output = git(project.top, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--', str(project.root),
                 binary=True)
    if output is None:
        return {}
    entries = output.decode('utf-8', errors='replace').split('\0')
    changes: dict[str, str] = {}
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if 'R' in status or 'C' in status:
            # El origen del renombrado va en la entrada siguiente: también cuenta como cambiado.
            if index < len(entries) and entries[index]:
                changes[entries[index]] = 'D'
            index += 1
        changes[path] = status
    return changes


def head_commit(project: Project) -> Optional[str]:
    """Devuelve el commit actual del repositorio, o ``None`` si todavía no tiene commits."""
    output = git(project.top, 'rev-parse', '--verify', '-q', 'HEAD')
    return output.strip() if output else None


def read_marker(path: Path) -> Optional[dict]:
    """Lee el marcador; devuelve ``None`` si no existe o no es válido."""
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def marker_is_active(data: Optional[dict], now: Optional[float] = None) -> bool:
    """Indica si el marcador existe y no ha caducado."""
    if not data:
        return False
    started = data.get('started')
    if not isinstance(started, (int, float)):
        return False
    return ((now if now is not None else time.time()) - started) <= MARKER_MAX_AGE


def start(project: Project) -> dict:
    """Activa el modo «solo documentación» y devuelve el marcador."""
    current = read_marker(project.marker)
    if marker_is_active(current) and current.get('root') == str(project.root):
        return current
    data = {
        'root': str(project.root),
        'started': time.time(),
        'head': head_commit(project),
        'dirty': {path: digest(project.top / path) for path in changed_paths(project)},
    }
    project.marker.parent.mkdir(parents=True, exist_ok=True)
    project.marker.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def stop(project: Project) -> bool:
    """Desactiva el modo «solo documentación»; devuelve ``True`` si estaba activo."""
    try:
        project.marker.unlink()
    except FileNotFoundError:
        return False
    return True


def is_doc_path(relative: str) -> bool:
    """Indica si la ruta, relativa al proyecto, es documentación que se puede cambiar libremente."""
    return relative in DOC_FILES or relative.startswith(DOC_FOLDERS)


def strip_php_comments(source: str) -> str:
    """Quita los comentarios del PHP respetando las cadenas y devuelve el código sin espacios.

    Es la alternativa al tokenizador de PHP cuando no hay ``php`` en el PATH: trata
    ``//``, ``#`` (salvo ``#[`` de los atributos) y ``/* */`` como comentarios fuera
    de las cadenas con comillas simples, dobles o invertidas.
    """
    return strip_comments(source, hash_comments=True)


def strip_comments(source: str, hash_comments: bool) -> str:
    """Quita los comentarios ``//`` y ``/* */`` respetando las cadenas y devuelve el código sin espacios.

    Args:
        source: código fuente.
        hash_comments: trata también ``#`` como comentario de línea (PHP), salvo ``#[`` de los atributos. En
            JavaScript es ``False``: ``#campo`` es un campo privado.

    Las cadenas, las expresiones regulares literales de JavaScript, los heredoc y nowdoc de PHP y el HTML de fuera
    de ``<?php ... ?>`` se copian tal cual, con sus espacios: no tienen comentarios, y quitar algo de ellos dejaría
    fuera de la comparación un cambio de código. Una ``\\`` fuera de una cadena se copia con el carácter siguiente,
    para que ``\\/`` no abra un comentario. Si una de esas piezas se reconoce mal, sobra texto en la comparación
    (un falso aviso), pero no falta, salvo en los límites que enumera el docstring del módulo: una expresión regular
    tras ``)`` o tras un identificador, con una ``//`` sin escapar dentro de su ``[...]``
    (``if (x) /[//]/.test(s) && ok()``); el texto de JSX; una comilla invertida entre comillas dentro de ``${...}``;
    y, en PHP, una interpolación compleja con comillas anidadas y un heredoc con etiqueta fuera del plano básico.

    Returns:
        El código sin comentarios ni espacios.
    """
    out: list[str] = []
    word, gap = '', False
    # Racha de ``+`` o ``-`` iguales y pegados en el código fuente que acaba en ``out[signs_at - 1]``: si es par,
    # el último cierra un ``++`` o ``--``. Se mira en el fuente porque la firma pierde los espacios: ``a + +/x/``
    # (un ``+`` unario delante de una expresión regular) y ``i++ / 2`` darían el mismo ``++``.
    signs, signs_at = 0, -1
    index, length = 0, len(source)
    retries = REGEX_RETRY_FACTOR * length + REGEX_RETRY_MIN
    if hash_comments:
        index = copy_inline_html(source, 0, out)
    while index < length:
        char = source[index]
        pair = source[index:index + 2]
        if char in '\'"`':
            end = index + 1
            while end < length and source[end] != char:
                end += 2 if source[end] == '\\' else 1
            out.append(source[index:end + 1])
            index = end + 1
            word = ''
        elif pair == '/*':
            end = source.find('*/', index + 2)
            index = length if end < 0 else end + 2
            gap = True
        elif pair == '//' or (hash_comments and char == '#' and pair != '#['):
            end = index
            while end < length and source[end] != '\n' and source[end:end + 2] != '?>':
                end += 1
            index = end
            gap = True
        elif char == '\\':
            out.append(source[index:index + 2])
            index += 2
            word = ''
        elif hash_comments and pair == '?>':
            out.append(pair)
            index = copy_inline_html(source, index + 2, out)
            word = ''
        elif hash_comments and source.startswith('<<<', index):
            index = copy_heredoc(source, index, out)
            word = ''
        elif not hash_comments and char == '/' and regex_allowed(out, word, signs_at == len(out) and signs % 2 == 0):
            end, wasted = regex_end(source, index)
            retries -= wasted
            if retries < 0:
                raise RegexRetriesExhausted(index)
            out.append(source[index:end])
            index = end
            word = ''
        elif char.isspace():
            index += 1
            gap = True
        else:
            if char in '+-':
                adjacent = not gap and signs_at == len(out) and out[-1] == char
                signs = signs + 1 if adjacent else 1
                signs_at = len(out) + 1
            out.append(char)
            index += 1
            if char.isalnum() or char in '_$':
                word = char if gap else word + char
            else:
                word = ''
            gap = False
    return ''.join(out)


# Caracteres que pueden recorrer, en total y por cada carácter del archivo, los intentos de expresión regular de
# JavaScript que no se cierran. Cada intento fallido recorre hasta el final de la línea, así que una línea larga con
# muchas ``/`` haría crecer el tiempo con el cuadrado de su longitud. Al agotarse, el archivo no se puede comparar:
# tomar el resto como divisiones dejaría fuera de la comparación lo que siguiera a una ``//`` de una expresión
# regular.
REGEX_RETRY_FACTOR = 10
REGEX_RETRY_MIN = 10000


class RegexRetriesExhausted(ValueError):
    """Los intentos de expresión regular que no se cierran han recorrido más de lo que admite el archivo."""


# Palabras de JavaScript tras las que una ``/`` abre una expresión regular, no una división.
REGEX_KEYWORDS = frozenset(('return', 'typeof', 'instanceof', 'in', 'of', 'new', 'delete', 'void', 'throw', 'case',
                            'do', 'else', 'yield', 'await'))


def regex_allowed(out: list[str], word: str, after_increment: bool = False) -> bool:
    """Indica si una ``/`` de JavaScript abre una expresión regular, según lo que va antes.

    Va antes una expresión regular al principio, tras un signo de puntuación u operador, o tras una palabra como
    ``return``. Tras ``)``, ``]``, un identificador, un número o una cadena es una división, y también tras ``++`` o
    ``--``, que son el incremento o decremento de un operando (``i++ / 2``): un ``++`` delante de una expresión
    regular no es JavaScript válido. ``after_increment`` lo calcula ``strip_comments`` en el código fuente, con sus
    espacios: en ``a + +/x/`` o ``a+++/x/`` el último ``+`` es un operador y la ``/`` abre una expresión regular.

    Args:
        out: lo que se lleva copiado de la firma.
        word: la palabra que va justo antes, o vacía.
        after_increment: lo que va antes es un ``++`` o ``--`` completo, escrito junto.
    """
    if word:
        return word in REGEX_KEYWORDS
    if not out:
        return True
    if after_increment:
        return False
    return out[-1][-1] in '(,=:[!&|?{};+-*%<>~^'


def regex_end(source: str, start: int) -> tuple[int, int]:
    """Devuelve dónde acaba la expresión regular que empieza en ``start``, con sus modificadores.

    Respeta las barras escapadas y las de dentro de ``[...]``. Si llega al final de la línea sin cerrarse, no era
    una expresión regular y devuelve la posición siguiente a la ``/``, que queda como código.

    Returns:
        La posición donde sigue el código y los caracteres recorridos en vano (0 si se cerró).
    """
    index, in_class = start + 1, False
    while index < len(source) and source[index] != '\n':
        char = source[index]
        if char == '\\':
            index += 2
            continue
        if char == '[':
            in_class = True
        elif char == ']':
            in_class = False
        elif char == '/' and not in_class:
            index += 1
            while index < len(source) and (source[index].isalnum() or source[index] in '_$'):
                index += 1
            return index, 0
        index += 1
    return start + 1, index - start


def copy_inline_html(source: str, start: int, out: list[str]) -> int:
    """Copia tal cual el HTML que hay desde ``start`` hasta la siguiente apertura de PHP y devuelve dónde sigue."""
    end = source.find('<?', start)
    end = len(source) if end < 0 else end
    out.append(source[start:end])
    return end


def copy_heredoc(source: str, start: int, out: list[str]) -> int:
    """Copia tal cual el heredoc o nowdoc de PHP que empieza en ``start`` y devuelve dónde sigue.

    Si tras ``<<<`` no hay una etiqueta, copia solo esos tres caracteres. Si no encuentra la etiqueta de cierre,
    copia hasta el final.
    """
    match = re.match(r'<<<[ \t]*(["\']?)([A-Za-z_\x80-\uffff][\w\x80-\uffff]*)\1\r?\n', source[start:start + 200])
    if not match:
        out.append('<<<')
        return start + 3
    closing = re.compile(r'\n[ \t]*' + re.escape(match.group(2)) + r'(?![\w\x80-\uffff])')
    found = closing.search(source, start + match.end() - 1)
    end = len(source) if found is None else found.end()
    out.append(source[start:end])
    return end


def php_signature(content: bytes, php: Optional[str]) -> Optional[str]:
    """Devuelve la firma del código PHP sin comentarios ni espacios, o ``None`` si no se puede calcular.

    El tokenizador y el código van en dos archivos de una carpeta temporal, y a PHP solo se
    le pasan sus rutas. Así funciona también en Windows, donde ``php`` suele ser un lanzador
    ``.cmd`` o ``.bat`` que estropea un argumento ``-r`` con saltos de línea y comillas, y
    donde otro proceso no puede abrir un temporal que siga abierto.
    """
    if php:
        with tempfile.TemporaryDirectory(prefix='fs-doc-guard-') as folder:
            tokenizer = Path(folder) / 'tokens.php'
            source = Path(folder) / 'source.php'
            tokenizer.write_text('<?php\n' + PHP_TOKENS, encoding='utf-8')
            source.write_bytes(content)
            try:
                result = subprocess.run([php, '-d', 'error_reporting=0', str(tokenizer), str(source)],
                                        capture_output=True, check=False, timeout=60)
            except (OSError, subprocess.SubprocessError):
                return None
        return result.stdout.decode('utf-8', errors='replace') if result.returncode == 0 else None
    return strip_php_comments(content.decode('utf-8', errors='replace'))


def python_signature(content: bytes) -> Optional[str]:
    """Devuelve la firma del código Python sin docstrings, comentarios ni espacios, o ``None`` si no se analiza.

    Compara el árbol de ``ast``, que no guarda comentarios ni espacios, tras quitar el docstring de los módulos,
    clases y funciones (la primera instrucción del cuerpo cuando es una cadena literal).
    """
    try:
        tree = ast.parse(content)
    except (SyntaxError, ValueError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                node.body = node.body[1:]
    return ast.dump(tree, include_attributes=False)


def code_signature(relative: str, content: bytes, php: Optional[str]) -> Optional[str]:
    """Devuelve la firma del código según el lenguaje del archivo, o ``None`` si no se puede calcular.

    La línea ``#!`` del principio entra en la firma en todos los lenguajes: para Python y el tokenizador propio es un
    comentario, pero decide con qué programa se ejecuta el archivo.
    """
    shebang = content.split(b'\n', 1)[0] if content.startswith(b'#!') else b''
    if relative.endswith('.py'):
        signature = python_signature(content)
    elif relative.endswith(JS_SUFFIXES):
        try:
            signature = strip_comments(content.decode('utf-8', errors='replace'), hash_comments=False)
        except RegexRetriesExhausted:
            signature = None
    else:
        signature = php_signature(content, php)
    if signature is None or not shebang:
        return signature
    return shebang.decode('utf-8', errors='replace') + '\n' + signature


def check(project: Project, php: Optional[str] = None) -> Result:
    """Compara el árbol de trabajo con el punto de partida y devuelve las infracciones."""
    marker = read_marker(project.marker)
    active = marker_is_active(marker) and marker.get('root') == str(project.root)
    head = (marker.get('head') if active else None) or head_commit(project)
    dirty: dict = marker.get('dirty', {}) if active else {}
    result = Result('php' if php else 'python')

    for repo_path, status in sorted(changed_paths(project).items()):
        relative = project.relative(repo_path)
        if relative is None:
            continue
        current = project.top / repo_path
        if is_doc_path(relative):
            result.docs.append(relative)
            continue
        if repo_path in dirty:
            if digest(current) != dirty[repo_path]:
                result.violations.append({'path': relative, 'reason': 'ya tenía cambios sin confirmar y se ha '
                                                                     'vuelto a modificar'})
            continue
        if not relative.endswith(CODE_SUFFIXES):
            result.violations.append({'path': relative, 'reason': f'cambio fuera de la documentación ({status.strip()})'})
            continue
        if 'D' in status or not current.is_file():
            result.violations.append({'path': relative, 'reason': 'archivo de código borrado o movido'})
            continue
        original = git(project.top, 'show', f'{head}:{repo_path}', binary=True) if head else None
        if original is None:
            result.violations.append({'path': relative, 'reason': 'archivo de código nuevo: solo se puede '
                                                                 'documentar el código que ya existe'})
            continue
        if relative.endswith(JS_SUFFIXES):
            result.approximate.append(relative)
        before = code_signature(relative, original, php)
        after = code_signature(relative, current.read_bytes(), php)
        if before is None or after is None:
            result.violations.append({'path': relative, 'reason': 'no se ha podido analizar el código'})
        elif before != after:
            result.violations.append({'path': relative, 'reason': 'ha cambiado el código, no solo los comentarios '
                                                                 'o docstrings'})
        else:
            result.documented.append(relative)
    return result


def use_utf8_stdio() -> None:
    """Usa UTF-8 en la entrada y las salidas estándar, también en Windows.

    En Windows, Python usa la página de códigos local (cp1252) cuando la entrada o la salida
    es una tubería, como al ejecutarse desde un hook o desde la herramienta Bash del modelo:
    los acentos del JSON y de los mensajes llegarían corruptos. Un flujo sin ``reconfigure``
    (por ejemplo, ``io.StringIO`` en las pruebas) se deja como está.
    """
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, 'reconfigure', None)
        if reconfigure is not None:
            try:
                reconfigure(encoding='utf-8')
            except (OSError, ValueError):
                pass


def main(argv: Optional[list[str]] = None) -> int:
    """Punto de entrada: ejecuta el subcomando y devuelve el código de salida."""
    use_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('command', choices=('start', 'check', 'stop', 'status'))
    parser.add_argument('path', nargs='?', default='.',
                        help='carpeta del plugin, del core o raíz de un repositorio git')
    parser.add_argument('--json', action='store_true', help='muestra el resultado en JSON')
    args = parser.parse_args(argv)

    project = load_project(Path(args.path).expanduser().resolve())
    if project is None:
        print(f'Error: {args.path} no es un plugin ni el core dentro de un repositorio git, ni la raíz de un '
              'repositorio git.', file=sys.stderr)
        return 2

    if args.command == 'start':
        data = start(project)
        payload = {'active': True, 'head': data.get('head'), 'dirty': sorted(data.get('dirty', {}))}
        text = ['Modo «solo documentación» activo: el hook de edición no tocará el copyright ni el orden de las '
                'clases.']
        if payload['dirty']:
            text.append('Archivos que ya tenían cambios y no se deben tocar:')
            text.extend(f'  - {path}' for path in payload['dirty'])
    elif args.command == 'stop':
        payload = {'active': False, 'was_active': stop(project)}
        text = ['Modo «solo documentación» desactivado.' if payload['was_active']
                else 'El modo «solo documentación» no estaba activo.']
    elif args.command == 'status':
        active = marker_is_active(read_marker(project.marker))
        payload = {'active': active}
        text = ['Modo «solo documentación» activo.' if active else 'Modo «solo documentación» inactivo.']
    else:
        result = check(project, shutil.which('php'))
        payload = {'method': result.method, 'documented': result.documented, 'docs': result.docs,
                   'violations': result.violations, 'approximate': result.approximate}
        text = [f'Comprobación del código PHP con el tokenizador de {result.method}.']
        text.append(f'  Documentación cambiada: {len(result.docs)} archivos.')
        text.append(f'  Código con cambios solo en comentarios o docstrings: {len(result.documented)} archivos.')
        if result.method == 'python':
            text.append('  Aviso: no hay php en el PATH; la comparación del PHP es aproximada.')
        if result.approximate:
            text.append(f'  Aviso: {len(result.approximate)} archivos JavaScript o TypeScript se han comparado con un '
                        'tokenizador aproximado; revisa su diff.')
        for item in result.violations:
            text.append(f'  ! {item["path"]}: {item["reason"]}')
        if not result.violations:
            text.append('  Sin cambios en el código.')

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print('\n'.join(text))
    return 1 if args.command == 'check' and payload['violations'] else 0


if __name__ == '__main__':
    sys.exit(main())
