---
name: evolucion-facturacion
description: "Muestra en FacturaScripts, mediante fs-mcp, la evolución mes a mes de la facturación y el beneficio de un ejercicio, global o de un cliente concreto, frente a las compras y al año anterior, con estacionalidad y meses atípicos."
---

# Evolución mensual de la facturación

Presenta la serie mensual de un ejercicio: cuánto se ha facturado cada mes, qué beneficio ha dejado, cómo se compara con las compras del mismo mes y con el año anterior, y qué meses se salen de lo normal. Puede hacerse para toda la empresa o para un cliente concreto ("¿cómo ha ido este cliente este año?").

Antes de empezar, lee completo el perfil [`../../agents/reporting-analyst.md`](../../agents/reporting-analyst.md): sus reglas de conexión, paginación, fechas y bases de cálculo son obligatorias en esta skill. Si en Codex delegas el análisis en un subagente, sigue las indicaciones de [`reporting-analyst`](../reporting-analyst/SKILL.md).

## Datos que debes pedir

- **Ejercicio** (obligatorio): las herramientas solo filtran por `codejercicio`. Consulta `get_ejercicios` para conocer su código, su empresa y sus fechas. Si el usuario no lo indica, propón el ejercicio en curso y confírmalo.
- **Ámbito:** toda la empresa (por defecto) o un cliente. Si es un cliente, búscalo con `get_clientes` por nombre o CIF/NIF y confirma su `codcliente`.
- **Comparativa** (opcional, recomendada): el ejercicio anterior.
- **Compras** (opcional, solo en el ámbito global): para ver el margen bruto mensual entre ventas y compras.

## Definiciones

- `get_tiempo_beneficios_todos_clientes` devuelve una lista con `periodo` (YYYY-MM), `neto`, `iva`, `total`, `coste`, `beneficio`, `margenPorcentaje` y `numeroFacturas`.
- `get_tiempo_beneficios_cliente` devuelve `codcliente` y una lista `datos` con `mes` (YYYY-MM), `neto`, `iva`, `total`, `coste`, `beneficio` y `margenPorcentaje`. No da el número de facturas.
- **Beneficio:** suma del `totalbeneficio` de las facturas, calculado con el coste guardado en las líneas al vender. Es un beneficio comercial estimado, no el resultado contable.
- **Margen:** la herramienta lo calcula sobre el `total` **con impuestos**. Calcula también el margen sobre la base imponible (beneficio / `neto`), que es el habitual, y presenta ese en el informe indicando la base.
- Pese al nombre de las herramientas, no calculan un "tiempo hasta beneficios": son series mensuales.
- **Mes atípico:** el que se desvía más de un 30 % de la media mensual del ejercicio.
- **Total:** es neto + IVA + recargo de equivalencia − retenciones, así que puede no coincidir con neto + IVA. Por eso el margen sobre el total de la herramienta puede salir muy distinto en un mes con recargo o retenciones.
- **Fiabilidad del beneficio:** si el `coste` de un mes es menor que el 5 % del `neto`, los productos no tienen coste y el beneficio es casi igual a la facturación. No presentes ese margen como real: muestra solo la facturación y avísalo.

## Procedimiento

Lanza las consultas una detrás de otra para no superar el límite de peticiones por minuto de la API (error 429).

1. **Conexión.** Elige la conexión según el perfil.
2. **Serie del ejercicio.**
   - Global: `get_tiempo_beneficios_todos_clientes` con `codejercicio`.
   - Cliente: `get_tiempo_beneficios_cliente` con `codcliente` y `codejercicio`.
   Completa con ceros los meses del ejercicio sin facturas, para que la serie tenga todos los meses. Si un cliente devuelve `datos` vacío, no tiene facturas en ese ejercicio: dilo y, si el usuario quiere, repite sin `codejercicio` para ver todo su historial.
3. **Totales y medias.** Suma neto, total, beneficio y facturas del ejercicio; calcula la media mensual, el mejor y el peor mes y los meses atípicos. En un ejercicio en curso, no cuentes el mes actual en la media si aún no ha terminado.
4. **Causa de los meses atípicos.** Para cada mes atípico, pide sus facturas con `get_facturaclientes` (`fecha_gte` y `fecha_lte` del mes, `codejercicio`, paginando) y comprueba si una o pocas facturas explican la mayor parte. Un pico por una única venta extraordinaria no es estacionalidad: indícalo y calcula también la media sin ella.
5. **Comparativa** (si se ha pedido). Repite el paso 2 con el ejercicio anterior y calcula la variación de cada mes y del acumulado hasta el mismo mes. Si los dos años coinciden en los meses fuertes y débiles, señálalo como estacionalidad.
6. **Compras** (si se ha pedido, solo global). `get_evolucion_compras_mensual` con el mismo `codejercicio`: neto de compras por mes. Calcula ventas − compras sobre el `neto` de ambos (sin impuestos) y señala los meses en que las compras superan a las ventas. Explica que las compras de un mes pueden ser para ventas de otros (stock).
7. **Contexto del cliente** (solo en el ámbito de un cliente, opcional). `get_clientes_lifetime_value` con un `limit` alto para conocer su primera y última compra y su ticket medio, y `get_clientes_morosos` para saber si tiene deuda vencida.
8. **Cuadre.** En el ámbito global, la suma de `total` del ejercicio debe coincidir con la de `get_ventas_por_serie` con el mismo `codejercicio`. Indica el número de facturas analizadas.

## Informe

Usa el formato de informe del perfil con estas secciones:

1. **Resumen ejecutivo:** facturación del ejercicio sin y con impuestos, beneficio y margen sobre la base imponible, mejor y peor mes y variación frente al año anterior.
2. **Serie mensual:** tabla con mes, facturas (en el global), neto, total, beneficio, margen sobre la base y, si se han calculado, el mismo mes del año anterior, su variación y las compras del mes. Añade una fila de totales.
3. **Tendencia y estacionalidad:** meses atípicos, tendencia del último trimestre frente a la media y patrón que se repite entre años.
4. **Cliente** (si aplica): primera y última compra, ticket medio y deuda vencida.
5. **Recomendaciones:** por ejemplo, preparar stock o personal para los meses fuertes, actuar en los meses débiles, revisar los meses con margen bajo o contactar al cliente si su facturación cae.
6. **Notas sobre los datos:** ejercicio y empresa, base de cada columna, número de facturas y que el beneficio es estimado con el coste de las líneas.

## Cómo actuar en el ERP

- El **Tablero** del menú Informes muestra las compras, ventas e impuestos de los últimos meses (`menu-informes`).
- Para analizar clientes, productos y familias del mismo periodo, usa [`analizar-ventas`](../analizar-ventas/SKILL.md); para el margen por cliente y producto, [`rentabilidad`](../rentabilidad/SKILL.md); y para las compras en detalle, [`analizar-compras`](../analizar-compras/SKILL.md).
- Plugins opcionales relacionados (consulta su ficha con `docs-expert` antes de recomendarlos): **Informes** e **InformesEstadisticos** (gráficos de ventas y resultados en el ERP).

## Limitaciones

- Las herramientas no filtran por fechas ni por empresa: el periodo es el ejercicio completo, que ya pertenece a una empresa. Para un rango que no coincide con un ejercicio, compara dos rangos con `get_comparativa_ventas_periodos` o usa [`crear-informe`](../crear-informe/SKILL.md).
- El mes es el de la fecha de la factura, no el de su cobro.
- Si los productos no tienen coste, el beneficio aparece inflado.
- Si hay facturas en varias divisas, las herramientas suman los importes sin convertirlos: avísalo.
