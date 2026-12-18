import importlib.util
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "soil-carbon-academic-translator" / "scripts" / "audit_translation.py"
SPEC = importlib.util.spec_from_file_location("audit_translation", MODULE_PATH)
audit_translation = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit_translation
SPEC.loader.exec_module(audit_translation)


def codes(source: str, target: str) -> set[str]:
    return {finding.code for finding in audit_translation.audit(source, target)}


class AuditTranslationTests(unittest.TestCase):
    def test_faithful_cue_translation_has_no_high_findings(self):
        source = (
            "Warming increased respiration, while microbial carbon-use efficiency remained "
            "stable (Fig. 2; Smith et al., 2020)."
        )
        target = "增温使呼吸增加，而微生物碳利用效率保持稳定（图 2；Smith et al., 2020）。"
        findings = audit_translation.audit(source, target)
        self.assertFalse(
            [item for item in findings if item.severity in {"critical", "high"}],
            findings,
        )

    def test_cue_mistranslated_as_fixation_is_critical(self):
        source = "Microbial carbon use efficiency was associated with carbon storage."
        target = "微生物固碳促进了碳储存。"
        found = codes(source, target)
        self.assertIn("cue_not_rendered", found)
        self.assertIn("cue_to_fixation_or_sequestration", found)
        self.assertIn("association_upgraded", found)

    def test_missing_number_and_unit_are_reported(self):
        source = "Pores of 30–150 µm occurred in 12 samples (p < 0.05)."
        target = "12 个样品中观察到孔隙分布（P < 0.05）。"
        findings = audit_translation.audit(source, target)
        missing_codes = {item.code for item in findings}
        self.assertIn("number_missing", missing_codes)
        self.assertIn("unit_missing", missing_codes)

    def test_diameter_cannot_become_radius(self):
        source = "The mean pore diameter was 45 µm."
        target = "平均孔隙半径为 45 µm。"
        found = codes(source, target)
        self.assertIn("diameter_to_radius", found)

    def test_consistency_cannot_become_proof(self):
        source = "This pattern is consistent with physical protection."
        target = "该模式证明了物理保护机制。"
        found = codes(source, target)
        self.assertIn("consistency_upgraded", found)

    def test_trend_cannot_become_significant_increase(self):
        source = "Respiration tended to increase with temperature."
        target = "呼吸随温度显著增加。"
        found = codes(source, target)
        self.assertIn("trend_upgraded_to_significance", found)


if __name__ == "__main__":
    unittest.main()
