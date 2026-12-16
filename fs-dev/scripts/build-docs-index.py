#!/usr/bin/env python3
"""Genera el índice compacto de una carpeta de documentación descargada de la forja.

No es un hook: lo ejecuta la sincronización de la documentación (skill local
``fs-ai-doc``) cada vez que se vuelven a descargar las publicaciones. El índice
permite que el agente y la skill ``docs-expert`` elijan qué documentos leer con
una sola lectura, en lugar de listar la carpeta y buscar a ciegas por todo su
contenido, lo que reduce los tokens que consumen.

Por cada documento ``.md`` de la carpeta (salvo el propio índice) escribe una
línea con el nombre del archivo, su ``title`` del frontmatter con las entidades
HTML decodificadas y su número de líneas, para que el agente sepa si conviene
leerlo entero o solo una sección. Las pruebas de consumo mostraron que añadir
los encabezados de cada documento triplicaba el tamaño del índice sin elegir
mejor los documentos, así que no se incluyen.

Las fichas de plugins del catálogo de fs-user (frontmatter con ``name`` y sin
``title``) se indexan de otra forma, porque su nombre no dice qué hacen: la
línea lleva el nombre del plugin, la primera frase de su descripción, las
versiones del core compatibles (``mincore``–``maxcore``) y los plugins que
requiere. Así basta un Grep sobre el índice para elegir qué fichas abrir.

Uso: build-docs-index.py <carpeta> [--check]

Con ``--check`` no escribe nada: devuelve ``1`` si el índice falta o no
coincide con el que se generaría.

Código de salida: ``0`` si todo va bien, ``1`` si ``--check`` encuentra el
índice desactualizado y ``2`` si los argumentos no son válidos.

@author Daniel Fernández Giménez <hola@danielfg.es>
"""

from __future__ import annotations

import html
import sys
from pathlib import Path
import re
from typing import Dict, Optional, Sequence, Tuple

# Nombre del archivo de índice que se genera dentro de la carpeta.
INDEX_NAME = 'INDICE.md'

# Longitud máxima del resumen de una ficha de plugin.
MAX_SUMMARY_LEN = 110

# Marcas Markdown que se quitan del resumen de una ficha (enlaces, énfasis, viñetas y encabezados).
MARKDOWN = re.compile(r'!?\[([^\]]*)\]\([^)]*\)|[*_`>]|^\s*(?:#+|[-+]|\d+\.)\s+')

# Cabecera fija del índice de un catálogo de plugins.
PROJECTS_HEADER = """# Índice del catálogo de plugins

Generado por `scripts/build-docs-index.py`; no lo edites a mano.
Cada línea: `ficha` — plugin: resumen [core mínimo–máximo; requiere plugins].
Busca aquí con Grep (sin distinguir mayúsculas) los términos de la pregunta y
abre solo las fichas de los plugins que vayas a sugerir.

"""

# Cabecera fija del índice.
HEADER = """# Índice de la documentación

Generado por `scripts/build-docs-index.py`; no lo edites a mano.
Cada línea: `archivo` — título (número de líneas). Elige aquí los documentos que
responden a la pregunta y abre solo esos; de los largos, busca con Grep `-n` la
sección que necesites y lee solo ese tramo.

"""


def parse_doc(text: str) -> Tuple[Dict[str, str], str, int]:
    """Separa el frontmatter, el cuerpo y el número de líneas de un documento.

    Args:
        text: Contenido completo del documento.

    Returns:
        Una tupla con los campos del frontmatter (valores limpios), el cuerpo
        sin frontmatter y el número total de líneas.
    """
    lines = text.splitlines()
    fields: Dict[str, str] = {}
    start = 0
    if lines and lines[0].strip() == '---':
        for pos in range(1, len(lines)):
            if lines[pos].strip() == '---':
                start = pos + 1
                break
            key, sep, value = lines[pos].partition(':')
            if sep:
                fields[key.strip()] = clean(value)
    return fields, '\n'.join(lines[start:]), len(lines)


def summarize(body: str, name: str = '') -> str:
    """Obtiene la primera frase de la descripción de una ficha de plugin.

    Args:
        body: Cuerpo de la ficha, sin frontmatter.
        name: Nombre del plugin; las líneas que solo repiten el nombre y la
            versión (por ejemplo, ``Alias 1.00``) se saltan.

    Returns:
        La primera línea con texto útil, sin marcas Markdown, cortada en el
        primer punto o en ``MAX_SUMMARY_LEN`` caracteres con ``…``.
    """
    for line in body.splitlines():
        text = clean(MARKDOWN.sub(lambda m: m.group(1) or '', line))
        rest = re.sub(r'[\W\d_]+', ' ', text.replace(name, ' ') if name else text).split()
        if len(rest) < 2:
            continue
        match = re.search(r'[.!?](\s|$)', text)
        if match and match.end() > 20:
            text = text[:match.start() + 1]
        if len(text) > MAX_SUMMARY_LEN:
            text = text[:MAX_SUMMARY_LEN - 1].rstrip() + '…'
        return text
    return ''


def project_row(name: str, fields: Dict[str, str], body: str) -> str:
    """Construye la línea del índice de una ficha de plugin.

    Args:
        name: Nombre del archivo de la ficha.
        fields: Campos de su frontmatter.
        body: Descripción de la ficha.

    Returns:
        La línea con el plugin, su resumen, su compatibilidad y sus dependencias.
    """
    row = f'- `{name}` — {fields.get("name") or Path(name).stem}'
    summary = summarize(body, fields.get('name', ''))
    if summary:
        row += f': {summary}'
    extra = []
    core = '–'.join(v for v in (fields.get('mincore', ''), fields.get('maxcore', '')) if v)
    if core:
        extra.append(f'core {core}')
    if fields.get('require'):
        extra.append(f'requiere {fields["require"]}')
    if extra:
        row += f' [{"; ".join(extra)}]'
    return row


def clean(value: str) -> str:
    """Decodifica las entidades HTML de un texto corto y quita los espacios y comillas sobrantes.

    Args:
        value: Texto tal y como aparece en el frontmatter o en el cuerpo.

    Returns:
        El texto limpio en una sola línea.
    """
    value = ' '.join(html.unescape(html.unescape(value)).split())
    if len(value) > 1 and value[0] == value[-1] and value[0] in '"\'':
        value = value[1:-1].strip()
    return value


def build_index(folder: Path) -> str:
    """Construye el contenido del índice de una carpeta.

    Args:
        folder: Carpeta con los documentos ``.md``.

    Returns:
        El texto completo del índice, con los documentos ordenados por nombre
        sin distinguir mayúsculas. Usa la cabecera del catálogo de plugins si
        todos los documentos son fichas de plugins.
    """
    rows = []
    projects = 0
    for path in sorted(folder.glob('*.md'), key=lambda p: p.name.lower()):
        if path.name == INDEX_NAME:
            continue
        fields, body, count = parse_doc(path.read_text(encoding='utf-8', errors='replace'))
        if 'name' in fields and 'title' not in fields:
            projects += 1
            rows.append(project_row(path.name, fields, body))
        else:
            rows.append(f'- `{path.name}` — {fields.get("title") or path.stem} ({count})')
    header = PROJECTS_HEADER if rows and projects == len(rows) else HEADER
    return header + '\n'.join(rows) + '\n'


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Genera o comprueba el índice de la carpeta indicada.

    Args:
        argv: Argumentos de la línea de órdenes, sin el nombre del script.

    Returns:
        El código de salida.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    check = '--check' in args
    args = [arg for arg in args if arg != '--check']
    if len(args) != 1 or not Path(args[0]).is_dir():
        print('Uso: build-docs-index.py <carpeta> [--check]', file=sys.stderr)
        return 2

    folder = Path(args[0])
    content = build_index(folder)
    index = folder / INDEX_NAME
    if check:
        current = index.read_text(encoding='utf-8') if index.is_file() else None
        if current != content:
            print(f'{index.as_posix()} está desactualizado', file=sys.stderr)
            return 1
        return 0

    with open(index, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(content)
    print(f'{index.as_posix()}: {content.count(chr(10) + "- `")} documentos')
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
