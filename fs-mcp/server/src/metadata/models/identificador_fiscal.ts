// Archivo generado automáticamente por scripts/generate-metadata.ts
// No editar a mano: cualquier cambio se perderá al regenerar.

import type { ModelMetadata } from '../types.js';

export const identificadorFiscalMetadata: ModelMetadata = {
    "name": "identificador_fiscal",
    "table": "idsfiscales",
    "endpoint": "/identificadorfiscales",
    "primaryKey": "tipoidfiscal",
    "description": "Tipo de identificador fiscal (NIF, CIF, NIE, VAT…). Usado por clientes, proveedores y la propia empresa.",
    "source": "core",
    "columns": [
        {
            "name": "codeid",
            "sqlType": "character varying(2)",
            "tsType": "string",
            "nullable": true,
            "isPrimaryKey": false,
            "isReadonly": false,
            "isRequired": false,
            "label": "Código",
            "maxLength": 2,
            "description": "Código ISO de 2 letras del país asociado (ej: ES, FR, DE).",
            "widget": "text",
            "availability": [
                {
                    "source": "core",
                    "since": "2018.05"
                }
            ]
        },
        {
            "name": "tipoidfiscal",
            "sqlType": "character varying(25)",
            "tsType": "string",
            "nullable": false,
            "isPrimaryKey": true,
            "isReadonly": false,
            "isRequired": true,
            "label": "Nombre",
            "maxLength": 25,
            "description": "Nombre del tipo de identificador fiscal (NIF, CIF, NIE, VAT, etc.).",
            "widget": "text",
            "availability": [
                {
                    "source": "core",
                    "since": "2018.03",
                    "sinceFirstTag": true
                }
            ]
        },
        {
            "name": "validar",
            "sqlType": "boolean",
            "tsType": "boolean",
            "nullable": true,
            "isPrimaryKey": false,
            "isReadonly": false,
            "isRequired": false,
            "label": "Validar",
            "default": false,
            "description": "True si el sistema debe validar el formato al introducir un identificador de este tipo.",
            "widget": "checkbox",
            "availability": [
                {
                    "source": "core",
                    "since": "2018.11"
                }
            ]
        }
    ],
    "relations": [],
    "availability": [
        {
            "source": "core",
            "since": "2018.03",
            "sinceFirstTag": true
        }
    ],
    "generatedFrom": {
        "generatedAt": "2026-12-30T16:55:27.394Z",
        "facturascriptsCommit": "06ae85003",
        "versions": {
            "core": {
                "latest": "2026.95",
                "tags": 72
            }
        }
    }
};

export default identificadorFiscalMetadata;
