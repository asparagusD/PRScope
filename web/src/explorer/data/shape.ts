// The JSON Schema subset report.schema.json uses, as data. scripts/report-types.mjs refuses any
// other keyword, so check.ts implements every rule the generated SCHEMA can carry.
export type Shape =
  | boolean
  | {
      readonly type?: 'object' | 'array' | 'string' | 'integer' | 'boolean' | 'null';
      readonly properties?: { readonly [name: string]: Shape };
      readonly required?: readonly string[];
      readonly additionalProperties?: Shape;
      readonly propertyNames?: Shape;
      readonly maxProperties?: number;
      readonly items?: Shape;
      readonly prefixItems?: readonly Shape[];
      readonly minItems?: number;
      readonly maxItems?: number;
      readonly uniqueItems?: boolean;
      readonly enum?: readonly (string | number | boolean | null)[];
      readonly maxLength?: number;
      readonly pattern?: string;
      readonly minimum?: number;
      readonly maximum?: number;
      readonly anyOf?: readonly Shape[];
    };
