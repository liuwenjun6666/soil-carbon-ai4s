import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("analyze", ROOT / "scripts" / "analyze.py")
analyze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyze)


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "data" / "papers.json").read_text(encoding="utf-8"))
        cls.analysis = analyze.build_analysis(cls.data)

    def test_library_has_22_unique_doi_records(self):
        papers = self.data["papers"]
        self.assertEqual(len(papers), 22)
        self.assertEqual(len({paper["doi"].casefold() for paper in papers}), 22)
        self.assertTrue(all(paper["doi"].startswith("10.") for paper in papers))

    def test_all_four_requested_themes_are_present(self):
        paper_themes = {theme for paper in self.data["papers"] for theme in paper["themes"]}
        self.assertEqual(paper_themes, {"pore", "cue", "fixation", "stabilization"})
        counts = {item["key"]: item["count"] for item in self.analysis["themes"]}
        self.assertTrue(all(counts[key] > 0 for key in counts))

    def test_crosswalk_diagonal_matches_theme_totals(self):
        theme_counts = {item["key"]: item["count"] for item in self.analysis["themes"]}
        for key, count in theme_counts.items():
            self.assertEqual(self.analysis["cross_theme"][key][key], count)

    def test_period_totals_equal_library_size(self):
        self.assertEqual(sum(period["total"] for period in self.analysis["periods"]), 22)

    def test_evidence_labels_are_complete(self):
        self.assertEqual(
            {item["key"] for item in self.analysis["evidence_types"]},
            {"review_theory", "experiment", "model_synthesis"},
        )


if __name__ == "__main__":
    unittest.main()
