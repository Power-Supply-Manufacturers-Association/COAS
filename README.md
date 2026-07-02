<h1 align="center">COAS - Converter Agnostic Structure</h1>

<p align="center">
  <em>The vendor-agnostic description of a finished power-converter product in the OpenConverters ecosystem</em>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://json-schema.org/"><img src="https://img.shields.io/badge/JSON%20Schema-2020--12-blue.svg" alt="JSON Schema"></a>
</p>

---

## What is COAS?

**COAS describes a converter *product*; [TAS](https://github.com/Power-Supply-Manufacturers-Association/TAS) describes its *circuit*.** COAS holds only what TAS does not: the design contract the product was built to, its manufacturer/commercial identity, what its datasheet declares, and the datasheet-grade performance it delivers at each declared operating point. TAS owns topology, stages, components, simulation setup, design-verification corners and per-stage/per-component results.

It follows the family `inputs` + payload + `outputs` pattern (MAS, CAS, SAS, RAS, ...), including the family's **designRequirements vs datasheetInfo** split: the same vocabulary — defined once in `schemas/utils.json` — is used as *requirements* in `inputs/designRequirements.json` and as *declarations* in `converter/datasheetInfo.json`.

## White-box and black-box products

`converter.tas` is **optional**:

- **White-box** — a designed product embeds its unmodified TAS document. The TAS inputs are the circuit-level design spec; the COAS inputs are the product contract. Where both speak, **COAS is the product truth** — the physics validator (not the schema) flags a COAS promise wider than the embedded design target as SUSPICIOUS.
- **Black-box** — a commercial product known only from its datasheet (a Mean Well PSU, a Vicor brick, a telecom rectifier) carries `datasheetInfo` and no `tas`. This is what makes a converter *catalog* possible: buy-vs-design queries, benchmarking a design against the market, and purchased bricks inside larger system designs.

A bare catalog record is just `{ "converter": { manufacturerInfo, datasheetInfo, ... } }` — `inputs` and `outputs` are optional (`outputs` requires `inputs` for the operating-point join).

## Any converter

The port model was validated against nine real product classes (enclosed AC-DC PSUs, fixed-ratio and regulated bricks, DOSA modules, PoL modules, telecom rectifiers, EV fast-charge modules, PV microinverters, bidirectional V2G/ESS converters, USB-PD adapters):

- `ports[]` with `direction: input | output | bidirectional` and kinds `dc | acSinglePhase | acThreePhase | pv` (grid-side AC outputs carry VA, frequency windows, PF ranges, grid role; PV inputs carry MPPT/operating/start windows).
- `characteristic`: `constantVoltage | cvcc | constantPower | fixedRatio | unregulated` — CC/CV chargers, CP-limited EV modules, Vicor-style K-factor bus converters.
- `adjustment` (trim/analog-pin/digital-bus set-point ranges) and `modes[]` (USB-PD PDO tables).
- `isolation.barriers[]` (per-barrier, port-to-port or port-to-chassis), touch current, safety classes.
- `efficiency.points[]` at arbitrary load fractions (80 PLUS 10/20/50/100 %, DoE VI 25/50/75/100 %) plus CEC/EU weighted schemes; mandates are `compliance[]` targets.
- `deratings[]` as curves (vs ambient, input voltage, altitude, case temperature), `paralleling`, `startup`, `acousticNoise`, overload ladders.

## Shape

```
schemas/
├── COAS.json                       # { converter (req), inputs?, outputs[]? }
├── converter.json                  # manufacturerInfo (req) + datasheetInfo? + tas? +
│                                   #   commerce / qualification / lifecycle / documentation
├── converter/datasheetInfo.json    # declarations: electrical / thermal / mechanical /
│                                   #   reliability / provenance
├── inputs.json                     # designRequirements (req) + operatingPoints[] (datasheet
│                                   #   declaration conditions, name-joined to outputs[])
├── inputs/designRequirements.json  # the product contract (requirement flavor)
├── outputs.json                    # per-point datasheet-grade results
└── utils.json                      # the vocabulary, defined once: port / characteristic /
                                    #   adjustment / isolation / efficiency / derating / ...
examples/                           # white-box PoL, black-box AC-DC PSU, microinverter record
tests/test_schemas.py               # pytest + jsonschema + referencing
docs/schema.md                      # field-by-field reference
```

Schema `$id`s are canonical under `https://psma.com/coas/`. Cross-repo `$ref`s use **absolute** `https://psma.com/{peas,tas}/...` URIs, resolved by a `referencing.Registry` with the sibling repos (PEAS, TAS, and TAS's own dependencies) checked out alongside — the standard PSMA workspace layout.

## Validation

```bash
pip install pytest jsonschema referencing
pytest tests/ -q
```

## Governance

COAS is a shared contract consumed across multiple repositories. Schema changes — including additive ones — go through the PSMA schema review process; open an issue or RFC rather than editing a schema file directly.

## License

MIT (see `LICENSE`).
