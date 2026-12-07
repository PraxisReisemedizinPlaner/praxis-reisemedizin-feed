import copy
from datetime import date
from test_fixture_dates import catalogue_date
import json
from pathlib import Path
import unittest
from export_public_v16 import build_public
from export_public_regions_v2 import build_public_regions
from validate_route_requirements import validate_all
from build_country_review_preview import render
HERE=Path(__file__).resolve().parent
CODES=("NA","BW","MU","SC")
class SixthCountryBatchTests(unittest.TestCase):
    def setUp(self):
        read=lambda f:json.loads((HERE/f).read_text(encoding="utf-8"))
        self.c=read("country_profiles_draft_v16.json")
        self.g=read("region_profiles_draft_v1.json")
        self.s=read("region_source_packages_v2.json")
    def test_approved_batch_and_review_preview(self):
        out=build_public(self.c,catalogue_date())
        self.assertEqual(out["coverageCount"],250)
        self.assertEqual(out["approvedCount"],250)
        for code in CODES:
            self.assertIn(code,out["countries"])
            self.assertEqual(self.c["countries"][code]["medicalReview"]["reviewedAt"],"2026-11-18")
        review_codes = ("AD", "MC", "SM", "LI")
        preview = render(self.c, codes=review_codes)
        self.assertEqual(preview.count("<article id="), len(review_codes))
        for code in review_codes:
            self.assertFalse(self.c["countries"][code]["routeAssessment"]["regionalSelectionRequired"])
            self.assertIn("<article id='" + code + "'>", preview)
            self.assertIn(code,out["countries"])
            self.assertTrue(self.c["countries"][code]["publicationAllowed"])
            self.assertEqual(out["countries"][code]["medicalReviewDate"], "2026-11-22")
        self.assertIn("FSME bei Zeckenexposition", self.c["countries"]["LI"]["vaccineAssessment"]["riskBased"])
        self.assertIn("2.000 m", preview)
        self.assertEqual(preview.count("class='badge'>Freigegeben"), len(review_codes))
        island_codes = ("CC", "NF", "TK", "PN")
        island_preview = render(self.c, codes=island_codes)
        for code in island_codes:
            self.assertIn("<article id='" + code + "'>", island_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Deutsche Botschaft Wellington", island_preview)
        self.assertIn("Die RKI-Ländertabelle führt keine Pflicht auf", island_preview)
        self.assertIn("Galápagos-Inseln", island_preview)
        self.assertTrue({"AX", "HK", "MO", "CX"}.issubset(out["countries"]))
        gulf_codes = ("BH", "QA", "KW", "SA")
        gulf_preview = render(self.c, codes=gulf_codes)
        for code in gulf_codes:
            self.assertIn("<article id='" + code + "'>", gulf_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Hadsch und Umrah", gulf_preview)
        med_codes = ("DZ", "LY", "LB", "IL")
        med_preview = render(self.c, codes=med_codes)
        for code in med_codes:
            self.assertIn("<article id='" + code + "'>", med_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("13.11.2026", med_preview)
        south_codes = ("LS", "SZ", "ZW", "ZM")
        south_preview = render(self.c, codes=south_codes)
        for code in south_codes:
            self.assertIn("<article id='" + code + "'>", south_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Victoriafälle", south_preview)
        self.assertIn("Lubombo", south_preview)
        self.assertTrue(self.c["countries"]["SA"]["routeAssessment"]["regionalSelectionRequired"])
        west_codes = ("GH", "GM", "GN", "SL")
        west_preview = render(self.c, codes=west_codes)
        for code in west_codes:
            self.assertIn("<article id='" + code + "'>", west_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("internationalen Flughafen Conakry", west_preview)
        later_west_codes = ("GW", "LR", "TG", "BJ")
        later_west_preview = render(self.c, codes=later_west_codes)
        for code in later_west_codes:
            self.assertIn("<article id='" + code + "'>", later_west_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Cotonou", later_west_preview)
        central_codes = ("CI", "GA", "GQ", "CG")
        central_preview = render(self.c, codes=central_codes)
        for code in central_codes:
            self.assertIn("<article id='" + code + "'>", central_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Brazzaville", central_preview)
        belt_codes = ("BF", "NG", "CM", "CF")
        belt_preview = render(self.c, codes=belt_codes)
        for code in belt_codes:
            self.assertIn("<article id='" + code + "'>", belt_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("e-Yellow Card", belt_preview)
        east_codes = ("UG", "BI", "AO", "CD")
        east_preview = render(self.c, codes=east_codes)
        for code in east_codes:
            self.assertIn("<article id='" + code + "'>", east_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Kinshasa", east_preview)
        earlier_codes = ("MW", "RW", "MZ", "SS")
        earlier_preview = render(self.c, codes=earlier_codes)
        for code in earlier_codes:
            self.assertIn("<article id='" + code + "'>", earlier_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Mindestalter neun Monate", earlier_preview)
        komoren_preview = render(self.c, ("KM", "DJ", "SO", "ST"))
        for code in ("KM", "DJ", "SO", "ST"):
            self.assertIn("<article id='" + code + "'>", komoren_preview)
            self.assertIn(code, out["countries"])
        self.assertIn("Grande Comore", komoren_preview)
        self.assertIn("Anjouan", komoren_preview)
        europe_preview = render(self.c, ("XK", "VA", "UA", "BY"))
        for code in ("XK", "VA", "UA", "BY"):
            self.assertIn("<article id='" + code + "'>", europe_preview)
            self.assertIn(code, out["countries"])
        previous_preview = render(self.c, ("MV", "BN", "TL", "SR"))
        for code in ("MV", "BN", "TL", "SR"):
            self.assertIn("<article id='" + code + "'>", previous_preview)
            self.assertIn(code, out["countries"])
        previous_preview = render(self.c, ("CN", "TM", "RU", "SJ"))
        for code in ("CN", "TM", "RU", "SJ"):
            self.assertIn("<article id='" + code + "'>", previous_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("CV", "YT", "IQ", "KP"))
        for code in ("CV", "YT", "IQ", "KP"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("IR", "SY", "PS", "HT"))
        for code in ("IR", "SY", "PS", "HT"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("AF", "BD", "PK", "YE"))
        for code in ("AF", "BD", "PK", "YE"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("ET", "ER", "SD", "TD"))
        for code in ("ET", "ER", "SD", "TD"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("ML", "MR", "NE", "SN"))
        for code in ("ML", "MR", "NE", "SN"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("MM", "PG", "SB", "VU"))
        for code in ("MM", "PG", "SB", "VU"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        self.assertEqual(self.c["countries"]["SB"]["malariaAssessment"]["riskLevel"], "present")
        self.assertFalse(self.c["countries"]["SB"]["routeAssessment"]["regionalSelectionRequired"])
        released_preview = render(self.c, ("GF", "GY", "MG", "EH"))
        for code in ("GF", "GY", "MG", "EH"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        released_preview = render(self.c, ("AQ", "GS", "TF", "HM"))
        for code in ("AQ", "GS", "TF", "HM"):
            self.assertIn("<article id='" + code + "'>", released_preview)
            self.assertIn(code, out["countries"])
        final_preview = render(self.c)
        self.assertEqual(final_preview.count("class='badge'>Freigegeben"), 4)
        for code in ("DE", "BV", "IO", "UM"):
            self.assertIn("<article id='" + code + "'>", final_preview)
            self.assertIn(code, out["countries"])
        self.assertTrue(self.c["countries"]["KM"]["routeAssessment"]["regionalSelectionRequired"])
        bhutan_south = next(row for row in self.s["regions"] if row["id"] == "BT-SOUTH")
        self.assertEqual(bhutan_south["status"], "source_conflict")
        self.assertNotIn("preventionType", bhutan_south)
        rows=build_public_regions(self.g,self.c,self.s,date(2026,11,21))["regions"]
        approved_batch = {"CO", "EC", "BO", "VE", "PA", "GT", "HN", "SV", "NI", "BZ", "CU", "JM", "BS", "BB", "DM", "GD", "AG", "LC", "KN", "VC"}
        self.assertTrue(approved_batch.issubset(out["countries"]))
        by_id = {row["id"]: row for row in rows}
        self.assertEqual(by_id["CO-AMZ"]["malaria"]["riskLevel"], "high")
        self.assertEqual(by_id["EC-YASUNI"]["clinicalStatus"], "source_conflict")
        self.assertNotIn("malaria", by_id["EC-YASUNI"])
        self.assertEqual(by_id["BO-HIGH"]["malaria"]["riskLevel"], "none")
        self.assertEqual(by_id["VE-CITY"]["clinicalStatus"], "source_conflict")
        self.assertEqual(by_id["PA-ANCON"]["clinicalStatus"], "source_conflict")
        self.assertNotIn("malaria", by_id["PA-ANCON"])
        self.assertEqual(by_id["HN-EAST"]["clinicalStatus"], "source_based")
        self.assertEqual(by_id["NI-NORTH"]["malaria"]["preventionType"], "chemoprophylaxis_consider")
        self.assertEqual(by_id["NI-CORN"]["clinicalStatus"], "source_conflict")
        self.assertNotIn("malaria", by_id["NI-CORN"])
        for r in rows:
            if r["country"] in review_codes:
                self.assertNotIn("malaria",r)
                self.assertNotIn("sourceNotice",r)
    def test_routes_and_evidence_are_complete(self):
        self.assertEqual(validate_all(self.c,self.g,self.s),250)
        self.assertEqual(sum(r["country"] in CODES for r in self.g["regions"]),12)
        for code in ("NA","BW"):
            self.assertTrue(self.c["countries"][code]["routeAssessment"]["regionalSelectionRequired"])
        for code in ("MU","SC"):
            self.assertFalse(self.c["countries"][code]["routeAssessment"]["regionalSelectionRequired"])
            self.assertEqual(self.c["countries"][code]["malariaAssessment"]["riskLevel"],"none")
            self.assertIn("widersprüchliche" if code=="MU" else "Quellenabweichung",
                str(self.c["countries"][code]["vaccineAssessment"]["routeDependent"]))
        self.assertIn("Polio",self.c["countries"]["NA"]["vaccineAssessment"]["forAll"])
        self.assertIn("Antananarivo",str(self.c["countries"]["MU"]["missions"]))
        self.assertNotIn("Pretoria",str(self.c["countries"]["MU"]["missions"]))
        html=render(self.c,codes=CODES)
        for code in CODES:self.assertIn(self.c["countries"][code]["name"],html)
        self.assertIn("2026-11-18",html)
    def test_release_keeps_seasonal_conflicts_unclassified(self):
        self.assertEqual(build_public(self.c,catalogue_date())["approvedCount"],250)
        rows={r["id"]:r for r in build_public_regions(self.g,self.c,self.s,date(2026,11,21))["regions"]}
        for rid in ("NA-ETOSHA","NA-KUNENE","BW-OKAVANGO","BW-GABORONE"):
            self.assertEqual(rows[rid]["clinicalStatus"],"source_conflict")
            self.assertNotIn("malaria",rows[rid])
        self.assertEqual(rows["NA-ZAMBEZI"]["malaria"]["riskLevel"],"high")
        self.assertEqual(rows["NA-WINDHOEK"]["malaria"]["riskLevel"],"none")
        self.assertIn("Juni",rows["NA-ETOSHA"]["sourceNotice"])
if __name__=="__main__":unittest.main()
