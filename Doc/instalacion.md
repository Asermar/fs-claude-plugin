# Instalación de los plugins de FacturaScripts

Los plugins `fs-dev`, `fs-user`, `fs-mcp` y `fs-forja` se distribuyen desde un único marketplace, `FacturaScripts/fs-ai-plugin`, y se instalan igual de bien en Claude y en Codex, tanto en su aplicación de escritorio como en el terminal. Esta guía recoge las cuatro variantes:

| Variante | Sección |
|---|---|
| Claude Desktop (aplicación de escritorio) | [Claude Desktop](#claude-desktop) |
| ChatGPT Desktop con Codex (aplicación de escritorio) | [ChatGPT Desktop (Codex)](#chatgpt-desktop-codex) |
| Claude Code (terminal) | [Claude Code en el terminal](#claude-code-en-el-terminal) |
| Codex CLI (terminal) | [Codex en el terminal](#codex-en-el-terminal) |

En todas el proceso es el mismo: **1)** añadir el marketplace `FacturaScripts/fs-ai-plugin` y **2)** instalar los plugins que necesites. Qué hace cada plugin está en el [README](../README.md#plugins-de-facturascripts-para-claude-code-y-codex).

## Claude Desktop

### Añadir el marketplace

1. En **Configuración**, entra en **Personalización**.
2. Abre la pestaña **Plugins**.
3. Pulsa **Agregar**.
4. Elige **Agregar marketplace**.

![Menú Agregar de la pestaña Plugins de Claude Desktop, con Personalización, Plugins, Agregar y Agregar marketplace marcados](Assets/01-claude-escritorio-agregar-marketplace.png)

5. En el campo **URL**, escribe `FacturaScripts/fs-ai-plugin` (un `owner/repo` de GitHub o la URL de un repositorio Git).
6. Pulsa **Sincronizar**.

![Cuadro Agregar marketplace con la URL FacturaScripts/fs-ai-plugin y el botón Sincronizar marcados](Assets/02-claude-escritorio-url-del-marketplace.png)

### Instalar los plugins

7. Escribe `fs-` en el buscador de la pestaña **Plugins**.
8. Los cuatro plugins del marketplace aparecen en **Tuyos**. Los que muestran el distintivo **Instalado localmente** ya están instalados; si alguno muestra el botón **Agregar**, púlsalo para instalarlo.

![Pestaña Plugins filtrada por fs-, con el buscador y los cuatro plugins de FacturaScripts marcados](Assets/03-claude-escritorio-plugins-del-marketplace.png)

Después de instalar o actualizar, abre una conversación nueva para que Claude cargue las skills y los servidores MCP actuales.

## ChatGPT Desktop (Codex)

### Añadir el marketplace

1. En **Ajustes**, entra en **Complementos**.
2. Pulsa **Añadir**.
3. Elige **Añadir un marketplace**.

![Menú Añadir de Complementos en ChatGPT Desktop, con Complementos, Añadir y Añadir un marketplace marcados](Assets/04-chatgpt-escritorio-anadir-marketplace.png)

4. En el cuadro que se abre, indica el repositorio `FacturaScripts/fs-ai-plugin` y confirma.

### Instalar los plugins

5. En **Personalizar → Complementos**, abre la pestaña **Personales**: el marketplace `fs-ai-plugin` aparece con sus cuatro plugins.
6. Pulsa **+** junto a `fs-dev` para instalarlo.
7. Pulsa **+** junto a `fs-user`.
8. Pulsa **+** junto a `fs-mcp`.
9. Pulsa **+** junto a `fs-forja`.

![Pestaña Personales de Complementos con el marketplace fs-ai-plugin y el botón + de fs-dev, fs-user, fs-mcp y fs-forja marcados](Assets/05-chatgpt-escritorio-instalar-plugins.png)

Instala solo los que necesites. Después, abre un hilo nuevo para que Codex cargue las skills y los servidores MCP actuales. Los hooks se revisan y autorizan desde `/hooks`.

## Claude Code en el terminal

1. Añade el marketplace.
2. Instala los plugins que necesites (cada uno con su comando).
3. Comprueba que están instalados y activados.

```bash
claude plugin marketplace add FacturaScripts/fs-ai-plugin
claude plugin install fs-dev@fs-ai-plugin
claude plugin install fs-user@fs-ai-plugin
claude plugin install fs-mcp@fs-ai-plugin
claude plugin install fs-forja@fs-ai-plugin
claude plugin list
```

![Terminal con los comandos de Claude Code para añadir el marketplace, instalar los cuatro plugins y listarlos](Assets/06-claude-terminal-instalar.png)

`fs-mcp` y `fs-forja` avisan de que les faltan opciones por configurar: es lo esperado. Configúralas con `/plugin configure fs-mcp@fs-ai-plugin` (y `fs-forja@fs-ai-plugin`) desde una sesión de Claude Code.

Dentro de una sesión de Claude Code puedes hacer lo mismo con comandos `/plugin`:

```text
/plugin marketplace add FacturaScripts/fs-ai-plugin
/plugin install fs-dev@fs-ai-plugin
```

Tras instalar o actualizar, usa `/reload-plugins` o abre una sesión nueva.

## Codex en el terminal

1. Añade el marketplace.
2. Instala los plugins que necesites.
3. Comprueba que están instalados y activados.

```bash
codex plugin marketplace add FacturaScripts/fs-ai-plugin
codex plugin add fs-dev@fs-ai-plugin
codex plugin add fs-user@fs-ai-plugin
codex plugin add fs-mcp@fs-ai-plugin
codex plugin add fs-forja@fs-ai-plugin
codex plugin list
```

![Terminal con los comandos de Codex para añadir el marketplace, instalar los cuatro plugins y listarlos](Assets/07-codex-terminal-instalar.png)

Después, abre un hilo nuevo para que Codex cargue las skills y los servidores MCP actuales. Los hooks se revisan y autorizan desde `/hooks`; cuando cambia su definición, Codex pide una nueva revisión.

## Instalar desde una copia local

Si has clonado el repositorio (por ejemplo, para desarrollar los plugins), añade el marketplace desde su carpeta en lugar de desde GitHub:

```bash
git clone https://github.com/FacturaScripts/fs-ai-plugin
claude plugin marketplace add /ruta/local/fs-ai-plugin
codex plugin marketplace add /ruta/local/fs-ai-plugin
```

Los comandos `plugin install` y `plugin add` son los mismos de las secciones anteriores.

## Actualizar y desinstalar

```bash
# Claude Code
claude plugin marketplace update fs-ai-plugin
claude plugin uninstall fs-dev@fs-ai-plugin

# Codex
codex plugin marketplace upgrade fs-ai-plugin
codex plugin remove fs-dev@fs-ai-plugin
```

Para migrar desde el antiguo marketplace `fs-claude-plugin`, consulta el [README](../README.md#migrar-desde-fs-claude-plugin).
