#!/usr/bin/env python3
"""Safety regression tests for medically reviewed V16 public feed."""
import copy
from datetime import date
from test_fixture_dates import catalogue_date
import json
from pathlib import Path
import unittest

from export_public_v16 import build_public

HERE = Path(__file__).resolve().parent
TODAY = catalogue_date()
APPROVED = {"MA", "AT", "TH", "ID", "EG", "TR", "TZ", "KE", "VN", "IN", "ES", "IT", "GR", "PT", "LK", "NP", "MY", "PH", "KH", "LA", "ZA", "BR", "MX", "CR", "DO", "PE", "NA", "BW", "MU", "SC", "JP", "KR", "TW", "SG", "TN", "JO", "OM", "AE", "AU", "NZ", "CA", "US", "HR", "SI", "CH", "CZ", "FR", "SE", "NO", "FI", "DK", "PL", "EE", "LV", "LT", "SK", "HU", "RO", "GB", "IE", "NL", "BE", "AL", "ME", "RS", "BA", "BG", "MK", "MD", "CY", "MT", "IS", "LU", "GE", "AM", "AZ", "UZ", "KZ", "KG", "TJ", "MN", "BT", "AR", "CL", "UY", "PY", "CO", "EC", "BO", "VE", "PA", "GT", "HN", "SV", "NI", "BZ", "CU", "JM", "BS", "BB", "DM", "GD", "AG", "LC", "KN", "VC", "AD", "MC", "SM", "LI", "FJ", "WS", "TO", "TV", "CK", "NU", "NR", "KI", "MH", "FM", "PW", "GU", "MP", "AS", "PF", "NC", "WF", "GP", "MQ", "RE", "MF", "BL", "PM", "BM", "AI", "VG", "KY", "TC", "MS", "SX", "AW", "CW", "PR", "VI", "TT", "FK", "BQ", "SH", "GG", "JE", "IM", "GI", "GL", "FO", "AX", "HK", "MO", "CX", "CC", "NF", "TK", "PN", "BH", "QA", "KW", "SA", "DZ", "LY", "LB", "IL", "LS", "SZ", "ZW", "ZM", "GH", "GM", "GN", "SL", "GW", "LR", "TG", "BJ", "CI", "GA", "GQ", "CG", "BF", "NG", "CM", "CF", "UG", "BI", "AO", "CD", "MW", "RW", "MZ", "SS", "KM", "DJ", "SO", "ST", "XK", "VA", "UA", "BY", "MV", "BN", "TL", "SR", "CN", "TM", "RU", "SJ", "CV", "YT", "IQ", "KP", "IR", "SY", "PS", "HT", "AF", "BD", "PK", "YE", "ET", "ER", "SD", "TD", "ML", "MR", "NE", "SN", "MM", "PG", "SB", "VU", "GF", "GY", "MG", "EH", "AQ", "GS", "TF", "HM", "DE", "BV", "IO", "UM"}

class PublishingSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.draft = json.loads((HERE / "country_profiles_draft_v16.json")
                               .read_text(encoding="utf-8"))

    def test_only_reviewed_countries_are_exported(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        self.assertEqual(out["coverageCount"], 250)
        self.assertEqual(out["approvedCount"], 250)
        self.assertEqual(set(out["countries"]), APPROVED)
        self.assertEqual(set(out["coverage"]), APPROVED)
        self.assertTrue(all(out["coverage"][code]["status"] == "verified"
                            for code in APPROVED))
        rendered = json.dumps(out, ensure_ascii=False)
        self.assertNotIn("legacySnapshot", rendered)
        self.assertNotIn("previousRiskBased", rendered)
        self.assertNotIn("reviewer", rendered.lower())

    def test_austria_has_no_blanket_hepatitis_b_recommendation(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        vaccinations = json.dumps(out["countries"]["AT"]["vaccinations"],
                                  ensure_ascii=False).lower()
        self.assertNotIn("hepatitis b", vaccinations)
        self.assertIn("fsm", vaccinations)
        self.assertIn("stiko", vaccinations)

    def test_marocco_has_indicated_hbv_only(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        at_risk = out["countries"]["MA"]["vaccinations"]["riskBased"]
        self.assertTrue(any("Hepatitis B bei individueller Indikation" in v
                            for v in at_risk))

    def test_pending_country_cannot_be_published_by_flag_alone(self):
        data = copy.deepcopy(self.draft)
        data["countries"]["TZ"]["medicalReview"]["status"] = "pending"
        data["countries"]["TZ"]["publicationAllowed"] = True
        with self.assertRaises(ValueError):
            build_public(data, TODAY)

    def test_unapproved_country_not_leaked_if_notes_added(self):
        data = copy.deepcopy(self.draft)
        data["countries"]["TZ"]["medicalReview"]["status"] = "pending"
        data["countries"]["TZ"]["publicationAllowed"] = False
        data["countries"]["TZ"]["vaccineAssessment"]["forAll"] = [
            "TEST – not reviewed"]
        out = build_public(data, TODAY)
        self.assertNotIn("TEST – not reviewed", json.dumps(out))
        self.assertEqual(set(out["countries"]), APPROVED - {"TZ"})

    def test_expired_approval_is_omitted(self):
        data = copy.deepcopy(self.draft)
        data["countries"]["MA"]["medicalReview"]["reviewedAt"] = "2026-10-11"
        data["countries"]["MA"]["medicalReview"]["nextReviewDate"] = "2026-11-10"
        out = build_public(data, TODAY)
        self.assertEqual(set(out["countries"]), APPROVED - {"MA"})
        self.assertEqual(out["coverage"]["MA"]["status"],
                         "medical_review_required")


    def test_newly_approved_four_countries_exported(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        for code in ("TH", "ID", "EG", "TR", "FR", "SE", "NO", "FI", "DK", "PL", "EE", "LV"):
            with self.subTest(code=code):
                p = self.draft["countries"][code]
                self.assertTrue(p["publicationAllowed"])
                self.assertEqual(p["medicalReview"]["status"], "approved")
                self.assertEqual(p["medicalReview"]["reviewer"], "Dr. med. Sebastian Münster")
                self.assertEqual(p["vaccineAssessment"]["status"], "approved")
                self.assertEqual(p["malariaAssessment"]["status"], "approved")
                self.assertEqual(p["missions"]["status"], "approved")
                self.assertIn(code, out["countries"])
                self.assertEqual(out["coverage"][code]["status"], "verified")
                self.assertTrue(out["countries"][code]["missions"])

    def test_remaining_pending_drafts_cannot_be_released_by_flag_only(self):
        for code in ("ES", "IT", "GR", "PT"):
            with self.subTest(code=code):
                data = copy.deepcopy(self.draft)
                data["countries"][code]["medicalReview"]["status"] = "pending"
                data["countries"][code]["publicationAllowed"] = True
                with self.assertRaises(ValueError):
                    build_public(data, TODAY)

    def test_thailand_indonesia_require_regional_malaria_assessment(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        for code in ("TH", "ID"):
            with self.subTest(code=code):
                p = out["countries"][code]["malaria"]
                self.assertEqual(p["preventionType"], "regional_assessment_required")
                self.assertEqual(p["riskLevel"], "regional")
                self.assertTrue(p["regions"])
                self.assertIsNone(p["medicationName"])
                self.assertIn("ärztlich", p["clinicalRecommendation"])

    def test_egypt_no_malaria_prophylaxis_turkey_uncertain(self):
        out = build_public(copy.deepcopy(self.draft), TODAY)
        self.assertEqual(out["countries"]["EG"]["malaria"]["riskLevel"], "none")
        self.assertEqual(out["countries"]["EG"]["malaria"]["preventionType"], "none")
        self.assertEqual(out["countries"]["TR"]["malaria"]["riskLevel"], "uncertain")
        self.assertEqual(out["countries"]["TR"]["malaria"]["preventionType"], "regional_assessment_required")

    def test_all_approved_source_urls_are_external_links_only(self):
        for code in APPROVED:
            with self.subTest(code=code):
                sources = self.draft["countries"][code]["medicalReview"]["approvedSources"]
                self.assertTrue(sources)
                self.assertTrue(all(s["reuseRightsChecked"] for s in sources))
                self.assertTrue(all(s["use"] == "external_link_only" for s in sources))

    def test_dtg_structured_reuse_blocked(self):
        data = copy.deepcopy(self.draft)
        links = data["countries"]["MA"]["malariaAssessment"]["sourceLinks"]
        dtg = next(s for s in links if "dtg.org" in s["url"])
        dtg["use"] = "structured_import"
        with self.assertRaises(ValueError):
            build_public(data, TODAY)

    def test_future_source_date_blocks_publication(self):
        from datetime import timedelta
        data = copy.deepcopy(self.draft)
        data["countries"]["MA"]["medicalReview"]["approvedSources"][0]["checkedAt"] = (TODAY + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            build_public(data, TODAY)

    def test_missing_rights_review_blocks_publication(self):
        data = copy.deepcopy(self.draft)
        sources = data["countries"]["MA"]["medicalReview"]["approvedSources"]
        sources[0]["reuseRightsChecked"] = False
        with self.assertRaises(ValueError):
            build_public(data, TODAY)

    def test_missing_clinical_section_approval_blocks_publication(self):
        data = copy.deepcopy(self.draft)
        data["countries"]["AT"]["missions"]["status"] = "needs_verification"
        with self.assertRaises(ValueError):
            build_public(data, TODAY)

    def test_missing_reviewer_blocks_publication(self):
        data = copy.deepcopy(self.draft)
        data["countries"]["MA"]["medicalReview"]["reviewer"] = None
        with self.assertRaises(ValueError):
            build_public(data, TODAY)


if __name__ == "__main__":
    unittest.main()
