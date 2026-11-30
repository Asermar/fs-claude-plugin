---
name: fsmaker
description: Explica y usa la herramienta CLI fsmaker para generar automáticamente la estructura base de plugins, modelos, controladores, extensiones, tests y otros archivos de FacturaScripts.
---

# Skill: fsmaker — Generador de Código para FacturaScripts

`fsmaker` es una herramienta de línea de comandos (CLI) que genera automáticamente los archivos con la estructura base necesaria para desarrollar plugins en FacturaScripts. Evita escribir código repetitivo a mano y garantiza que los archivos siguen las convenciones del framework.

## Versión y comandos disponibles

Los comandos y sus opciones cambian entre versiones: comprueba siempre la versión instalada y la ayuda del comando antes de usarlo.

```bash
fsmaker --version
fsmaker list
fsmaker model --help
```

La tabla siguiente corresponde a fsmaker 2.3.0:

| Comando | Descripción |
|---------|-------------|
| `plugin` | Crea la estructura básica de un nuevo plugin |
| `model` | Crea un nuevo modelo con su tabla XML y, opcionalmente, su ListController y EditController |
| `controller` | Crea un nuevo controlador (Controller, ListController o EditController) |
| `view` | Crea una vista Twig en la carpeta View |
| `extension` | Crea una extensión de tabla, modelo, controlador, XMLView o vista |
| `init` | Crea un archivo Init.php para el plugin |
| `cron` | Crea un archivo Cron.php para el plugin |
| `cronjob` | Crea un nuevo CronJob y lo registra en Cron.php |
| `worker` | Crea un nuevo Worker y lo registra en Init.php |
| `migration` | Crea una nueva migración |
| `mod` | Crea un mod para Modelos (Calculator, HTML Header, Line, Footer) |
| `api` | Crea un controlador de API personalizado y registra su ruta en Init.php |
| `test` | Crea un nuevo test para el plugin |
| `run-tests` | Ejecuta los tests de FacturaScripts |
| `translations` | Actualiza los archivos de traducción |
| `upgrade` | Actualiza archivos PHP, XML, Twig e INI del plugin |
| `upgrade-bs5` | Actualiza las vistas XML de Bootstrap 4 a Bootstrap 5 |
| `github-action` | Gestiona archivos de GitHub Actions para el plugin |
| `github-run` | Ejecuta un workflow de GitHub Actions con `gh workflow run` |
| `gitignore` | Crea un archivo .gitignore para FacturaScripts |
| `docs` | Crea o completa la estructura de documentación (`Doc/`, `AGENTS.md` y `CLAUDE.md`); solo en versiones posteriores a la 2.3.0 |
| `zip` | Genera un archivo ZIP del plugin actual |

---

## Uso desde un agente: sin preguntas

Un agente no tiene terminal interactiva, así que **no puede responder a las preguntas de fsmaker**. Las versiones posteriores a la 2.3.0 aceptan todos los datos como opciones:

- Pasa siempre los datos como opciones y añade `-n` (`--no-interaction`). Sin terminal, fsmaker ya no pregunta nada, pero `-n` lo garantiza también en Windows, donde no se detecta.
- Si falta un dato obligatorio o alguno no es válido, fsmaker termina con código 1, indica la opción que falta y **no crea nada**. Corrige la opción y repite.
- Antes de usar un comando, mira `fsmaker <comando> --help`. Si no aparecen las opciones de esta skill (`--name`, `--fields`...), la versión instalada es la 2.3.0 o anterior y solo funciona preguntando: crea los archivos a mano siguiendo la skill correspondiente, o pide al usuario que ejecute fsmaker en su terminal o que lo actualice (`composer global update facturascripts/fsmaker`).
- Revisa siempre los archivos generados: son plantillas base.

### Opciones de cada comando

| Comando | Opciones |
|---|---|
| `plugin` | `--name` |
| `model` | `--name`, `--table`, `--fields`, `--default-fields`, `--edit-controller`, `--list-controller`, `--menu`, `--title` |
| `controller` | `--type` (`controller`, `list`, `edit`), `--name`, `--view` (solo `controller`), `--fields`, `--default-fields`, `--menu`, `--title` |
| `extension` | `--type` (`table`, `model`, `controller`, `xmlview`, `view`), `--name`, `--fields` (solo `table` y `xmlview`) |
| `mod` | `--type` (`Calculator`, `SalesHeaderHTML`, `PurchasesHeaderHTML`, `SalesLineHTML`, `PurchasesLineHTML`, `SalesFooterHTML`, `PurchasesFooterHTML`) |
| `worker` | `--name`, `--events` (`insert`, `update`, `save`, `delete`, `all`, separados por comas) con `--model`, y/o `--event` (evento personalizado) |
| `migration`, `cronjob`, `test`, `view` | `--name` |
| `api` | `--name`, `--endpoint` (empieza por `/api/3/`) |
| `github-action` | `--type` (`all`, `test`, `release`; por defecto `all`) |
| `github-run` | `--workflow` (archivo de `.github/workflows`, Ej: `tests.yml`) |

`init`, `cron`, `docs`, `gitignore`, `translations`, `upgrade`, `upgrade-bs5` y `zip` no preguntan nada. `run-tests` recibe la ruta de FacturaScripts como argumento.

Sin terminal, `--menu` vale `admin`, `--title` el nombre del modelo y las opciones sin valor (`--edit-controller`, `--list-controller`, `--view`) que no se pasan se entienden como «no».

### Formato de `--fields`

Campos separados por comas, cada uno `nombre:tipo[(longitud)][!][*]`. Pon el valor entre comillas.

| Parte | Significado |
|---|---|
| `nombre` | Empieza por letra minúscula; solo minúsculas, números y guiones bajos. No puede ser `action`, `activetab` ni `code` |
| `tipo` | `serial`, `integer` (`int`), `float` (`double`), `boolean` (`bool`), `string` (`varchar`), `text`, `timestamp` (`datetime`), `date` o `time` |
| `(longitud)` | Solo en `string`; por defecto 100 |
| `!` | Campo obligatorio (`NOT NULL`) |
| `*` | Clave primaria. Un `serial` siempre lo es |

- Si no hay clave primaria, el primer campo pasa a serlo. En `extension` no se admite `serial` ni `*`, porque la tabla ya tiene la suya.
- Los campos numéricos se generan sin máximo ni mínimo, y los `float` admiten decimales.
- `--default-fields` añade delante los campos habituales: `id` (serial), `creation_date`, `last_update`, `nick`, `last_nick` y `name`, con su lógica en el modelo (fecha de creación, usuario...). Puede usarse solo o con `--fields`.
- Los campos con nombre `codcliente`, `codproveedor`, `codserie`, `idcontacto`, `nick` o `last_nick` reciben su clave ajena y un widget `select`/`autocomplete` en el XMLView.

---

## Ejemplos

Todos se ejecutan desde la raíz del plugin, salvo `plugin`, que se ejecuta en la carpeta donde se creará el plugin (normalmente `Plugins/`).

### Crear un plugin

```bash
fsmaker plugin -n --name=MiPlugin
```

Crea la carpeta `MiPlugin/` con su estructura, `facturascripts.ini`, `Init.php`, `Cron.php`, traducciones y, en las versiones con el comando `docs`, la estructura de documentación. La descripción y la versión mínima se editan después en `facturascripts.ini`. Para completar la documentación de un plugin existente, usa la skill `fs-dev:crear-documentacion`.

### Crear modelo + tabla XML (+ controladores)

```bash
fsmaker model -n --name=Proyecto --table=proyectos --default-fields \
  --fields="codcliente:string(10),presupuesto:float,fechainicio:date!,activo:boolean" \
  --list-controller --edit-controller --menu=sales --title=projects
```

Genera `Model/Proyecto.php`, `Table/proyectos.xml` y, con las opciones de controladores, `Controller/ListProyecto.php`, `Controller/EditProyecto.php` y sus XMLView.

### Crear controlador

```bash
fsmaker controller -n --type=controller --name=Panel --view --menu=reports
fsmaker controller -n --type=list --name=Proyecto --fields="id:serial,nombre:string(100)!"
fsmaker controller -n --type=edit --name=Proyecto --fields="id:serial,nombre:string(100)!"
```

Con `list` y `edit`, `--name` es el nombre del modelo: se crea `ListProyecto`/`EditProyecto` y su XMLView con los campos indicados.

### Crear vista Twig

```bash
fsmaker view -n --name=MiVista
```

### Crear extensión

```bash
fsmaker extension -n --type=table --name=clientes --fields="alias:string(50),vip:boolean"
fsmaker extension -n --type=xmlview --name=EditCliente --fields="alias:string(50),vip:boolean"
fsmaker extension -n --type=model --name=Cliente
fsmaker extension -n --type=controller --name=EditCliente
fsmaker extension -n --type=view --name=MiExtension
```

Las extensiones de modelo y controlador se cargan solas en `Init.php`.

### Crear mod

```bash
fsmaker mod -n --type=SalesLineHTML
```

### Crear worker

```bash
fsmaker worker -n --name=AvisoFactura --events=insert,update --model=FacturaCliente
fsmaker worker -n --name=Sincronizar --event=MiPlugin.Sincronizar
```

Crea `Worker/<nombre>.php` y añade a `Init.php` un `WorkQueue::addWorker()` por cada evento (`Model.FacturaCliente.Insert`...; `all` equivale a `Model.<modelo>.*`).

### Crear CronJob, migración o test

```bash
fsmaker cronjob -n --name=LimpiarLogs
fsmaker migration -n --name=FixTablaUsuarios
fsmaker test -n --name=ProyectoTest
```

- `cronjob` crea `CronJob/<nombre>.php` y lo registra en `Cron.php` (creándolo si no existe).
- `migration` crea una migración de **datos** que se ejecuta una sola vez al activar o actualizar el plugin; los cambios de estructura van en los XML de `Table/` (skill `fs-dev:migraciones`).
- `test` crea `Test/main/<nombre>.php` (el nombre debe terminar en `Test`) y `install-plugins.txt` si no existe.

### Crear endpoint de API

```bash
fsmaker api -n --name=CreateMultiInvoices --endpoint=/api/3/create-multi-invoices
```

Crea el controlador en `Controller/` y registra la ruta y el recurso en `Init.php`.

### GitHub Actions

```bash
fsmaker github-action -n --type=test
fsmaker github-run -n --workflow=tests.yml
```

### Ejecutar tests

```bash
fsmaker run-tests ../..
```

Lanza los tests del plugin con PHPUnit. Recibe como parámetro la ruta relativa a la instalación de FacturaScripts; desde la carpeta del plugin suele ser `../..` (`testeo-de-plugins.md`).

### Otros comandos sin preguntas

```bash
fsmaker translations   # actualiza los JSON de Translation/
fsmaker upgrade        # adapta PHP, XML, Twig e INI a versiones más recientes del framework
fsmaker upgrade-bs5    # migra las vistas de Bootstrap 4 a 5
fsmaker zip            # genera el ZIP del plugin listo para distribuir
```

---

## Cuándo usar fsmaker vs. crear los archivos a mano

| Situación | Recomendación |
|-----------|---------------|
| Estructura inicial de un plugin nuevo | Usar `fsmaker plugin` |
| Nuevo modelo con tabla | Usar `fsmaker model` — evita errores en el XML |
| Controlador con XMLView | Usar `fsmaker controller` o las opciones de controladores de `fsmaker model` |
| Test nuevo | Usar `fsmaker test` — preconfigura el namespace y clase |
| Añadir columnas/lógica al modelo generado | Editar manualmente el archivo generado |
| Extensiones complejas | `fsmaker extension` genera la base; completar a mano |
| fsmaker 2.3.0 o anterior desde un agente | Crear los archivos a mano: esas versiones solo funcionan preguntando |

---

## Notas importantes

- fsmaker debe ejecutarse desde la **raíz del plugin** o desde la raíz de FacturaScripts según el comando; `extension`, `mod`, `worker`, `migration`, `cronjob`, `api` y `test` solo funcionan en un plugin.
- Si un archivo ya existe, fsmaker no lo sobrescribe: avisa y termina con error.
- Los archivos generados son **plantillas base** — siempre hay que revisarlos y adaptarlos a la lógica real del plugin.

## Para más información

Consulta la skill `fs-dev:docs-expert`, la ayuda de cada comando (`fsmaker <comando> --help`) y la página oficial <https://facturascripts.com/fsmaker>.
