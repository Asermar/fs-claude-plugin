---
name: ventas-por-canal
description: "Analiza en FacturaScripts, mediante fs-mcp, cómo se reparten las ventas de un ejercicio por comercial, zona, serie, forma de pago, almacén y fabricante, con su margen, para comparar canales y equipos comerciales."
---

# Ventas por canal

Reparte las ventas facturadas de un ejercicio según los cortes que interesan a dirección comercial: qué vende cada **agente** (comercial), en qué **zonas**, por qué **series**, con qué **formas de pago**, desde qué **almacén** y de qué **fabricantes**, y qué margen deja cada uno. Para el análisis general de ventas (clientes, productos y tendencia) usa [`analizar-ventas`](../analizar-ventas/SKILL.md).

Antes de empezar, lee completo el perfil [`../../agents/reporting-analyst.md`](../../agents/reporting-analyst.md): sus reglas de conexión, paginación, fechas y bases de cálculo son obligatorias en esta skill. Si en Codex delegas el análisis en un subagente, sigue las indicaciones de [`reporting-analyst`](../reporting-analyst/SKILL.md).

## Datos que debes pedir

- **Ejercicio** (obligatorio): casi todas las herramientas solo filtran por `codejercicio`. Consulta `get_ejercicios` para conocer su código, su empresa y sus fechas. Si el usuario no lo indica, propón el ejercicio en curso y confírmalo.
- **Cortes** que quiere ver. Por defecto, todos: agente, zona, serie, forma de pago, almacén y fabricante. Omite los que no aporten (por ejemplo, el almacén si solo hay uno, o el agente si ninguna factura lo tiene).
- **Agrupación por zona** (opcional): provincia (por defecto), ciudad o país.
- **Comparativa** (opcional): el ejercicio anterior.

## Definiciones y bases de cálculo

| Corte | Herramienta | Base de los importes |
|---|---|---|
| Agente | `get_ventas_por_agente` | `total` de las facturas, **con impuestos** |
| Serie | `get_ventas_por_serie` | **Con impuestos** |
| Forma de pago | `get_ventas_por_forma_pago` | **Con impuestos** |
| Almacén | `get_ventas_por_almacen` | **Con impuestos** |
| Fabricante | `get_ventas_por_fabricante` | `pvptotal` de las líneas, **sin impuestos** |
| Zona | `get_ventas_por_zona` | Base imponible y total por separado, en la divisa principal |

- Las cuatro primeras devuelven `totalFacturado`, `totalCoste`, `totalBeneficio`, `margenPorcentaje` y `numeroFacturas`. Su margen es beneficio / total con impuestos, así que sale menor que un margen sobre la base imponible: dilo, o calcula tú el margen sobre la base si el usuario lo prefiere.
- El fabricante devuelve `cantidad`, `importe`, `coste`, `beneficio` y `margenPorcentaje` sobre importes sin impuestos.
- No compares en una misma tabla importes con impuestos y sin impuestos.
- **Fiabilidad del margen:** el beneficio sale del coste guardado en las líneas. Si el coste total de un corte es menor que el 5 % de lo facturado, los productos no tienen coste y los márgenes del 80-100 % no son reales: no los presentes como margen; muestra solo las ventas y avisa en el resumen.
- **Rectificativas:** una fila con total negativo (por ejemplo, la serie de rectificativas) sale con margen 0 % porque la herramienta no calcula porcentajes sobre totales negativos. Muéstrala con "—" en el margen.

## Procedimiento

Lanza las consultas una detrás de otra: cada una recorre todas las facturas o líneas y, juntas, pueden superar el límite de peticiones por minuto de la API (error 429).

1. **Conexión.** Elige la conexión según el perfil.
2. **Total de referencia.** `get_ventas_por_serie` con `codejercicio`: la suma de sus `totalFacturado` es el total de ventas con impuestos del ejercicio, y sirve para cuadrar los demás cortes con la misma base.
3. **Agentes.** `get_ventas_por_agente`. Obtén los nombres con `get_agentes`. Señala el peso de "(sin agente)": si es alto, el reparto por comercial no es fiable.
4. **Formas de pago.** `get_ventas_por_forma_pago`, con los nombres de `get_formapagos`. Indica el peso de las ventas al contado frente a las aplazadas o domiciliadas.
5. **Almacenes.** `get_ventas_por_almacen`, con los nombres de `get_almacenes`.
6. **Zonas.** `get_ventas_por_zona` con `fecha_desde` y `fecha_hasta` iguales a las fechas del ejercicio, `agrupar` según lo pedido e `idempresa` si hay varias empresas. Las facturas sin dirección van a "(sin datos)".
7. **Fabricantes.** `get_ventas_por_fabricante`, con los nombres de `get_fabricantes`. Las líneas sin producto van a "(sin fabricante)".
8. **Cortes sin información.** Si un corte tiene una sola fila de tipo "(sin agente)", "(sin datos)" o "(sin fabricante)" con todo el importe, o casi todo, no lo presentes como tabla: indica en las notas que ese dato no se rellena en el ERP y cómo completarlo.
9. **Cuadre.** La suma de agentes, formas de pago y almacenes debe coincidir con el total del paso 2. El total de zonas también, salvo diferencias por la conversión de divisas; la suma de fabricantes debe acercarse a la base imponible, salvo descuentos globales de la factura. Explica cualquier diferencia.
10. **Comparativa** (si se ha pedido). Repite los cortes elegidos con el ejercicio anterior y calcula la variación de cada fila. En las zonas usa las fechas del ejercicio anterior.

## Informe

Usa el formato de informe del perfil con estas secciones:

1. **Resumen ejecutivo:** total del ejercicio, el comercial, la zona y el fabricante con más ventas, el canal con mejor y peor margen y la variación frente al año anterior si se ha calculado.
2. **Por agente:** tabla con agente, facturas, total, beneficio, margen y peso.
3. **Por zona:** tabla con zona, facturas, clientes, base imponible, total y peso.
4. **Por serie, forma de pago y almacén:** una tabla por corte con facturas, total, margen y peso.
5. **Por fabricante:** tabla con fabricante, cantidad, importe sin impuestos, beneficio y margen.
6. **Recomendaciones:** por ejemplo, revisar los precios o descuentos del comercial con menos margen, reforzar las zonas con poco peso, asignar agente a las facturas que no lo tienen o renegociar con los fabricantes de margen bajo.
7. **Notas sobre los datos:** ejercicio y empresa, base de cada tabla, número de facturas y diferencias de cuadre.

## Cómo actuar en el ERP

- El agente se asigna en la ficha del cliente o en cada documento de venta (`los-agentes-que-son-y-para-que-sirven`). Las series se configuran como se explica en `series-470` y las formas de pago en `formas-de-pago-729`.
- La dirección de la factura (de donde sale la zona) se toma del cliente al crearla: completa la provincia y el país de los clientes que van a "(sin datos)".
- Plugins opcionales relacionados (consulta su ficha con `docs-expert` antes de recomendarlos): **Comisiones** (comisiones de los agentes), **DobleAgente** (dos agentes por documento), **Informes** e **InformesEstadisticos** (informes de ventas en el ERP).

## Limitaciones

- Salvo las zonas, los cortes no filtran por fechas ni por empresa: el periodo es el ejercicio completo, que ya pertenece a una empresa. Para un mes o un trimestre concreto usa [`crear-informe`](../crear-informe/SKILL.md), que agrega las facturas por fechas.
- El fabricante se toma de la ficha actual del producto, no de la que tenía al venderlo.
- El beneficio sale del coste guardado en las líneas al vender: si los productos no tienen coste, el margen aparece inflado.
- Si hay facturas en varias divisas, solo `get_ventas_por_zona` convierte los importes a la divisa principal: avísalo en los demás cortes.
