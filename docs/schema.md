# COAS schema reference

JSON Schema draft 2020-12. `$id` namespace `https://psma.com/coas/`. Cross-repo `$ref`s use
absolute `https://psma.com/{peas,tas}/...` URIs resolved through a `referencing.Registry`
(siblings checked out alongside, per the PSMA workspace layout). All values SI unless a
field description states otherwise (dBA for acoustic noise is the one deliberate exception).
License: MIT.

## Top level — `COAS.json`

| Field | Required | Holds |
|---|---|---|
| `converter` | **yes** | The product: identity, datasheet declarations, commerce/qualification/lifecycle/documentation, optional embedded TAS design. |
| `inputs` | no | Product design contract (`designRequirements`) + datasheet declaration conditions (`operatingPoints[]`). |
| `outputs[]` | no (requires `inputs` when present) | Per-declaration-point measured/simulated product results, joined to `inputs.operatingPoints[]` **by name**. |

A bare catalog record is `{ "converter": { manufacturerInfo, datasheetInfo, ... } }`.

**Division of labor vs TAS** — TAS owns the circuit: topology, stages, components, simulation,
design-verification operating points, per-stage/per-component losses and temperatures. COAS
owns the product: contract, identity, declarations, datasheet-grade results. Where both layers
speak (e.g. input voltage range), they are different assertions (datasheet promise vs design
target); **COAS is the product truth** and the physics validator — not the schema — flags a
COAS promise wider than the embedded design target as SUSPICIOUS.

**Requirement vs declaration** — the same vocabulary (defined once in `utils.json`) is used by
`inputs/designRequirements.json` (what the product *must* do) and
`converter/datasheetInfo.json` (what the datasheet *says* it does), mirroring the
designRequirements/datasheetInfo split of the PEAS component families.

## `converter.json`

| Field | Required | Notes |
|---|---|---|
| `manufacturerInfo` | **yes** | Identity of the finished good. COAS-own closed object: every PEAS `manufacturerInfo` field (`name` required, `reference`, `status`, `description`, `orderCode`, `datasheetUrl`, `family`, `series`, `spiceModel`, `provenance`, referenced by JSON pointer) plus optional `offeringType` ∈ `commercialProduct` (orderable end product) / `referenceDesign` (manufacturer's documented design, board sold or not; an EVM's order code goes in `orderCode`) / `evaluationBoard` (orderable board for evaluating a part). A field added later to PEAS `manufacturerInfo` must be added here too. |
| `datasheetInfo` | no | See below. The only electrical description of a black-box product. |
| `tas` | no | Unmodified TAS document. Present = white-box designed product; absent = black-box catalog product. |
| `commerce` | no | `distributors[]` (PEAS), `substitutes[]` (PEAS), `listPrice`, `leadTimeWeeks`, `minimumOrderQuantity`. |
| `qualification` | no | `certifications[]` (granted; `standard` req, + `edition`/`class`/`certificateNumber`/`issuer`/dates/`scope`), `declarationsOfConformity[]`, `testReports[]`. Distinct from `inputs.designRequirements.compliance` (targets). |
| `lifecycle` | no | `status` enum (preview/prototype/production/nrnd/lastTimeBuy/obsolete), dates, `revision`, `previousRevisions[]`. |
| `documentation` | no | `references[]` (`title` req; `url`, `kind` enum, `publisher`, `publishedDate`, `documentId`). |
| `bomSubstitutions` | no | Allowed only when `tas` is present (a `not` rule). Non-empty array of closed entries for BOM lines whose CIAS component `data` URI points at a different catalogue part than the code the design's BOM prints: the URI points at the live catalogue part, the entry keeps what the BOM printed. Each entry: `stage` (TAS stage name), `component` (CIAS component name/designator in that stage), `printedCode` (the code exactly as the BOM prints it), `reason`, `sourceUrl` (the manufacturer page or document stating the succession or packaging scheme) required; `printedManufacturer`, `retrievedDate` optional. `reason` is a closed enum: `vendorNamedSuccessor` (the manufacturer names the catalogue part as the successor of the printed code) / `packagingVariant` (same part; the codes differ only in a packaging/termination letter the manufacturer documents) / `revisionSuffix` (same part; the BOM prints the catalogue part number with a vendor revision suffix appended, e.g. Würth `750316002 Rev01` vs catalogue `750316002`; the suffix only names a document/drawing revision the manufacturer documents). A new reason needs a new enum value, never free text. |
| `netlistFindings` | no | Allowed only when `tas` is present (`dependentRequired`; the designators resolve into it). Closed object (`converter/netlistFindings.json`), at least one of: `pinFindings[]` and `supplyTerminals[]`. `pinFindings[]` entry: `designator`, `pin` (string), `pinName`, `verdict` required; `stage` (TAS stage name holding the component, as in `bomSubstitutions`) optional, given when the designator repeats across TAS stages. `verdict` ∈ `accepted` / `violation` / `review` / `missedWire` / `labelOnly` selects the branch: `accepted` requires `rule` ∈ `noConnect` / `doNotConnect` / `unusedOutput` / `mayFloat` and `evidence`; `violation` requires `rule` = `connectIfUnused` and `evidence`; `review` requires `reason` ∈ `partNotCurated` / `pinNotCurated` / `tieAlsoRecommended` / `needsConfiguration` / `figureLabelOnly` / `roleDependent` / `outputOnly`; `missedWire` and `labelOnly` carry nothing more. `evidence` = `{quote, sourceUrl, page}` (exact datasheet quotation, document, 1-based page) and appears only on `accepted` and `violation`. `supplyTerminals[]` entry: `name`, `net` required; `stage` (TAS stage name holding the net) optional, given when the name or net repeats across TAS stages; `voltage` = `{value (V), evidence, provenance?}` only when a document of the design prints the voltage (absent = unstated; never inferred from the name; `provenance` is the PEAS array). No free-text decision fields: a new verdict, rule or reason is a new enum value. |

## `converter/datasheetInfo.json`

Everything optional (partial datasheet data validates — family convention).

- `electrical` — `ports[]`, `power`, `efficiency`, `protections[]`, `startup`, `paralleling`,
  `controlInterface`, `isolation` (shapes from `utils.json`, declaration flavor).
- `thermal` — `operatingTemperature`/`storageTemperature` (dimTol, °C), `cooling`,
  `deratings[]`, `acousticNoise`.
- `mechanical` — `width`/`height`/`depth` (m), `mass` (kg), `mounting` (PEAS `mountingStyle`), plus optional `pinout`/`landPattern` (shared PEAS types, 2026-08: the brick's terminal map and recommended land pattern),
  `ingressProtection` (IP code).
- `reliability` — `reliabilityDeclaration` (`mtbf` hours + standard + conditions).
- `provenance` — PEAS `provenance` data-source trail.

## `inputs.json`

- `designRequirements` (required) — see below.
- `operatingPoints[]` — datasheet declaration conditions, **not** the design corners (those
  live in `converter.tas.inputs.operatingPoints`). Each:
  `{ name*, ambientTemperature* (°C), mode?, portConditions[]* }`.
  `portCondition`: `{ port* (name ref), voltage? (V, RMS for AC), current? XOR power?,
  direction? (bidirectional ports) }` — deliberately mirrors TAS `operatingPointOutput`;
  `loadType` stays TAS-only.

## `inputs/designRequirements.json`

Required: `ports`, `power`.

| Field | Shape |
|---|---|
| `ports[]` | see `utils.json#port` below |
| `power` | `{ continuous* (W), peak?, peakDuration?, overload[]? {level (fraction >1), duration (s)} }` |
| `isolation` | `{ barriers[] {from*, to*, withstandVoltage* (V), workingVoltage?, type* functional/basic/supplementary/reinforced} — from/to are port names or `chassis`; touchCurrentMax? (A), safetyClass? I/II/III, esClass?, psClass?, moppCount?, pollutionDegree?, overvoltageCategory? }` |
| `efficiency` | `{ points[] {loadFraction*, efficiency*, atInputVoltage?, powerFactorMinimum?}, weighted? {scheme CEC/EU/custom, efficiency}, noLoadInputPower? (W), standbyInputPower? (W) }` — mandates (80 PLUS, DoE VI...) are `compliance[]` targets, not a separate enum |
| `protections[]` | `{ kind* (OVP/OCP/OPP/OTP/SCP/UVP/inputUVLO/inputOVLO/overFrequency/underFrequency/antiIslanding/groundFault), thresholdRange? (dimTol, native units), mode* (hiccup/latch/autoRestart/foldback/constantCurrent), port? }` |
| `startup` | `{ turnOnDelay?, riseTime?, monotonic?, prebiasSafe? }` |
| `controlInterface` | `{ enable? {polarity*}, syncIn?, syncOut?, digitalInterfaces[]? {protocol* pmbus/i2c/can/uart/modbus/ethernet, revision?}, telemetry[]?, margining? }` |
| `paralleling` | `{ maxUnits*, method* droop/activeShare/wireless, shareAccuracy?, droopSlope? (V/A) }` |
| `formFactor` | `{ maxDimensions (PEAS), maxMass (kg), mounting (PEAS mountingStyle), cooling (utils#cooling) }` |
| `environmental` | PEAS `environmentalQualification` |
| `acousticNoiseMax` | `{ level* (dBA), atAmbient? (°C) }` |
| `compliance[]` | `{ target* (PEAS complianceTarget), criterion? A/B/C, condition? }` |
| `reliability` | `{ mtbfMinimum? (h), lifeHours?, standard? (PEAS), conditions? {ambientTemperature, loadFraction, confidence} }` |
| `bom` | `{ targetUnitCost?, bannedSubstances[]?, preferredSuppliers[]?, secondSourceRequired?, aecQGrade? }` |
| `topology` | oneOf `{ forced }` \| `{ allowedFamilies[] }` (PEAS `topology`) |
| `name`, `market`, `application` | label / PEAS `market` / free-form |

## `utils.json` — the shared vocabulary

- **`port`** — `{ name*, direction* input/output/bidirectional, electrical* (oneOf below), reverse? {voltage, current, power} }`
  - `dc`: `voltage*` (dimTol; sign = polarity), `current`, `characteristic`, `adjustment`,
    `modes[]`, `regulation {line, load, cross, temperature}`, `ripple {p2pMax, rmsMax, bandwidth}`,
    `transient {stepFraction, deviationMax, recoveryTime, dIdtMax}`, `maxExternalCapacitance`,
    `remoteSense`, `holdupTime`, `inrushLimit`.
  - `acSinglePhase`: `voltage*` (RMS), `frequency*`, `apparentPower` (VA), `powerFactorRange`,
    `thdMax`, `gridRole` gridFollowing/gridForming/both, `holdupTime`, `inrushLimit`,
    `neutralRequired`, `dcAlternative {voltage}` (dual AC/DC rated inputs).
  - `acThreePhase`: as above + `wiring` wye/delta/wyeN (no `neutralRequired`).
  - `pv`: `mpptVoltageRange*`, `operatingVoltageRange`, `startVoltage`, `maxShortCircuitCurrent`.
- **`characteristic`** (oneOf on `kind`) — `constantVoltage {cvAccuracy}`,
  `cvcc {cvAccuracy, ccAccuracy}`, `constantPower {voltageRange*, currentMax*, powerMax*, ...}`,
  `fixedRatio {ratioK*, outputResistance, outputResistanceCurve}`, `unregulated {ratioK, outputResistance}`.
- **`adjustment`** — `{ range*, resolution?, mechanism* trimResistor/analogPin/digitalBus }`.
- **`portMode`** — `{ name*, voltage*, currentMax*, powerMax? }` (USB-PD PDO rows; operating
  points select one via `mode`).
- **`derating`** — `{ quantity* outputPower/outputCurrent/maximumAmbientTemperature, versus*
  ambientTemperature/inputVoltage/altitude/caseTemperature, port?, conditions? {airflow (m³/s), mounting},
  curve* (PEAS curve) }`.
- **`cooling`** (oneOf on `kind`) — `natural`, `forced {airflow m³/s, internalFan}`,
  `conduction {baseplateTemperatureMax}`, `liquid {flowRate m³/s}`. SI airflow.
- Plus `power`, `isolation`, `efficiency`, `protection`/`protectionMode`, `paralleling`,
  `startup`, `controlInterface`, `acousticNoise`, `complianceItem`,
  `reliabilityDeclaration`/`reliabilityConditions` (shapes above).

## `outputs.json`

`{ operatingPoint* (name ref), origin? (PEAS resultOrigin), methodUsed?, efficiency?,
powerFactor?, inputCurrentTHD?, inputCurrentRms?, standbyInputPower?, touchCurrent?,
acousticNoise?, portResults[]?, reliability? (reliabilityDeclaration) }`

`portResult`: `{ port*, voltageMean?, currentMean?, ripplePkPk?, rippleRms?, lineRegulation?,
loadRegulation?, crossRegulation[]? {versusPort*, value*}, transientDeviation?,
transientRecoveryTime?, frequency? (AC outputs) }`

Loss and temperature breakdowns are deliberately absent — they are `tas.outputs` content.

## Cross-references the schema cannot check (validator responsibilities)

- `portConditions[].port`, `portResults[].port`, `protections[].port`, `deratings[].port`,
  `isolation.barriers[].from/to` resolve to `ports[].name` (or `chassis`).
- `outputs[].operatingPoint` resolves to `inputs.operatingPoints[].name`.
- `operatingPoints[].mode` resolves to a `portMode.name` or a documented global mode.
- `direction` in a portCondition is required iff the port is `bidirectional`.
- Input-direction-only / output-direction-only port fields (marked in descriptions).
- COAS-vs-embedded-TAS consistency (the SUSPICIOUS rule above).
- `netlistFindings.pinFindings[].designator` resolves to a component of the embedded `tas` and `pin` to one of its
  pins; each `supplyTerminals[].net` to a net of the netlist the TAS was built from; a `stage`, when given, resolves to
  a `tas.topology.stages[].name` that holds that component (or net), and is needed when the designator repeats across stages.
- `bomSubstitutions[].stage` resolves to a `tas.topology.stages[].name`, `component` to a component of that
  stage's circuit, and `printedCode` differs from the partNumber in that component's `data` URI (checked by the
  reference-designs integrity test in `TAS/tests/test_data.py`).

## Examples

- `examples/01_buck_module_whitebox.json` — designed PoL module with embedded TAS, contract,
  declaration points and simulated results; one `bomSubstitutions` entry (L1 printed with a retired
  Coilcraft packaging letter, the URI points at the live code).
- `examples/02_acdc_psu_blackbox.json` — Mean-Well-style enclosed AC-DC PSU: full
  datasheetInfo (dual AC/DC input, trim, barriers, deratings, paralleling), commerce,
  qualification, measured outputs. No `tas`.
- `examples/03_microinverter_catalog.json` — bare catalog record: PV input + grid-forming AC
  output, weighted EU efficiency, anti-islanding protections. `converter` only.

## Tests

```bash
pip install pytest jsonschema referencing
pytest tests/ -q     # from the COAS repo root, siblings checked out alongside
```
