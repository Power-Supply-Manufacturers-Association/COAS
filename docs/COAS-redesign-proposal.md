# COAS redesign proposal — 2026-07-01

> **STATUS: IMPLEMENTED 2026-07-01** with decisions D1-D7 resolved by the user:
> D1 = tas optional **plus** a `converter/datasheetInfo.json` block mirroring the PEAS kids'
> designRequirements/datasheetInfo split (requirement vs declaration flavor of one shared
> vocabulary in `utils.json`); D2 = COAS-owned name-joined operating points; D3 = keep
> bom/topology slimmed; D4 = vocabulary in COAS utils; D5 = **MIT** (not Apache-2.0 as drafted
> below); D6 = nice-to-have tier **included** in v1 (overload ladder, dcAlternative dual
> rating, ES/PS/MOPP classes, compliance criterion/condition, MTBF confidence); D7 = TAS
> `outputRequirement.regulation` **extended in the same change** (constantPower / fixedRatio /
> unregulated + conditional `ratio`). Additional implementation choices: `COAS.json` requires
> only `converter` (bare catalog records validate; `dependentRequired: outputs → inputs`).
> See `docs/schema.md` for the field reference as shipped; §4-6 below are the design rationale
> and datasheet evidence.

Companion to `/home/alf/PSMA/REVIEW-2026-07-01.md` (§5). Grounded in (a) a field-by-field
redundancy map of COAS against the TAS it embeds, and (b) datasheet research across nine real
product classes: Mean Well RSP-750, Vicor DCM/BCM, DOSA quarter-bricks (Delta/GE), PoL modules
(TI TPSM846C24, Flex BMR491), telecom rectifiers (Eltek Flatpack2, Huawei R4850G2), an EV DCFC
module (UUGreenPower UR100030), Enphase IQ8 microinverter, Sinexcel PWS2-30K bidirectional PCS,
and USB-PD adapters (GlobTek/Anker) — plus the 80 PLUS / DoE VI / CoC Tier 2 / IEC 62368-1 /
CISPR 32 / PMBus declaration requirements. Source URLs in the review's research appendix.

**Nothing here is applied. Every schema change requires explicit approval.**

---

## 1. Diagnosis of COAS today

1. **Unbuildable.** All cross-repo `$ref`s are relative paths (`../../TAS/schemas/TAS.json`,
   `../../../PEAS/schemas/utils.json`). Resolved against the `$id` base `https://psma.com/coas/`
   they produce URIs that match no sibling `$id` — a `referencing.Registry` validator cannot load
   COAS at all. One `$ref` targets a def that does not exist anywhere:
   `PEAS/utils.json#/$defs/protectionMode`.
2. **Massively redundant with the embedded TAS, with *incompatible* shapes.** COAS re-declares
   operating points (index-aligned, current-only) that TAS defines better (name-joined, current
   XOR power, loadType, voltage setpoint); input source, line frequency, holdup, efficiency
   target, output rails, isolation working voltage — all already in `tas.inputs`. COAS outputs
   re-declare efficiency, power factor, ripple, loss breakdown, and component temperatures
   (keyed by TAS component name!) that `tas.outputs` owns. Polarity is an enum in COAS, a sign
   convention in TAS. `operatingPoints[].inputVoltage` is required even for AC points (the
   description says use `rmsInputVoltage` instead) — AC products cannot write a valid OP.
3. **Philosophy violations.** `outputs.json` uses `allOf` with an unsealed extension (open
   object); the mandate enum duplicates `compliance[]`; `operatingPointIndex` duplicates array
   position; protections mix overlapping kinds (OTP vs OVT, UVP vs UVLO).
4. **Cannot express four whole product classes** (research coverage matrix): fixed-ratio /
   unregulated bricks (Vicor K, R_OUT), CC/CV/CP characteristics (chargers, LED drivers,
   rectifier V-I curves), AC outputs (inverters: VA, frequency window, PF range, grid role),
   bidirectional ports (V2G/ESS). Also missing though declared on essentially every datasheet:
   output adjust/trim ranges, derating curves, multi-point mandate efficiency (the 80 PLUS 20 %
   point is inexpressible), paralleling declarations, leakage/touch current.
5. **No examples, no tests, no field docs; README says MIT while schemas say Apache-2.0.**

## 2. Design rules for the redesign

R1. **COAS holds only what TAS does not.** TAS owns the circuit: topology, stages, components,
    simulation, design-verification operating points, per-stage/per-component results. COAS owns
    the *product*: the datasheet contract, identity/commerce/qualification, and datasheet-grade
    measured results. No quantity has two homes. Where a COAS declaration and the embedded
    design spec both speak (e.g. input voltage range), they are **different assertions**
    (datasheet promise vs design target) and a consistency check belongs in a validator
    (Blade-Runner-style), not in schema dedup. Precedence rule, stated in the schema
    descriptions: **COAS is the product truth** — the COAS declaration is what the product
    promises; the embedded `tas.inputs.designRequirements` is the target the circuit was
    designed to; a COAS promise wider than the design target is a SUSPICIOUS finding for the
    validator, never a schema error.
R2. **Family philosophy**: `{inputs, converter, outputs}`; closed objects everywhere
    (`additionalProperties:false`); complete `oneOf` unions with `kind` discriminators; no
    `allOf` composition (the two `outputBase` fields are inlined); SI units; absolute
    `https://psma.com/...` cross-repo `$ref`s; human-readable enums; optional-by-omission for
    partial datasheet data (a catalog record with no bench data must validate).
R3. **As few fields as possible.** Every kept field has datasheet evidence; §6 lists deletions
    with the evidence that nothing declares them.
R4. **Any converter.** The port model must cover dc, single/three-phase AC, PV inputs,
    bidirectional ports, CC/CV/CP/fixed-ratio characteristics, programmable outputs, and
    mode-tabled products — the nine researched classes are the acceptance test (§7).

## 3. Top level

```
COAS.json  { inputs (req), converter (req), outputs (optional array) }
```

- `inputs` — the product design contract: `designRequirements` + `operatingPoints[]`
  (datasheet *declaration conditions*, joined to `outputs[]` by name — not the design
  verification corners, which live in `tas.inputs.operatingPoints`).
- `converter` — identity + embedded design: `manufacturerInfo` (req), `tas` (**optional** —
  present = white-box designed product; absent = black-box catalog product known only from its
  datasheet), `commerce`, `qualification`, `lifecycle`, `documentation` (all kept — research
  confirmed converter.json matches vendor practice; only addition: `class` on certifications).
- `outputs[]` — per-operating-point datasheet-grade measured/simulated results. Optional and
  no `minItems`: partial data validates. Detailed loss/temperature breakdowns are **not here**
  — they are `tas.outputs` content (white-box only).

All `$id`s `https://psma.com/coas/...`; refs to PEAS/TAS by absolute URI; Apache-2.0
everywhere (LICENSE file + README fix).

## 4. `inputs.designRequirements` — the new shape

### 4.1 `ports[]` (required, the centerpiece)

Replaces `inputSource` + `outputs[]`. One array, one entry per external power port.

```
port: { name (req, unique), direction: input|output|bidirectional (req), kind (req, oneOf) }
  kind=dc:            { voltage dimTol (req), current dimTol, characteristic, adjustment, modes[],
                        regulation{line,load,cross,temperature}, ripple{p2pMax,rmsMax,bandwidth},
                        transient{stepFraction,deviationMax,recoveryTime,dIdtMax},
                        maxExternalCapacitance, remoteSense, holdupTime*, inrushLimit* }
  kind=acSinglePhase: { voltage dimTol RMS (req), frequency dimTol (req), apparentPower,
                        powerFactorRange{min,max?}, thdMax, gridRole: gridFollowing|gridForming|both,
                        holdupTime*, inrushLimit*, neutralRequired* }
  kind=acThreePhase:  { as above + wiring: wye|delta|wyeN }
  kind=pv:            { mpptVoltageRange dimTol (req), operatingVoltageRange dimTol,
                        startVoltage, maxShortCircuitCurrent }
```
(* input-direction fields; a small `oneOf` on direction keeps them off pure outputs.)

- `characteristic` (output/bidir ports) — the regulated-variable model, a `oneOf` on `kind`:
  - `constantVoltage` (default; no extra fields — voltage/current above suffice)
  - `cvcc` — `{ ccAccuracy?, cvAccuracy? }` (CC/CV chargers; TAS `regulation:"both"` is the
    circuit-side mirror)
  - `constantPower` / `cvcccp` — `{ voltageRange (req), currentMax (req), powerMax (req),
    cvAccuracy?, ccAccuracy? }` (UUGreen 150–1000 V / 100 A CC / 30 kW CP envelope; Huawei
    V-I staircase)
  - `fixedRatio` — `{ ratioK (req), outputResistance?, outputResistanceCurve? }` (Vicor BCM
    K = 1/8, R_OUT(T))
  - `unregulated` — `{ ratioK?, outputResistance? }` (DOSA unregulated class)
- `adjustment` — `{ range dimTol (req), resolution?, mechanism: trimResistor|analogPin|
  digitalBus (req) }`. Replaces the bare `trim` boolean. Evidence: every researched product
  (Mean Well 43–55 V pot, DOSA ±trim resistor law, TI RSET, Flex VOUT_COMMAND, Huawei CAN).
- `modes[]` — `{ name (req), voltage (req), currentMax (req), powerMax? }`: discrete alternative
  contracts of one port (USB-PD PDO table; PPS as a mode with `adjustment`). Operating points
  reference a mode by name.
- Bidirectional ports may carry `reverse: { voltage?, current?, power? }` for asymmetric
  reverse ratings (Vicor BCM reverse table, Sinexcel charge/discharge).

`groupReturn`, `polarity`, `isolatedFromInput`, `sequencing` are **gone**: polarity by sign
(TAS convention), commoning/isolation expressed once in `isolation.barriers[]`, sequencing
deleted (§6).

### 4.2 The rest of designRequirements

| Field | Shape | Evidence / change |
|---|---|---|
| `power` | `{ continuous (req), peak?, peakDuration? }` | kept (sum-of-rails ≠ sum of maxima); overload ladders stay nice-to-have |
| `isolation` | `{ barriers[]: { from (req), to (req), withstandVoltage (req), workingVoltage?, type: functional\|basic\|supplementary\|reinforced (req) }, touchCurrentMax?, safetyClass: I\|II\|III?, pollutionDegree?, overvoltageCategory? }` — `from`/`to` are port names plus reserved `chassis` | every isolated datasheet declares 2–3 barriers (I/P–O/P, I/P–FG, O/P–FG); touch current on every AC-DC datasheet + 62368-1. Single-barrier object couldn't express this. Creepage/clearance dropped (§6) |
| `efficiency` | `{ points[]: { loadFraction (req), minimum (req), atInputVoltage?, minimumPowerFactor? }, weighted: { scheme: CEC\|EU\|custom, minimum }?, noLoadInputPowerMax?, standbyInputPowerMax? }` | fixed fullLoad/halfLoad/10 % couldn't express the 80 PLUS 20 % point, DoE 25/75 %, Ruby 5 %, or CEC weighting. `mandate` enum **deleted** — a mandate is a `compliance[]` target (one home) |
| `deratings[]` | `{ quantity: outputPower\|outputCurrent\|maxAmbient (req), versus: ambientTemperature\|inputVoltage\|altitude\|caseTemperature (req), port?, conditions { airflow?, mounting? }?, curve ($ref PEAS utils curve) (req) }` | on every researched datasheet (power-vs-Tamb, power-vs-Vin, altitude formulas, airflow families); PEAS `curve` already exists |
| `paralleling` | `{ maxUnits (req), method: droop\|activeShare\|wireless (req), shareAccuracy?, droopSlope? }` | 6 of 9 classes declare it (Eltek ±5 %, GE droop 0.5 V, Vicor 8-unit array, Flex group-of-3, UUGreen 60 on CAN). Absorbs the `currentShare` boolean |
| `protections[]` | `{ kind (req), thresholdRange dimTol?, mode (req), port? (name, not index) }` — kind enum: `OVP, OCP, OPP, OTP, SCP, UVP, inputUVLO, inputOVLO, overFrequency, underFrequency, antiIslanding, groundFault`; `protectionMode` def (`hiccup, latch, autoRestart, foldback, constantCurrent`) defined in **COAS utils.json** (the PEAS def never existed) | fixes the OVT/OTP + UVP/UVLO overlap; dimTol threshold covers datasheet min/max ranges and UVLO on/off pairs; grid kinds cover UL 1741/IEEE 1547 products |
| `startup` | `{ turnOnDelay?, riseTime?, monotonic?, prebiasSafe? }` | on every brick/module datasheet |
| `controlInterface` | `{ enable?: { polarity: activeHigh\|activeLow }, syncIn?, syncOut?, digitalInterfaces[]: { protocol: pmbus\|i2c\|can\|uart\|modbus\|ethernet, revision? }, telemetry[]: voltage\|current\|temperature\|power\|energy\|dutyCycle\|frequency\|status, margining? }` | `pmbus{address}`/`i2c`/`psi`/`svid`/`trim`/`currentShare` flat booleans replaced: address is configuration not product; psi/svid on zero researched datasheets; trim→`adjustment`; currentShare→`paralleling`; CAN added (Huawei/UUGreen/Eltek are CAN products) |
| `formFactor` | `{ maxDimensions, maxMass, mounting, cooling }` | kept; `coolingMethod` def moves to COAS utils with SI `airflow` in m³/s (the PEAS copy's CFM is the only non-SI field in the family) |
| `environmental` | PEAS `environmentalQualification` | kept |
| `acousticNoiseMax` | `{ level (req, dBA), atAmbient? }` | every fan-cooled product declares it |
| `compliance[]` | PEAS `complianceTarget` | kept; absorbs efficiency mandates and EMC class declarations |
| `reliability` | `{ mtbfMinimum?, lifeHours?, standard?, conditions { ambientTemperature?, loadFraction?, confidence? }? }` | `targetFIT` (redundant with MTBF), `useEnvironment` MIL-217 codes dropped — datasheets qualify by Telcordia method/load/confidence |
| `bom` | `{ targetUnitCost?, bannedSubstances[]?, preferredSuppliers[]?, secondSourceRequired?, aecQGrade? }` | `maxComponentCount` deleted (§6) |
| `topology` | `oneOf: { forced } \| { allowedFamilies[] }` (PEAS topology def) | kept, tightened to a real variant union |
| `name`, `market`, `application` | unchanged | |

### 4.3 `inputs.operatingPoints[]`

Datasheet declaration conditions (typ. 230 VAC/full-load/25 °C), joined to `outputs[]` by
`name` — the TAS join convention, not index alignment.

```
{ name (req, unique), ambientTemperature (req), mode?,
  portConditions[] (req): { port (req, name ref), voltage?, current? XOR power?, direction? } }
```

Fixes the AC bug structurally: a port's voltage is RMS iff its `kind` is AC — no parallel
`rmsInputVoltage` field. `direction` disambiguates bidirectional ports at that point.
`dutyProfile` deleted (dangling concept).

This shape deliberately mirrors TAS's `operatingPointOutput` (name-joined, `voltage` setpoint
override, `current` XOR `power` as a strict oneOf) so the two layers share one vocabulary and
a TAS simulator can consume COAS conditions directly. The single deliberate divergence:
`loadType` (resistive/CC/CPL small-signal behaviour) stays TAS-only — it is a simulation
concern, not a datasheet declaration.

## 5. `outputs[]`

One entry per declared operating point; everything optional except the join key. The two
`outputBase` fields are inlined (no `allOf`), object closed.

```
{ operatingPoint (req, name ref), origin: measurement|simulation|calculation?, methodUsed?,
  efficiency?, powerFactor?, inputCurrentTHD?, inputCurrentRms?, standbyInputPower?,
  touchCurrent?, acousticNoise?,
  portResults[]: { port (req), voltageMean?, currentMean?, ripplePkPk?, rippleRms?,
                   lineRegulation?, loadRegulation?,
                   crossRegulation[]: { versusPort (req), value (req) }?,
                   transientDeviation?, transientRecoveryTime? }?,
  reliability: { mtbf (req), standard?, conditions? }? }
```

Deleted vs today: `lossBreakdown`, `componentTemperatures`, `thermalResistanceUsed`,
`operatingPointIndex` — the first three are `tas.outputs` content verbatim (component
temperatures are literally keyed by TAS component names), the last duplicates array position.
The COAS-only result that TAS lacks — the reliability prediction — stays.

## 6. Deletions (field → evidence)

| Deleted | Why |
|---|---|
| `inputs.operatingPoints` index-alignment, `outputCurrents[]`, `rmsInputVoltage`, `dutyProfile` | replaced by name-joined portConditions (§4.3) |
| `inputSource`, per-rail `outputs[]` (old shapes) | replaced by `ports[]` |
| `inputSource.sourceImpedance` | appears only as a test-fixture condition (12 µH reflected-ripple fixture), never a product requirement |
| `inputSource.neutralRequired` as top-level | folded into acThreePhase `wiring` |
| `outputs[].sequencing` (rank, rampRate) | board-level system design; no product datasheet declares power-up rank |
| `outputs[].polarity`, `isolatedFromInput`, `groupReturn` | sign convention (TAS) + `isolation.barriers[]` |
| `efficiency.mandate` enum | a mandate is a compliance target; enum was incomplete (no Ruby, EU 2019/1782, CEC, Energy Star) and had one home too many |
| `isolation.required`, `creepage`, `clearance`, `class` (single) | presence of barriers ⇒ required; creepage/clearance are design internals — products declare the granted cert instead; single class → per-barrier `type` |
| `protections[].tolerance` (fraction), `appliesToOutputIndex`, kinds `OVT` | dimTol threshold range subsumes tolerance; port by name; OVT duplicated OTP |
| `controlInterface.pmbus.address`, `i2c`, `psi`, `svid`, `trim`, `currentShare` | §4.2 controlInterface row |
| `magnetics` (whole object) | never appears at converter-product level; duplicates MAS/TAS-level constraints |
| `bom.maxComponentCount` | never declared anywhere |
| `reliability.targetFIT`, `useEnvironment` | FIT = 1e9/MTBF; MIL-217 environment codes absent from all researched MTBF rows |
| `outputs[].lossBreakdown`, `componentTemperatures`, `operatingPointIndex` | §5 |
| `converter.tas` required | black-box catalog products exist (competitor PSUs known only from datasheets) |

Kept-but-questioned (your veto): `bom` and `topology` are design-pipeline contract, not
datasheet content — they stay because COAS `inputs` is also the contract Heaviside designs
against, but say the word and they go.

## 7. Coverage proof — the nine product classes

| Product | Expressed as |
|---|---|
| Mean Well RSP-750 | ac input port (+PF range via characteristic of the PFC? no — declared PF is an `outputs[].powerFactor` result + `efficiency.points minimumPowerFactor`); dc output port with `adjustment` (pot 43–55 V); `deratings[]` (vs Tamb, vs Vin, vs altitude); `isolation.barriers[]` 3×; `touchCurrentMax`; protections; compliance |
| Vicor DCM / BCM | dc ports; DCM: `adjustment` (analogPin 60–110 %), derating curves; BCM: `characteristic.fixedRatio { ratioK: 0.125, outputResistanceCurve }`, `reverse` ratings on a bidirectional port |
| DOSA quarter-brick | `mounting: brick-qtr`; `adjustment { mechanism: trimResistor }`; `characteristic.unregulated` for that class; `paralleling { method: droop, droopSlope }`; `startup { prebiasSafe }`; `maxExternalCapacitance` |
| PoL module (TPSM846C24/BMR491) | non-isolated (no barriers); `adjustment { digitalBus }` / RSET; `paralleling { maxUnits: 2, activeShare }`; syncIn + digitalInterfaces pmbus |
| Telecom rectifier | ac input; dc output with `characteristic.cvcccp` (CV→CP→CC ladder); `adjustment { digitalBus: can }`; `paralleling`; `acousticNoiseMax`; deratings vs Vin/Tamb/altitude |
| EV DCFC module (UR100030) | `characteristic.constantPower { voltageRange 150–1000 V, currentMax 100 A, powerMax 30 kW, cvAccuracy, ccAccuracy }`; CAN; 60-unit paralleling; 55 °C derating knee |
| Enphase IQ8 | pv input port (mppt/operating/start windows, maxIsc); acSinglePhase **output** port (apparentPower 300 VA peak / continuous via power.continuous, frequency window, powerFactorRange 0.85 lead–lag, thdMax, gridRole); `paralleling { maxUnits per branch }`; `efficiency.weighted { scheme: CEC }`; night tare = standbyInputPowerMax |
| Bidirectional PCS (PWS2-30K) | one `direction: bidirectional` battery port with `reverse` ratings; grid port `gridRole: both`; global `mode` on operating points (grid-tied vs stand-alone spec tables); protections antiIslanding/OFP/UFP |
| USB-PD adapter | dc output port with `modes[]` = PDO table + PPS as `adjustment { range 3.3–21 V, resolution 0.02 V }`; per-mode operating points; compliance DoE-VI/CoC targets |

Frame verdict (research): the three-section, per-OP frame is sound for all nine classes;
chargers are point-sets (with voltage in portConditions), inverters need only the AC port
type, bidirectional needs only the direction attribute — none break the frame.

## 8. Implementation plan

1. **Schemas** (rewrite in place, `schemas/`): `COAS.json`, `converter.json` (tas optional,
   certifications +`class`), `inputs.json`, `inputs/designRequirements.json` (§4),
   `outputs.json` (§5), `utils.json` (real defs now: `protectionMode`, `port` variants,
   `characteristic` variants, `coolingMethod` SI). All refs absolute; all objects closed; no
   allOf; Apache-2.0 SPDX + LICENSE + README license fix.
2. **Examples** (`examples/`): minimum three — a white-box designed DC-DC (embedding one of the
   repaired TAS converter docs), a black-box AC-DC PSU (Mean Well-shaped), and one hard case
   (IQ8-shaped inverter or UUGreen charger).
3. **Tests** (`tests/test_schemas.py`, pytest + jsonschema + referencing, per RAS pattern):
   meta-validation, registry resolution of every `$ref` (would have caught the protectionMode
   dangler and the relative-ref breakage), examples validate, negative cases (two kinds on one
   port, current+power in one portCondition, dangling port/OP names where expressible,
   index-junk in closed objects).
4. **Docs**: `docs/schema.md` field reference generated fresh; retire `COAS-proposal.md` to
   `docs/archive/`.
5. **TAS follow-up RFCs** (separate, governance-gated, *not* blockers): `topology.json portType`
   gains `acOutput`/bidirectional typing; `inputs.operatingPoint` gains optional `mode`;
   both flagged independently by the TAS/CIAS reviews.
6. **PEAS follow-up** (governance): push the COAS-only defs (`mountingStyle`, `coolingMethod`,
   `environmentalQualification`, `reliabilityStandard`) down to COAS utils, or keep them in
   PEAS — either way fix `coolingMethod`'s non-SI CFM. COAS redesign does not depend on the
   outcome (it can ref either home).

## 9. Open decisions (need your answer before implementation)

| # | Question | Recommendation |
|---|---|---|
| D1 | `converter.tas` optional (black-box catalog products)? | **Yes** — required-tas makes a competitor-product catalog impossible |
| D2 | Operating points: COAS-owned datasheet conditions (name-joined) vs reusing `tas.inputs.operatingPoints`? | **COAS-owned** — they are different sets (datasheet conditions vs design corners) and black-box products have no tas |
| D3 | Keep `bom` + `topology` constraint in designRequirements? | Keep (Heaviside design contract), slim as specified |
| D4 | `protectionMode` + new vocab: COAS utils vs PEAS utils? | **COAS utils** — single consumer today; lift later if a sibling needs it |
| D5 | License | Apache-2.0 family-wide |
| D6 | Nice-to-have tier (overload ladder, dual AC/DC input rating, ES/PS/MOPP classes, compliance `criterion`/`condition`, MTBF confidence fields) | Defer to v1.1 — none block any of the nine classes |
| D7 | Should the `characteristic` vocabulary (CC/CP envelope, `fixedRatio` K + R_OUT) also extend TAS's `outputRequirement.regulation` enum (`voltage\|current\|both`)? A Vicor BCM output is inexpressible in TAS today too, and this affects the Kirchhoff design pipeline | **COAS-only in v1**; file the TAS extension as a separate RFC alongside the `portType: acOutput` one (§8.5) — don't couple the COAS rewrite to TAS governance |
