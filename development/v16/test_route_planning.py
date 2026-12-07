import copy
from datetime import date
from test_fixture_dates import catalogue_date
import json
from pathlib import Path
import unittest
from export_public_v16 import build_public
from export_public_regions_v2 import build_public_regions
from validate_route_requirements import validate_all
from route_planning import validate_route_assessment
from build_country_review_preview import render
HERE=Path(__file__).resolve().parent
class RoutePlanningTests(unittest.TestCase):
    def setUp(self):
        read=lambda n:json.loads((HERE/n).read_text(encoding="utf-8"))
        self.c=read("country_profiles_draft_v16.json")
        self.g=read("region_profiles_draft_v1.json")
        self.s=read("region_source_packages_v2.json")
    def regions(self,c=None):
        return build_public_regions(self.g,c or self.c,self.s,catalogue_date())
    def test_all_countries_have_explicit_route_decision(self):
        self.assertEqual(validate_all(self.c,self.g,self.s),250)
        for code in ("TH","ID","IN","TZ","KE","VN","GR","PT","IT"):
            self.assertTrue(self.c["countries"][code]["routeAssessment"]["regionalSelectionRequired"])
    def test_india_has_thirteen_actual_route_options(self):
        rows={r["id"]:r for r in self.regions()["regions"] if r["country"]=="IN"}
        self.assertEqual(len(rows),13)
        self.assertEqual(rows["IN-GEEDAM"]["malaria"]["riskLevel"],"high")
        self.assertEqual(rows["IN-DELHI"]["clinicalStatus"],"source_conflict")
        self.assertNotIn("malaria",rows["IN-DELHI"])
        self.assertEqual(rows["IN-HIMALAYA"]["clinicalStatus"],"route_required")
        self.assertNotIn("malaria",rows["IN-HIMALAYA"])
    def test_other_active_regional_countries_have_options(self):
        rows={r["id"]:r for r in self.regions()["regions"]}
        self.assertEqual(rows["TZ-ZANZIBAR"]["malaria"]["riskLevel"],"high")
        self.assertEqual(rows["KE-NAIROBI-CENTRE"]["malaria"]["riskLevel"],"low")
        self.assertEqual(rows["KE-MOMBASA"]["malaria"]["riskLevel"],"high")
        self.assertEqual(rows["VN-HANOI"]["malaria"]["riskLevel"],"none")
    def test_future_country_without_regional_decision_is_blocked(self):
        del self.c["countries"]["IN"]["routeAssessment"]
        with self.assertRaises(ValueError): build_public(self.c,catalogue_date())
    def test_required_country_without_regions_is_blocked(self):
        self.c["countries"]["IN"]["routeAssessment"]["regionIds"]=[]
        with self.assertRaises(ValueError): validate_all(self.c,self.g,self.s)
    def test_missing_catalogue_or_source_is_blocked(self):
        self.g["regions"]=[r for r in self.g["regions"] if r["id"]!="IN-GEEDAM"]
        with self.assertRaises(ValueError): validate_all(self.c,self.g,self.s)
    def test_regional_malaria_cannot_claim_no_route_requirement(self):
        self.c["countries"]["IN"]["routeAssessment"]["regionalSelectionRequired"]=False
        with self.assertRaises(ValueError):validate_all(self.c,self.g,self.s)
    def test_unapproved_new_countries_and_regional_advice_not_published(self):
        for code in ("ES","IT","GR","PT"):
            self.c["countries"][code]["publicationAllowed"]=False
            self.c["countries"][code]["medicalReview"]["status"]="pending"
        out=build_public(self.c,catalogue_date())
        self.assertEqual(out["approvedCount"],246)
        for code in ("ES","IT","GR","PT"):
            self.assertNotIn(code,out["countries"])
        for row in self.regions()["regions"]:
            if row["country"] in ("GR","PT","IT"):
                self.assertNotIn("malaria",row)
                self.assertNotIn("sourceNotice",row)
    def test_four_european_packages_are_medically_approved(self):
        out=build_public(self.c,catalogue_date())
        self.assertEqual(out["approvedCount"],250)
        for code in ("ES","IT","GR","PT"):
            self.assertIn(code,out["countries"])
            self.assertEqual(self.c["countries"][code]["medicalReview"]["reviewer"],"Dr. med. Sebastian Münster")
        rows={r["id"]:r for r in self.regions()["regions"]}
        self.assertIn("sourceNotice",rows["IT-ROME"])
        self.assertIn("malaria",rows["PT-MADEIRA"])
    def test_stiko_source_distinguished_from_aa(self):
        for code in ("ES","PT","GR","IT"):
            p=self.c["countries"][code]
            self.assertNotIn("Hepatitis A",p["vaccineAssessment"]["forAll"])
            self.assertEqual(p["sourceReview"]["vaccinationBasis"]["authority"],"STIKO")
            self.assertIn("Auswärtige Amt",str(p["sourceReview"]["detailedRouteEvidence"]))
        self.assertTrue(any("Hepatitis B" in x for x in self.c["countries"]["ES"]["vaccineAssessment"]["riskBased"]))
        self.assertTrue(any("FSME" in x for x in self.c["countries"]["IT"]["vaccineAssessment"]["riskBased"]))
    def test_italian_outbreak_snapshot_expires_and_never_assigns_malaria_risk(self):
        p=self.c["countries"]["IT"]
        p["medicalReview"]={"status":"approved","reviewer":"TEST ONLY",
            "reviewedAt":"2026-11-15","nextReviewDate":"2027-01-15",
            "approvedSources":p["sourceReview"]["proposedSources"]}
        p["publicationAllowed"]=True
        for field in ("vaccineAssessment","malariaAssessment","missions"):
            p[field]["status"]="approved"
        rows={r["id"]:r for r in self.regions()["regions"]}
        self.assertEqual(len([r for r in rows.values() if r["country"]=="IT"]),8)
        self.assertIn("geschlossen",rows["IT-ROME"]["sourceNotice"])
        self.assertIn("ab 12 Jahren",str(p["sourceReview"]["detailedRouteEvidence"]))
        self.assertNotIn("malaria",rows["IT-ROME"])
        from datetime import timedelta
        # Expire only the tested source; keep the parent country approval valid.
        stale_sources=copy.deepcopy(self.s)
        rome_source=next(r for r in stale_sources["regions"] if r["id"]=="IT-ROME")
        rome_source["nextSourceCheckDate"]=(catalogue_date()-timedelta(days=1)).isoformat()
        stale=build_public_regions(self.g,self.c,stale_sources,catalogue_date())
        rome=next(r for r in stale["regions"] if r["id"]=="IT-ROME")
        self.assertNotIn("sourceNotice",rome)
        self.assertEqual(rome["clinicalStatus"],"source_unavailable")
        preview=render(self.c,codes=("ES","IT","GR","PT"))
        self.assertIn("Friaul-Julisch",preview)
        self.assertEqual(p["sourceReview"]["regionalReviewUntil"],next(r["nextSourceCheckDate"] for r in self.s["regions"] if r["id"]=="IT-ROME"))
    def test_four_country_package_ready_for_single_medical_decision(self):
        c=copy.deepcopy(self.c)
        for code in ("ES","IT","GR","PT"):
            p=c["countries"][code]
            p["medicalReview"]={"status":"approved","reviewer":"TEST ONLY",
                "reviewedAt":"2026-11-15","nextReviewDate":"2027-01-15",
                "approvedSources":p["sourceReview"]["proposedSources"]}
            p["publicationAllowed"]=True
            for field in ("vaccineAssessment","malariaAssessment","missions"):
                p[field]["status"]="approved"
        self.assertEqual(build_public(c,catalogue_date())["approvedCount"],250)
        rows={r["id"]:r for r in self.regions(c)["regions"]}
        self.assertIn("Dengue",rows["PT-MADEIRA"]["malaria"]["clinicalRecommendation"])
        self.assertIn("Dengue",c["countries"]["PT"]["vaccineAssessment"]["routeDependent"][0])
        self.assertEqual(c["countries"]["IT"]["vaccineAssessment"]["forAll"],[])
        html=render(self.c,codes=("ES","IT","GR","PT"))
        for name in ("Spanien","Italien","Griechenland","Portugal"): self.assertIn(name,html)
    def test_reviewed_national_health_sources_remain_publishable(self):
        rows={r["id"]:r for r in self.regions()["regions"]}
        for rid in ("CH-TI","CR-NORTHWEST","CR-OTHER"):
            self.assertEqual(rows[rid]["clinicalStatus"],"route_required",rid)
            self.assertIn("außerhalb des Nordwestens" if rid=="CR-OTHER" else "Chikungunya",rows[rid]["sourceNotice"])
            self.assertNotIn("malaria",rows[rid])
        from export_public_regions_v2 import source_url
        self.assertTrue(source_url("https://www.bag.admin.ch/de/chikungunya-fieber"))
        self.assertTrue(source_url("https://www.ministeriodesalud.go.cr/"))
        self.assertFalse(source_url("https://www.bag.admin.ch.example.com/"))
        self.assertFalse(source_url("https://dtg.org/"))
if __name__=="__main__":unittest.main()
