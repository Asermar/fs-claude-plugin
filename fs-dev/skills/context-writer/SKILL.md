---
name: context-writer
description: Rellena Doc/Context de un plugin, del core de FacturaScripts o de un repositorio de su ecosistema (servidores, fsmaker, apps...) a partir de su historial git y de su código, y completa los docblocks que faltan sin cambiar el código.
---

# Contexto del código a partir del historial

Úsala cuando el usuario pida rellenar, generar o actualizar el contexto de un plugin, del core o de un repositorio de
su ecosistema («rellena la carpeta Context», «genera la documentación de contexto», «documenta el código del plugin»,
«completa los docblocks») y, sin que lo pida, cuando `fs-dev:crear-documentacion` crea la estructura de `Doc/` y
`Doc/Context/` queda vacío.

Sirve igual para los repositorios del ecosistema que no son un plugin ni el core (servidores, herramientas como
fsmaker, apps, conectores...): su raíz es la del repositorio git. No escribas `Doc/Context/` ni los docblocks a mano
con el argumento de que el repositorio no es un plugin.

Hace dos cosas, siempre sin cambiar el código:

1. **`Doc/Context/`**: lee el historial git del commit más antiguo al más nuevo y el código actual, y escribe los temas,
   las decisiones y el índice `README.md` según el [contenido de Doc/Context](../../references/documentacion/contexto.md).
2. **Docblocks**: completa la documentación de los archivos, clases, propiedades y métodos que no la tienen o la tienen
   mal: PHP y, en un repositorio del ecosistema, también Python (docstrings), JavaScript y TypeScript (JSDoc). Solo
   comentarios: ni una instrucción del código cambia.

Usa como instrucciones de especialidad el perfil [`../../agents/context-writer.md`](../../agents/context-writer.md) y
léelo completo antes de actuar.

## Rutas de los scripts

Los scripts están en [`../../scripts/`](../../scripts/), relativa a este `SKILL.md`; en Claude Code equivale a
`${CLAUDE_PLUGIN_ROOT}/scripts/`. La variable `CLAUDE_PLUGIN_ROOT` no existe en el entorno de Bash: resuelve antes la
ruta absoluta de la carpeta y úsala entre comillas. En los ejemplos, `<scripts>` representa esa ruta.

```bash
python3 "<scripts>/create-doc-structure.py" "<raíz>" --check --json   # context_empty
python3 "<scripts>/doc-only-guard.py" start "<raíz>"
python3 "<scripts>/doc-only-guard.py" check "<raíz>"
python3 "<scripts>/doc-only-guard.py" stop "<raíz>"
```

`<raíz>` es la carpeta del plugin, la del core o la raíz del repositorio git.

En Windows, `python3` suele ser el alias de la Microsoft Store y no ejecuta nada: usa `py -3` (o `python`) en su lugar.

`doc-only-guard.py start` guarda un marcador en la carpeta de git del repositorio (nunca en el árbol de trabajo) y,
mientras existe, el hook de edición de fs-dev no actualiza el copyright ni ordena las clases de ese proyecto; caduca a
las 12 horas si se queda olvidado. `check` compara cada archivo de código con su versión de partida sin comentarios ni
espacios: el PHP con el tokenizador de PHP si hay `php` en el PATH, el Python con su árbol sintáctico sin docstrings y
el JavaScript y TypeScript con un tokenizador aproximado (revisa su diff). Avisa de cualquier otro archivo cambiado
fuera de `Doc/`, `AGENTS.md`, `CLAUDE.md` y `.gitignore` y termina con código 1 si hay infracciones.

## Proyectos grandes

Si el proyecto tiene muchos archivos de código, reparte el trabajo:

- Un agente lee el historial y el código y escribe `Doc/Context/`.
- Uno o varios agentes documentan el código por carpetas que no se solapan (`Model/`, `Controller/`, `Lib/`...). En
  Claude Code, cada uno es también un agente `fs-dev:context-writer` al que se le indica su carpeta, no un agente
  genérico: así sigue las mismas reglas.
- Quien coordina ejecuta `start` antes de lanzarlos y `check` y `stop` cuando todos terminan, y revisa que el índice
  de `Doc/Context/README.md` enlaza cada archivo.

## Ejecución portable

- En Claude Code, delega al agente nativo `fs-dev:context-writer` cuando esté disponible. Si el agente devuelve una
  pregunta (la URL del repositorio, acotar un historial muy largo), házsela al usuario y vuelve a delegar con la
  respuesta.
- En Codex, aplica el perfil directamente o pásalo a un subagente genérico. Si en Codex delegas en un subagente, pide
  el modelo `gpt-6.1-sol` con el esfuerzo de razonamiento predeterminado, equivalente al `model: sonnet` del perfil; si
  tu cuenta no dispone de ese modelo, usa el que esté disponible.
- Si no puedes delegar, realiza tú mismo el trabajo siguiendo el perfil.

Antes de terminar, confirma que `doc-only-guard.py check` no da infracciones y que el modo está desactivado
(`status`). Resume los archivos de `Doc/Context/` creados, los archivos de código documentados y los hallazgos. No
hagas commits.
