/**
 * Pruebas de que el número de un código postal se describe como texto. El core
 * cambió la columna de integer a character varying(10) porque un código puede
 * empezar por cero o llevar letras: anunciarlo como número invita a perderlos.
 */

import assert from 'node:assert/strict';
import test from 'node:test';

const { bootstrapCoreMetadata } = await import('../build/metadata/registry.js');
const { handleSchemaTool } = await import('../build/modules/schema/index.js');

await bootstrapCoreMetadata();

test('describe_model describe codigo_postal.number como texto de 10 caracteres', async () => {
  const result = await handleSchemaTool('describe_model', { model: 'codigo_postal' });
  const number = JSON.parse(result.content[0].text).columns.find((c) => c.name === 'number');
  assert.equal(number.sqlType, 'character varying(10)');
  assert.equal(number.tsType, 'string');
  assert.equal(number.maxLength, 10);
});
