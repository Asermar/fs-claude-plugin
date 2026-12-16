---
name: docs-expert
description: Consulta la documentación técnica incluida de FacturaScripts para responder preguntas de desarrollo sobre modelos, controladores, vistas, extensiones, workers, cron, API REST, plugins, Twig, migraciones y framework. Úsala antes de afirmar detalles propios del ERP.
---

# Documentación técnica de FacturaScripts

Responde a partir de la documentación incluida en [`../../references/docs/`](../../references/docs/), cuya ruta se resuelve respecto a este `SKILL.md`, y del código fuente de FacturaScripts que esté en el espacio de trabajo. Cada documento que leas ocupa contexto: lee solo lo necesario.

## Flujo

1. Lee [`../../references/docs/INDICE.md`](../../references/docs/INDICE.md), que resume cada documento en una línea (archivo, título y número de líneas), y elige ahí los documentos relevantes. No listes la carpeta ni busques por toda ella salvo que el índice no baste.
2. Lee como mucho los 3 documentos más relevantes; de los largos, solo la sección necesaria (localiza su encabezado con `rg -n` o Grep y lee ese tramo).
3. Contrasta con el código fuente local solo si la documentación no cubre la duda, es ambigua o la pregunta depende de la versión instalada, con búsquedas dirigidas a la firma concreta.
4. Responde de forma directa y cita los archivos consultados.
5. Separa con claridad lo documentado, lo verificado en código y cualquier inferencia.

Los ejemplos de la documentación contienen entidades HTML (`&lt;`, `&gt;`, `&#39;`, `&quot;`): decodifícalas antes de mostrarlos o reutilizarlos y verifica el código contra el core, porque algún ejemplo trae errores de sintaxis.

Las preguntas sobre el uso del ERP, y no sobre su programación, corresponden a la skill `fs-user:docs-expert`.

No inventes comportamiento específico del framework. Si las fuentes incluidas no cubren el tema y no hay código local que lo confirme, indícalo.

## Compatibilidad de agentes

En Claude Code esta skill puede estar precargada en los agentes especializados del plugin; si la usas en la conversación principal y la consulta exige leer varios documentos, delegarla en el agente `fs-dev:docs-expert` evita llenar el contexto de la conversación. En Codex aplica estas instrucciones directamente; no depende de que existan los agentes Markdown de Claude.
