---
name: analizar-compras
description: "Analiza en FacturaScripts, mediante fs-mcp, las compras de un ejercicio: gasto por proveedor y por familia, concentración en pocos proveedores, evolución mensual, comparativa con el año anterior y deuda pendiente con proveedores."
---

# Análisis de compras

Genera un informe de las compras de un ejercicio para dirección o para el responsable de compras: a quién se compra, qué se compra, cómo evoluciona el gasto mes a mes y cuánto depende la empresa de unos pocos proveedores. Trabaja con las **facturas de compra** de proveedores y acreedores (`como-registrar-una-factura-de-compra`, `menu-compras`).

Antes de empezar, lee completo el perfil [`../../agents/reporting-analyst.md`](../../agents/reporting-analyst.md): sus reglas de conexión, paginación, fechas y bases de cálculo son obligatorias en esta skill. Si en Codex delegas el análisis en un subagente, sigue las indicaciones de [`reporting-analyst`](../reporting-analyst/SKILL.md).

## Datos que debes pedir

- **Ejercicio** (obligatorio): las herramientas de compras solo filtran por `codejercicio`. Consulta `get_ejercicios` para conocer su código, su empresa y sus fechas. Si el usuario no lo indica, propón el ejercicio en curso y confírmalo.
- **Comparativa** (opcional): el ejercicio anterior.
- **Número de proveedores** del ranking. Por defecto, 10.

## Definiciones

- **Gasto por proveedor:** suma del `total` de sus facturas de compra, **con impuestos** (`get_top_proveedores_compras`).
- **Gasto por familia:** suma del `pvptotal` de las líneas, **sin impuestos** (`get_compras_por_familia`). Las líneas sin producto o con una referencia que no existe van a "(sin familia)": suelen ser gastos (suministros, servicios, alquileres) escritos a mano.
- **Evolución mensual:** `neto` (base imponible), `iva` y `total` por mes de la fecha de la factura (`get_evolucion_compras_mensual`). El `total` es neto + IVA + recargo de equivalencia − retenciones, así que no coincide con neto + IVA cuando hay facturas de alquileres o de profesionales con IRPF, o con recargo.
- **IVA bajo frente a la base:** es normal en las compras con inversión del sujeto pasivo, intracomunitarias o importaciones, en las que el proveedor no repercute IVA en la factura. No lo presentes como un error.
- **Concentración:** peso de los 3 y de los 10 primeros proveedores sobre el total del ejercicio. Por encima del 50 % en los 3 primeros, la empresa depende mucho de pocos proveedores.

No mezcles en una misma tabla ni en un mismo porcentaje los importes con impuestos (proveedores, `total` mensual) y los sin impuestos (familias, `neto` mensual).

## Procedimiento

Lanza las consultas una detrás de otra: cada una recorre todas las facturas o líneas de compra y, juntas, pueden superar el límite de peticiones por minuto de la API (error 429).

1. **Conexión.** Elige la conexión según el perfil.
2. **Evolución mensual.** `get_evolucion_compras_mensual` con `codejercicio`: neto, IVA, total y número de facturas por mes. Suma los meses para obtener el total del ejercicio (con y sin impuestos) y el número de facturas, y señala los meses que se desvían más de un 30 % de la media.
3. **Proveedores.** `get_top_proveedores_compras` con `codejercicio` y `limit` = número pedido. Calcula el peso de cada proveedor sobre el `total` del paso 2 y la concentración de los 3 y los 10 primeros. Para conocer el número total de proveedores con compras, vuelve a llamarla con un `limit` alto (por ejemplo 1000).
4. **Familias.** `get_compras_por_familia` con `codejercicio`: cantidad y gasto sin impuestos por familia. Obtén sus nombres con `get_familias`. Compara la suma con el `neto` del paso 2: la diferencia suele deberse a descuentos globales de la factura, que no se reparten en las líneas.
5. **Comparativa** (si se ha pedido). Repite los pasos 2 a 4 con el ejercicio anterior y calcula la variación del total, de cada proveedor del ranking y de cada familia. Marca los proveedores nuevos y los que han dejado de tener compras.
6. **Deuda con proveedores.** `get_aging_pagos` (solo `connection`): total pendiente de pago y tramos de antigüedad. Es una foto de hoy, no del ejercicio: indícalo.
7. **Calidad de los datos** (opcional). Si "(sin familia)" pesa más de un 20 % del gasto, averigua por qué. `get_lineafacturaproveedores` no filtra por ejercicio: obtén antes los `idfactura` del ejercicio con `get_facturaproveedores` (`codejercicio`, paginando) y pide las líneas de esas facturas con `idfactura`. Separa las líneas sin `referencia`, que son conceptos escritos a mano (alquileres, asesorías, suministros) y nunca tendrán familia, de las que tienen producto sin familia asignada, que sí se pueden clasificar en su ficha. Agrupa las primeras por descripción para mostrar en qué se gasta.

## Informe

Usa el formato de informe del perfil con estas secciones:

1. **Resumen ejecutivo:** gasto del ejercicio con y sin impuestos, número de facturas y de proveedores, concentración de los 3 primeros y variación frente al año anterior si se ha calculado.
2. **Evolución mensual:** tabla con mes, número de facturas, neto, IVA y total, con la media y los meses atípicos.
3. **Principales proveedores:** tabla con proveedor, número de facturas, total con impuestos, peso y variación.
4. **Gasto por familia:** tabla con familia, cantidad, gasto sin impuestos y peso.
5. **Deuda pendiente:** tramos de antigüedad de los pagos.
6. **Recomendaciones:** por ejemplo, negociar precios o rappels con los proveedores de más peso, buscar alternativas cuando la concentración es alta, clasificar los gastos que van a "(sin familia)" o revisar los meses con picos.
7. **Notas sobre los datos:** ejercicio y empresa, bases de cálculo de cada tabla, número de facturas analizadas y diferencias de cuadre.

## Cómo actuar en el ERP

- Las facturas de compra están en **Compras → Facturas**; los proveedores y acreedores, en **Compras → Proveedores** (`menu-compras`, `como-crear-un-proveedor-o-acreedor`).
- Los precios de compra de cada producto por proveedor están en la pestaña **Proveedores** del producto; puedes consultarlos con `get_productoproveedores`.
- Para profundizar en lo que se debe, usa [`pagos-proveedores`](../pagos-proveedores/SKILL.md); para cruzarlo con las ventas, [`evolucion-facturacion`](../evolucion-facturacion/SKILL.md).
- Plugins opcionales relacionados (consulta su ficha con `docs-expert` antes de recomendarlos): **Informes** (desgloses de compras), **HistoricoCompras** (histórico de precios de compra) y **AutoPedidoProveedor** (pedidos a proveedor según el stock).

## Limitaciones

- Solo cuenta lo registrado como factura de compra: nóminas, impuestos, cuotas o gastos que solo están en asientos no aparecen. Para el gasto contable completo usa [`informe-contable`](../informe-contable/SKILL.md).
- Las herramientas no filtran por fechas ni por empresa: el periodo es el ejercicio completo, que ya pertenece a una empresa.
- La familia se toma de la ficha actual del producto, no de la que tenía al comprarlo.
- Si hay facturas en varias divisas, las herramientas suman los importes sin convertirlos: avísalo.
