import unittest

from idiot.quenting import (
    DesignRule,
    DesignRuleDeck,
    PDKManifest,
    TechnologyLayer,
    validate_design_rule_deck,
)


def _pdk():
    return PDKManifest(
        "demo-pdk", "rev-1", "um",
        (
            TechnologyLayer("M1", 10, 0, "metal"),
            TechnologyLayer("M2", 12, 0, "metal"),
            TechnologyLayer("V1", 11, 0, "via"),
        ),
        "synthetic fixture: pdk/demo-pdk/rev-1",
    )


def _rules():
    return (
        DesignRule(
            "M1.MIN_WIDTH", "min_width", 0.2, "um", "layer", ("M1",),
            source_reference="rules.yaml#M1.MIN_WIDTH",
        ),
        DesignRule(
            "M1_M2.MIN_SPACE", "min_spacing", 0.3, "um", "layer_pair",
            ("M1", "M2"), severity="error",
            source_reference="rules.yaml#M1_M2.MIN_SPACE",
        ),
        DesignRule(
            "DIE.AREA", "max_area", 10000, "um^2", "global",
            source_reference="rules.yaml#DIE.AREA",
        ),
    )


def _deck(pdk=None, rules=None):
    pdk = pdk or _pdk()
    return DesignRuleDeck(
        "demo-rule-deck", "deck-rev-1", pdk.pdk_id, pdk.revision,
        pdk.digest(), "synthetic rule deck fixture: rules.yaml",
        tuple(_rules() if rules is None else rules),
    )


class DesignRuleMetadataTests(unittest.TestCase):
    def test_valid_rule_deck_binds_to_exact_pdk_manifest(self):
        pdk = _pdk()
        deck = _deck(pdk)
        report = validate_design_rule_deck(deck, pdk)
        self.assertTrue(report.passed)
        self.assertEqual(report.rule_count, 3)
        self.assertEqual(report.pdk_manifest_digest, pdk.digest())
        self.assertTrue(any("No geometry is evaluated" in item
                            for item in report.warnings))

    def test_strict_schema_roundtrip_and_digest_are_stable(self):
        deck = _deck()
        restored = DesignRuleDeck.from_dict(deck.as_dict())
        self.assertEqual(restored.canonical_json(), deck.canonical_json())
        self.assertEqual(restored.digest(), deck.digest())
        self.assertEqual(len(deck.digest()), 64)

    def test_rule_order_does_not_change_deck_identity(self):
        deck = _deck()
        reversed_deck = _deck(rules=tuple(reversed(deck.rules)))
        self.assertEqual(deck.canonical_json(), reversed_deck.canonical_json())
        self.assertEqual(deck.digest(), reversed_deck.digest())

    def test_duplicate_rule_ids_and_unknown_pdk_layers_fail_validation(self):
        pdk = _pdk()
        rules = (
            DesignRule("DUP", "min_width", 0.2, "um", "layer", ("M1",),
                       source_reference="source#one"),
            DesignRule("DUP", "min_spacing", 0.3, "um", "layer", ("MISSING",),
                       source_reference="source#two"),
        )
        report = validate_design_rule_deck(_deck(pdk, rules), pdk)
        self.assertFalse(report.passed)
        codes = {item.code for item in report.errors}
        self.assertIn("duplicate_rule_id", codes)
        self.assertIn("unknown_layer", codes)

    def test_manifest_digest_and_identity_mismatch_fail_validation(self):
        pdk = _pdk()
        other = PDKManifest(
            "other-pdk", "rev-2", "um",
            (TechnologyLayer("M1", 10, 0, "metal"),),
            "other synthetic source",
        )
        report = validate_design_rule_deck(_deck(pdk), other)
        self.assertFalse(report.passed)
        self.assertIn("pdk_digest_mismatch",
                      {item.code for item in report.errors})

    def test_missing_pdk_manifest_is_explicitly_a_warning(self):
        report = validate_design_rule_deck(_deck())
        self.assertTrue(report.passed)
        self.assertTrue(any("cannot be cross-checked" in item
                            for item in report.warnings))

    def test_empty_rule_deck_fails_validation(self):
        report = validate_design_rule_deck(_deck(rules=()))
        self.assertFalse(report.passed)
        self.assertIn("empty_rule_deck", {item.code for item in report.errors})

    def test_invalid_rule_units_scope_severity_values_and_provenance_fail(self):
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", 0, "um", "layer", ("M1",),
                       source_reference="source#r")
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", float("inf"), "um", "layer", ("M1",),
                       source_reference="source#r")
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", 0.2, "", "layer", ("M1",),
                       source_reference="source#r")
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", 0.2, "um", "unknown", (),
                       source_reference="source#r")
        with self.assertRaises(TypeError):
            DesignRule("R", "min_width", 0.2, "um", "layer_pair", "M1",
                       source_reference="source#r")
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", 0.2, "um", "layer", ("M1",),
                       severity="critical", source_reference="source#r")
        with self.assertRaises(ValueError):
            DesignRule("R", "min_width", 0.2, "um", "layer", ("M1",),
                       source_reference="")
        with self.assertRaises(ValueError):
            DesignRuleDeck("deck", "r1", "pdk", "r1", "not-a-digest",
                           "source", ())

    def test_strict_deck_schema_rejects_missing_and_unknown_fields(self):
        payload = _deck().as_dict()
        altered = dict(payload)
        altered["unexpected"] = True
        with self.assertRaises(ValueError):
            DesignRuleDeck.from_dict(altered)
        altered = dict(payload)
        altered["rules"] = [dict(payload["rules"][0], unexpected=True)]
        with self.assertRaises(ValueError):
            DesignRuleDeck.from_dict(altered)
        with self.assertRaises(ValueError):
            DesignRuleDeck.from_dict({"deck_id": "incomplete"})


if __name__ == "__main__":
    unittest.main()
