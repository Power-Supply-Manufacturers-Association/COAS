# Proposal: COAS-own `manufacturerInfo` with `offeringType`

Status: APPROVED by Alf 2026-12-01 and implemented in schemas/converter.json.
Date: 2026-12-01

## Why

Reference designs (TI PMP/TIDA, Power Integrations DER/RDR, ADI/LTC demo boards, Infineon REF/EVAL,
ST STEVAL, ...) are going to be stored as COAS white-box records in `TAS/data/reference_designs.ndjson`.
Today COAS cannot say whether a record is a product you can buy, a reference design (a documented
design, possibly with no board for sale) or an evaluation board (a board for sale that is not an end
product). The only hint is `documentation.references[].kind`, which describes a document, not the record.

## Change (COAS only)

`COAS/schemas/converter.json` currently uses the shared PEAS object as is:

```json
"manufacturerInfo": { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo", ... }
```

Replace it with a COAS-owned closed object. This is the pattern PEAS documents for families ("Each
component family builds its OWN closed manufacturerInfo by $ref-ing these field definitions by JSON
pointer"). It reuses every PEAS field definition by pointer and adds one field:

```json
"manufacturerInfo": {
  "description": "Manufacturer identity of the finished converter, reference design or evaluation board (not its constituent components, which carry their own manufacturerInfo inside TAS).",
  "type": "object",
  "additionalProperties": false,
  "required": ["name"],
  "properties": {
    "name":         { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/name" },
    "reference":    { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/reference" },
    "status":       { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/status" },
    "description":  { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/description" },
    "orderCode":    { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/orderCode" },
    "datasheetUrl": { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/datasheetUrl" },
    "family":       { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/family" },
    "series":       { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/series" },
    "spiceModel":   { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/spiceModel" },
    "provenance":   { "$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/provenance" },
    "offeringType": {
      "type": "string",
      "enum": ["commercialProduct", "referenceDesign", "evaluationBoard"],
      "description": "What the record describes. commercialProduct: an orderable end product (a PSU, a brick). referenceDesign: a manufacturer's documented design (design guide / report), whether or not a board is sold. evaluationBoard: an orderable board made to evaluate a part, not an end product. Absent = not stated (existing records stay valid)."
    }
  }
}
```

Notes:
- Optional field, so all existing COAS examples and the 34 TAS converter documents stay valid.
- A design that is both documented and sold as a board (e.g. TI PMP with an orderable EVM) is
  `referenceDesign`; the board's order code goes in `orderCode`.
- No PEAS change; no other family is affected. Dependency direction stays COAS → PEAS.
- Drift risk: a new field added later to PEAS `manufacturerInfo` does not appear in COAS until it is
  added here too (the same holds for every family that builds its own object).

## Same edit, if approved

- `COAS/schemas/converter.json` as above
- `COAS/docs/schema.md` field reference
- `COAS/examples/*`: one example gains `"offeringType": "commercialProduct"`; add a reference-design example
- `COAS/tests/test_schemas.py`: a negative case (unknown `offeringType`, unknown key in manufacturerInfo)
