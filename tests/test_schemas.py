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


@pytest.mark.parametrize("where", ["inputs", "converter"])
def test_efficiency_point_above_rated_load_accepted(coas_validator, blackbox_doc, where):
    # a maker's row measured slightly above the rating (TI PMP8673: 3.021 A on 3 A)
    eff = (blackbox_doc["inputs"]["designRequirements"] if where == "inputs"
           else blackbox_doc["converter"]["datasheetInfo"]["electrical"])["efficiency"]
    eff["points"][0]["loadFraction"] = 1.007
    assert_valid(coas_validator, blackbox_doc)


def test_efficiency_point_zero_load_refused(coas_validator, blackbox_doc):
    blackbox_doc["converter"]["datasheetInfo"]["electrical"]["efficiency"]["points"][0]["loadFraction"] = 0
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


@pytest.mark.parametrize("reason", ["vendorNamedSuccessor", "packagingVariant", "revisionSuffix",
                                    "printedCodeNotManufacturerCode"])
def test_bom_substitution_known_reason_accepted(coas_validator, whitebox_doc, reason):
    """Every value of the closed reason enum validates (revisionSuffix: Alf approved 2026-12-05)
    (printedCodeNotManufacturerCode: Alf approved 2026-12-28)."""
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


# --- schemaVersion and the lists COAS takes from PEAS and TAS -----------------


def test_schema_version_accepted_and_checked(coas_validator, blackbox_doc):
    blackbox_doc["schemaVersion"] = "1.0.0"
    assert_valid(coas_validator, blackbox_doc)
    blackbox_doc["schemaVersion"] = "one"
    assert_invalid(coas_validator, blackbox_doc)


def test_lifecycle_status_is_the_peas_list(coas_validator, blackbox_doc):
    lifecycle = blackbox_doc["converter"].setdefault("lifecycle", {})
    for value in ("preview", "prototype", "production", "nrnd", "lastTimeBuy", "obsolete"):
        lifecycle["status"] = value
        assert_valid(coas_validator, blackbox_doc)
    lifecycle["status"] = "active"
    assert_invalid(coas_validator, blackbox_doc)


def test_port_direction_is_the_tas_list(coas_validator, blackbox_doc):
    port = blackbox_doc["converter"]["datasheetInfo"]["electrical"]["ports"][0]
    port["direction"] = "sideways"
    assert_invalid(coas_validator, blackbox_doc)


@pytest.mark.parametrize("reliability, ok", [
    ({"mtbf": 292100.0, "standard": "Telcordia-SR-332", "conditions": {"ambientTemperature": 25.0}}, True),
    ({"mtbf": 200000, "mtbfIsMinimum": True, "standard": "MIL-HDBK-217F"}, True),
    ({"standard": "MIL-HDBK-217F"}, False),
    ({"mtbf": 0}, False),
    ({"mtbf": 200000, "fit": 5000}, False),
    ({"mtbf": 200000, "conditions": {"loadFraction": 80}}, False),
    ({"mtbf": 200000, "conditions": {"notAKey": 1}}, False)])
def test_reliability_is_the_peas_type(coas_validator, blackbox_doc, reliability, ok):
    blackbox_doc["converter"]["datasheetInfo"]["reliability"] = reliability
    (assert_valid if ok else assert_invalid)(coas_validator, blackbox_doc)


@pytest.mark.parametrize("conditions, ok", [
    ({"ambientTemperature": 40, "loadFraction": 1, "confidence": 0.9}, True),
    ({"loadFraction": 80}, False), ({"confidence": 90}, False), ({"notAKey": 1}, False)])
def test_required_reliability_conditions_are_the_peas_type(coas_validator, blackbox_doc, conditions, ok):
    blackbox_doc["inputs"]["designRequirements"]["reliability"]["conditions"] = conditions
    (assert_valid if ok else assert_invalid)(coas_validator, blackbox_doc)
