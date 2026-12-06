# Proposal: `bomSubstitutions` — the BOM's printed code when a design points at another catalogue part

Draft 2026-12-05. Alf chose this placement (COAS, product level) on 2026-12-05; the schema edit itself still
needs his yes on this draft.

## The gap

A digitised reference design (COAS with an embedded `tas`) names each part through its CIAS component:
`{name, data}` with `data` = a catalogue URI such as `TAS/data/capacitors.ndjson?partNumber=GMK212B7105KG-T`.
The CIAS component is closed, so the URI is the only place the BOM's printed code lives.

Some printed codes are not in the catalogue, but the same part is, under another code the vendor itself names:
- Taiyo GMK212B7105KG-T → MSASG21GSB7105KTNA01 (TY-COMPAS names the successor);
- Murata GRM31CR60J107ME39L → GRM31CR60J107MEA8L (stored by stem GRM31CR60J107ME);
- Coilcraft XAL4040-103MEB → XAL4040-103MEC (B is a retired packaging letter).

Pointing the URI at the live part makes the design simulate and resolve, but erases what the vendor's BOM printed,
and nothing records why the part differs. A reader of the record (and of openreferencedesigns.com) must see both.

## Change (COAS only)

`converter.json`, new optional top-level property, allowed only when `tas` is present:

```json
"bomSubstitutions": {
  "type": "array",
  "minItems": 1,
  "items": {
    "type": "object",
    "additionalProperties": false,
    "required": ["stage", "component", "printedCode", "reason", "sourceUrl"],
    "properties": {
      "stage":        { "type": "string", "description": "TAS stage name holding the component." },
      "component":    { "type": "string", "description": "CIAS component name (designator) in that stage." },
      "printedCode":  { "type": "string", "description": "The part code exactly as the design's BOM prints it." },
      "printedManufacturer": { "type": "string" },
      "reason": { "enum": ["vendorNamedSuccessor", "packagingVariant"],
                  "description": "vendorNamedSuccessor: the manufacturer names the catalogue part as the successor of the printed code. packagingVariant: same part, the codes differ only in a packaging/termination letter the manufacturer documents." },
      "sourceUrl": { "type": "string", "format": "uri",
                     "description": "The manufacturer page or document that states the succession or the packaging scheme." },
      "retrievedDate": { "type": "string", "format": "date" }
    }
  }
}
```

- The component's `data` URI points at the live catalogue part; the substitution entry carries the printed code.
- `reason` is a closed enum (new reasons need a new value, never free text).
- A `not` rule: `bomSubstitutions` present requires `tas` present.
- Referential integrity (stage and component exist; printedCode differs from the URI's partNumber) is checked by
  `TAS/scripts/validate_topology.py`-style integrity code, as JSON Schema cannot express it; the existing
  reference-designs integrity test in `TAS/tests/test_data.py` gains that check.

No PEAS change; no other module affected; nothing migrates (new optional field).

## Data, if approved

| Design | Lines | printed → catalogue | reason |
|---|---|---|---|
| PMP9750 | C507 | GMK212B7105KG-T → MSASG21GSB7105KTNA01 | vendorNamedSuccessor |
| PMP9750 | C501 | UMK107AB7105KA-T → MSASU168AB7105KTNA01 | vendorNamedSuccessor |
| MAXREFDES1187 | 1 | UMK107BJ105KA-T → MSASU168SB5105KTNA01 | vendorNamedSuccessor |
| PMP10691 | 22 | GRM31CR60J107ME39L → GRM31CR60J107ME (stem of MEA8L) | vendorNamedSuccessor |
| MAXREFDES1194 | 4 | GRM21BC81E106KE11 → GRM21BC81E106KE (stem of KE51L) | vendorNamedSuccessor |
| PMP15022 | 2 | XAL4040-103MEB → XAL4040-103MEC | packagingVariant |
| PMP20541 | 1 | XAL5030-331MEB → XAL5030-331MEC | packagingVariant |
| PMP20541 | 1 | XFL4020-332MEB → XFL4020-332MEC | packagingVariant |
| PMP21278 | 1 | XAL1580-202MEB → XAL1580-202MED | packagingVariant |
| PMP21278 | 1 | XAL1010-222MEB → XAL1010-222MED | packagingVariant |

GRM32ER71H106KA12L stays unresolved (Murata names no successor).

## Questions for Alf

1. Approve the schema edit as drafted?

## Decision (Alf, 2026-12-05)
Approved as drafted. Landed as COAS 90a8e33.

## Amendment 2026-12-05: revisionSuffix, approved by Alf

`reason` gains a third value, `revisionSuffix`: same part, the BOM prints the catalogue part number with a
vendor revision suffix appended (e.g. Würth "750316002 Rev01" vs catalogue "750316002"); the suffix only
names a document/drawing revision the manufacturer documents. Schema change is this enum value and its
description only (landed as COAS 6ddd53c). First use: PMP20001 T1 ("750316002 Rev01" → `750316002`).
