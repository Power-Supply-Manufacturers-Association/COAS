"""COAS schema tests: meta-validation, full $ref resolution, example validation,
and negative cases for the closed-object / variant rules.

Run from the COAS repo root (siblings PEAS/TAS/CIAS/... must be checked out
alongside, per the PSMA workspace layout):

    pytest tests/ -q
"""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

REPO = Path(__file__).resolve().parents[1]
WORKSPACE = REPO.parent

# TAS.json refs CIAS and PEAS; PEAS refs every component family — load them all.
SIBLING_REPOS = ["PEAS", "TAS", "CIAS", "MAS", "CAS", "SAS", "RAS", "AAS", "CTAS", "CONAS", "TDAS"]

COAS_SCHEMAS = sorted(REPO.glob("schemas/**/*.json"))


def build_registry():
    resources = []
    for repo in SIBLING_REPOS + ["COAS"]:
        for path in (WORKSPACE / repo / "schemas").rglob("*.json"):
            doc = json.loads(path.read_text())
            uri = doc.get("$id")
            if uri:
                resources.append((uri, Resource.from_contents(doc, default_specification=DRAFT202012)))
    return Registry().with_resources(resources)


@pytest.fixture(scope="session")
def registry():
    return build_registry()


@pytest.fixture(scope="session")
def coas_validator(registry):
    root = json.loads((REPO / "schemas/COAS.json").read_text())
    return Draft202012Validator(root, registry=registry)


@pytest.fixture()
def blackbox_doc():
    return json.loads((REPO / "examples/02_acdc_psu_blackbox.json").read_text())


def assert_valid(validator, doc):
    errors = list(validator.iter_errors(doc))
    assert not errors, "\n".join(e.message for e in errors[:5])


def assert_invalid(validator, doc):
    assert list(validator.iter_errors(doc)), "expected validation failure, got none"


# --- schema hygiene -----------------------------------------------------------


@pytest.mark.parametrize("path", COAS_SCHEMAS, ids=lambda p: str(p.relative_to(REPO)))
def test_schema_meta_validates(path):
    Draft202012Validator.check_schema(json.loads(path.read_text()))


@pytest.mark.parametrize("path", COAS_SCHEMAS, ids=lambda p: str(p.relative_to(REPO)))
def test_schema_id_matches_location(path):
    doc = json.loads(path.read_text())
    expected = "https://psma.com/coas/" + str(path.relative_to(REPO / "schemas"))
    assert doc["$id"] == expected


def test_every_ref_resolves(registry):
    """Walk every $ref in every COAS schema and resolve it through the registry.
    This is the check that would have caught the dangling protectionMode ref and
    the relative-path refs of the original COAS."""
    def walk(node, refs):
        if isinstance(node, dict):
            if "$ref" in node:
                refs.append(node["$ref"])
            for v in node.values():
                walk(v, refs)
        elif isinstance(node, list):
            for v in node:
                walk(v, refs)

    for path in COAS_SCHEMAS:
        doc = json.loads(path.read_text())
        base = doc["$id"]
        refs = []
        walk(doc, refs)
        resolver = registry.resolver(base_uri=base)
        for ref in refs:
            resolver.lookup(ref)  # raises Unresolvable on failure


# --- examples -----------------------------------------------------------------


@pytest.mark.parametrize(
    "example",
    sorted((REPO / "examples").glob("*.json")),
    ids=lambda p: p.name,
)
def test_example_validates(coas_validator, example):
    assert_valid(coas_validator, json.loads(example.read_text()))


def test_whitebox_embedded_tas_validates_against_tas(registry):
    doc = json.loads((REPO / "examples/01_buck_module_whitebox.json").read_text())
    tas_root = json.loads((WORKSPACE / "TAS/schemas/TAS.json").read_text())
    tas_validator = Draft202012Validator(tas_root, registry=registry)
    assert_valid(tas_validator, doc["converter"]["tas"])


# --- negative cases -----------------------------------------------------------


def test_converter_required(coas_validator):
    assert_invalid(coas_validator, {})


def test_outputs_require_inputs(coas_validator, blackbox_doc):
    del blackbox_doc["inputs"]
    assert_invalid(coas_validator, blackbox_doc)


def test_bare_catalog_record_is_valid(coas_validator, blackbox_doc):
    doc = {"converter": blackbox_doc["converter"]}
    assert_valid(coas_validator, doc)


def test_root_is_closed(coas_validator, blackbox_doc):
    blackbox_doc["junkKey"] = 1
    assert_invalid(coas_validator, blackbox_doc)


def test_port_kind_variants_are_exclusive(coas_validator, blackbox_doc):
    port = blackbox_doc["inputs"]["designRequirements"]["ports"][0]
    # an acSinglePhase port must not carry dc-only fields
    port["electrical"]["characteristic"] = {"kind": "constantVoltage"}
    assert_invalid(coas_validator, blackbox_doc)


def test_port_electrical_is_closed(coas_validator, blackbox_doc):
    blackbox_doc["inputs"]["designRequirements"]["ports"][1]["electrical"]["typoField"] = 1
    assert_invalid(coas_validator, blackbox_doc)


def test_port_condition_current_xor_power(coas_validator, blackbox_doc):
    cond = blackbox_doc["inputs"]["operatingPoints"][0]["portConditions"][1]
    cond["power"] = 750.0  # already has current
    assert_invalid(coas_validator, blackbox_doc)


def test_fixed_ratio_requires_k(coas_validator, blackbox_doc):
    port = blackbox_doc["inputs"]["designRequirements"]["ports"][1]
    port["electrical"]["characteristic"] = {"kind": "fixedRatio"}
    assert_invalid(coas_validator, blackbox_doc)
    port["electrical"]["characteristic"] = {"kind": "fixedRatio", "ratioK": 0.125}
    assert_valid(coas_validator, blackbox_doc)


def test_constant_power_requires_envelope(coas_validator, blackbox_doc):
    port = blackbox_doc["inputs"]["designRequirements"]["ports"][1]
    port["electrical"]["characteristic"] = {"kind": "constantPower", "powerMax": 30000.0}
    assert_invalid(coas_validator, blackbox_doc)
    port["electrical"]["characteristic"] = {
        "kind": "constantPower",
        "voltageRange": {"minimum": 150.0, "maximum": 1000.0},
        "currentMax": 100.0,
        "powerMax": 30000.0,
    }
    assert_valid(coas_validator, blackbox_doc)


def test_barrier_requires_type(coas_validator, blackbox_doc):
    barrier = blackbox_doc["inputs"]["designRequirements"]["isolation"]["barriers"][0]
    del barrier["type"]
    assert_invalid(coas_validator, blackbox_doc)


def test_efficiency_fraction_bounds(coas_validator, blackbox_doc):
    blackbox_doc["outputs"][0]["efficiency"] = 92.0
    assert_invalid(coas_validator, blackbox_doc)


def test_protection_kind_enum(coas_validator, blackbox_doc):
    blackbox_doc["inputs"]["designRequirements"]["protections"][0]["kind"] = "OVT"
    assert_invalid(coas_validator, blackbox_doc)


def test_topology_constraint_variants_exclusive(coas_validator, blackbox_doc):
    blackbox_doc["inputs"]["designRequirements"]["topology"] = {
        "forced": "flybackConverter",
        "allowedFamilies": ["flybackConverter"],
    }
    assert_invalid(coas_validator, blackbox_doc)
    blackbox_doc["inputs"]["designRequirements"]["topology"] = {"forced": "flybackConverter"}
    assert_valid(coas_validator, blackbox_doc)


def test_output_result_port_block_closed(coas_validator, blackbox_doc):
    blackbox_doc["outputs"][0]["portResults"][0]["typoField"] = 1
    assert_invalid(coas_validator, blackbox_doc)


def test_adjustment_requires_mechanism(coas_validator, blackbox_doc):
    port = blackbox_doc["inputs"]["designRequirements"]["ports"][1]
    port["electrical"]["adjustment"] = {"range": {"minimum": 43.0, "maximum": 56.0}}
    assert_invalid(coas_validator, blackbox_doc)


def test_pdo_modes_validate(coas_validator, blackbox_doc):
    port = blackbox_doc["inputs"]["designRequirements"]["ports"][1]
    port["electrical"]["modes"] = [
        {"name": "5V3A", "voltage": 5.0, "currentMax": 3.0},
        {"name": "20V5A", "voltage": 20.0, "currentMax": 5.0, "powerMax": 100.0},
    ]
    assert_valid(coas_validator, blackbox_doc)


def test_bidirectional_port_with_reverse(coas_validator, blackbox_doc):
    ports = blackbox_doc["inputs"]["designRequirements"]["ports"]
    ports.append({
        "name": "BATTERY",
        "direction": "bidirectional",
        "electrical": {
            "kind": "dc",
            "voltage": {"minimum": 200.0, "maximum": 750.0},
            "current": {"maximum": 90.0},
        },
        "reverse": {"current": 90.0, "power": 30000.0},
    })
    assert_valid(coas_validator, blackbox_doc)


# --- manufacturerInfo (COAS-own closed object, offeringType) -----------------


def test_offering_type_values(coas_validator, blackbox_doc):
    for value in ("commercialProduct", "referenceDesign", "evaluationBoard"):
        blackbox_doc["converter"]["manufacturerInfo"]["offeringType"] = value
        assert_valid(coas_validator, blackbox_doc)


def test_offering_type_unknown_value_refused(coas_validator, blackbox_doc):
    blackbox_doc["converter"]["manufacturerInfo"]["offeringType"] = "demoKit"
    assert_invalid(coas_validator, blackbox_doc)


def test_manufacturer_info_is_closed(coas_validator, blackbox_doc):
    blackbox_doc["converter"]["manufacturerInfo"]["typoField"] = 1
    assert_invalid(coas_validator, blackbox_doc)


def test_manufacturer_info_requires_name(coas_validator, blackbox_doc):
    del blackbox_doc["converter"]["manufacturerInfo"]["name"]
    assert_invalid(coas_validator, blackbox_doc)


def test_manufacturer_info_carries_every_peas_field(registry):
    """COAS copies the PEAS manufacturerInfo fields by pointer; a field PEAS adds later must be added here too."""
    peas = json.loads((WORKSPACE / "PEAS/schemas/utils.json").read_text())["$defs"]["manufacturerInfo"]["properties"]
    coas = json.loads((REPO / "schemas/converter.json").read_text())["properties"]["manufacturerInfo"]["properties"]
    assert set(peas) <= set(coas), sorted(set(peas) - set(coas))


# --- bomSubstitutions (Alf approved 2026-12-05) -------------------------------


@pytest.fixture()
def whitebox_doc():
    return json.loads((REPO / "examples/01_buck_module_whitebox.json").read_text())


def test_bom_substitution_example_has_entry(coas_validator, whitebox_doc):
    """Guard: the white-box example carries a bomSubstitutions entry, so the negatives below mutate a real one."""
    assert whitebox_doc["converter"]["bomSubstitutions"]
    assert_valid(coas_validator, whitebox_doc)


@pytest.mark.parametrize("reason", ["vendorNamedSuccessor", "packagingVariant", "revisionSuffix"])
def test_bom_substitution_known_reason_accepted(coas_validator, whitebox_doc, reason):
    """Every value of the closed reason enum validates (revisionSuffix: Alf approved 2026-12-05)."""
    whitebox_doc["converter"]["bomSubstitutions"][0]["reason"] = reason
    assert_valid(coas_validator, whitebox_doc)


def test_bom_substitution_unknown_reason_refused(coas_validator, whitebox_doc):
    whitebox_doc["converter"]["bomSubstitutions"][0]["reason"] = "equivalentPart"
    assert_invalid(coas_validator, whitebox_doc)


@pytest.mark.parametrize("field", ["stage", "component", "printedCode", "reason", "sourceUrl"])
def test_bom_substitution_requires_field(coas_validator, whitebox_doc, field):
    del whitebox_doc["converter"]["bomSubstitutions"][0][field]
    assert_invalid(coas_validator, whitebox_doc)


def test_bom_substitution_entry_is_closed(coas_validator, whitebox_doc):
    whitebox_doc["converter"]["bomSubstitutions"][0]["note"] = "free text"
    assert_invalid(coas_validator, whitebox_doc)


def test_bom_substitutions_require_tas(coas_validator, whitebox_doc):
    del whitebox_doc["converter"]["tas"]
    assert_invalid(coas_validator, whitebox_doc)
    del whitebox_doc["converter"]["bomSubstitutions"]
    assert_valid(coas_validator, whitebox_doc)


# --- netlistFindings (Alf approved 2026-12-09, with the optional `stage` key) --

# Worked example. SYNTHETIC: the designators, quotes and URLs are illustrative fixture
# values (the schema does not resolve designators into `tas`; integrity code does), not
# findings about a real design. It rides on the white-box example, which has the `tas`
# that netlistFindings requires.
NETLIST_FINDINGS_EXAMPLE = {
    "pinFindings": [
        {
            "designator": "U10", "pin": "7", "pinName": "ENSR", "verdict": "violation", "rule": "connectIfUnused",
            "evidence": {"quote": "If the synchronous rectifier is not used, connect ENSR to GND.",
                         "sourceUrl": "https://www.ti.com/lit/ds/symlink/example.pdf", "page": 6},
        },
        {
            "designator": "U1", "pin": "4", "pinName": "NC", "verdict": "accepted", "rule": "noConnect",
            "evidence": {"quote": "NC: no internal connection.",
                         "sourceUrl": "https://www.ti.com/lit/ds/symlink/example.pdf", "page": 3},
        },
        {"designator": "U2", "pin": "A1", "pinName": "PA0", "verdict": "review", "reason": "needsConfiguration"},
        {"designator": "U3", "pin": "12", "pinName": "FB2", "verdict": "missedWire"},
        {"designator": "U3", "pin": "13", "pinName": "SYNC", "verdict": "labelOnly"},
    ],
    "supplyTerminals": [
        {
            "name": "VDD_3R3_STBY", "net": "N_R212_2",
            "voltage": {
                "value": 3.3,
                "evidence": {"quote": "Standby supply: 3.3 V from the host board.",
                             "sourceUrl": "https://www.ti.com/lit/pdf/EXAMPLE", "page": 2},
                "provenance": [{"source": "manufacturerDatasheet", "sourceUrl": "https://www.ti.com/lit/pdf/EXAMPLE",
                                "verification": "valuesReadFromSource", "verificationDate": "2026-12-09"}],
            },
        },
        {"name": "VBUS_EXT", "net": "N_J1_1"},
    ],
}


@pytest.fixture()
def findings_doc(whitebox_doc):
    whitebox_doc["converter"]["netlistFindings"] = copy.deepcopy(NETLIST_FINDINGS_EXAMPLE)
    return whitebox_doc


@pytest.fixture(scope="session")
def netlist_findings_validator(registry):
    schema = json.loads((REPO / "schemas/converter/netlistFindings.json").read_text())
    return Draft202012Validator(schema, registry=registry)


def test_netlist_findings_fragment_validates(netlist_findings_validator):
    assert_valid(netlist_findings_validator, NETLIST_FINDINGS_EXAMPLE)


def test_netlist_findings_full_record_validates(coas_validator, findings_doc):
    """Guard: the worked example is valid, so each negative below fails for its own mutation only."""
    assert_valid(coas_validator, findings_doc)


def _nf(doc):
    return doc["converter"]["netlistFindings"]


NETLIST_FINDINGS_NEGATIVES = {
    "accepted_without_evidence": lambda nf: nf["pinFindings"][1].pop("evidence"),
    "review_carrying_evidence": lambda nf: nf["pinFindings"][2].update(evidence=copy.deepcopy(nf["pinFindings"][1]["evidence"])),
    "unknown_rule": lambda nf: nf["pinFindings"][1].update(rule="mayBeOpen"),
    "violation_with_rule_noConnect": lambda nf: nf["pinFindings"][0].update(rule="noConnect"),
    "unknown_reason": lambda nf: nf["pinFindings"][2].update(reason="because"),
    "free_text_note_key": lambda nf: nf["pinFindings"][3].update(note="x"),
    "evidence_page_0": lambda nf: nf["pinFindings"][0]["evidence"].update(page=0),
    "voltage_without_evidence": lambda nf: nf["supplyTerminals"][0]["voltage"].pop("evidence"),
    "empty_netlist_findings": lambda nf: [nf.pop("pinFindings"), nf.pop("supplyTerminals")],
}


@pytest.mark.parametrize("mutation", sorted(NETLIST_FINDINGS_NEGATIVES))
def test_netlist_findings_negative(coas_validator, findings_doc, mutation):
    NETLIST_FINDINGS_NEGATIVES[mutation](_nf(findings_doc))
    assert_invalid(coas_validator, findings_doc)


def test_netlist_findings_require_tas(coas_validator, findings_doc):
    del findings_doc["converter"]["tas"]
    del findings_doc["converter"]["bomSubstitutions"]  # isolate the netlistFindings -> tas rule
    assert_invalid(coas_validator, findings_doc)
    del findings_doc["converter"]["netlistFindings"]
    assert_valid(coas_validator, findings_doc)


def test_netlist_findings_stage_key(coas_validator, findings_doc):
    """Optional `stage` (as bomSubstitutions[].stage): the same designator/pin may be reported once per TAS stage,
    on every verdict branch and on supply terminals; a non-string stage is refused."""
    nf = _nf(findings_doc)
    for entry in nf["pinFindings"]:
        entry["stage"] = "power_stage"
    twin = copy.deepcopy(nf["pinFindings"][3])
    twin["stage"] = "controller"
    nf["pinFindings"].append(twin)
    nf["supplyTerminals"][1]["stage"] = "power_stage"
    assert_valid(coas_validator, findings_doc)
    nf["pinFindings"][0]["stage"] = 1
    assert_invalid(coas_validator, findings_doc)
    nf["pinFindings"][0]["stage"] = "power_stage"
    nf["supplyTerminals"][0]["stage"] = ["power_stage"]
    assert_invalid(coas_validator, findings_doc)
