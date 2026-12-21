#!/usr/bin/env python3
"""Browser smoke tests for V24 geo-autocomplete and regional clinical gating."""
import json
import re
from datetime import datetime, timezone
from test_fixture_dates import catalogue_date
from pathlib import Path
# Playwright is imported only for the separately installed browser smoke step.

from export_public_regions_v2 import build_public_regions
from export_public_v16 import build_public as build_countries

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
REGION=json.loads((HERE/"region_profiles_draft_v1.json").read_text(encoding="utf-8"))
COUNTRIES=json.loads((HERE/"country_profiles_draft_v16.json").read_text(encoding="utf-8"))
PACKAGES=json.loads((HERE/"region_source_packages_v2.json").read_text(encoding="utf-8"))
snapshot_date = catalogue_date()
regions=build_public_regions(REGION,COUNTRIES,PACKAGES,snapshot_date)
countries=build_countries(COUNTRIES,snapshot_date)
assert regions["sourceBasedCount"] > 0
assert countries["approvedCount"] == 250

def intercept(route):
    url=route.request.url
    if "/region_directory_public_v2.json" in url:
        route.fulfill(status=200,content_type="application/json",
            headers={"access-control-allow-origin":"*"},body=json.dumps(regions,ensure_ascii=False))
    elif "/country_profiles_public_v16.json" in url:
        route.fulfill(status=200,content_type="application/json",
            headers={"access-control-allow-origin":"*"},body=json.dumps(countries,ensure_ascii=False))
    elif "/public_international_alerts.json" in url:
        route.fulfill(status=200,content_type="application/json",
            headers={"access-control-allow-origin":"*"},body=json.dumps({
                "schemaVersion": 1, "fetchedAt": datetime.now(timezone.utc).date().isoformat(), "alerts": []
            }))
    else:
        route.continue_()

def selected_country(page,name):
    box=page.locator("#rm-country")
    box.fill(name)
    first=page.locator("#rm-suggest .rm-choice").first
    first.wait_for(timeout=10000)
    first.click()

def smoke(browser,device,stripped=False):
    ctx=browser.new_context(viewport={"width":375 if device=="mobile" else 1140,"height":840})
    ctx.route("**/*", intercept)
    ctx.add_init_script("window.print = () => {};")
    page=ctx.new_page()
    errors=[]
    page.on("pageerror",lambda error: errors.append(str(error)))
    source_path=ROOT/"website/ReiseCheck_Jimdo_V24.html"
    if stripped:
        stripped_html=re.sub(r"<style>.*?</style>","",source_path.read_text(encoding="utf-8"),count=1,flags=re.S)
        page.route("**/ReiseCheck_Jimdo_V24.html",lambda route: route.fulfill(status=200,content_type="text/html",body=stripped_html))
    page.goto(source_path.as_uri(),wait_until="domcontentloaded")
    page.wait_for_function("() => document.querySelector('#rm-region-feedback')?.textContent?.includes('Mehrfachauswahl')",timeout=15000)
    booking_url = "https://www.praxis-dr-muenster.de/kontakt/"
    consultation = page.locator(".rm-top #rm-consultation")
    assert consultation.is_visible()
    assert "staatlich zugelassene Gelbfieberimpfstelle" in consultation.inner_text()
    assert "Selbstzahlerleistung" in consultation.inner_text()
    assert "Online-Rezeption unten rechts" in consultation.inner_text()
    assert consultation.get_by_role("link").count() == 0
    box = page.locator("#rm-country")
    for island in ("Bonaire", "Sint Eustatius", "Saba"):
        box.fill(island)
        assert page.locator("#rm-suggest .rm-choice").filter(has_text="Karibische Niederlande").is_visible()
    selected_country(page,"Thailand")
    footer = page.locator("#rm-all-sources")
    assert footer.get_attribute("open") is None
    assert page.locator(".rm-source-legal").get_by_role("link",name="Impressum").is_visible()
    assert page.locator(".rm-source-legal").get_by_role("link",name="Datenschutz").is_visible()
    footer.locator(":scope > summary").click()
    page.wait_for_function("() => document.querySelector('#rm-intl-source-status').textContent.includes('· CDC-Feed:')")
    country_sources = page.locator("#rm-destination-source-links .rm-source-country")
    country_sources.get_by_role("link",name="Auswärtiges Amt").first.wait_for()
    assert country_sources.get_by_role("link",name=re.compile("RKI")).count() >= 1
    assert page.locator("#rm-countries-data-note").count() == 0
    assert not page.locator("#rm-liveinfo").is_visible()
    originals = footer.locator(".rm-source-group").first
    assert not originals.get_by_role("link",name="KV Nordrhein",exact=False).is_visible()
    originals.locator("summary").click()
    assert originals.get_by_role("link",name="KV Nordrhein",exact=False).is_visible()
    assert originals.get_by_role("link",name="DTG · Malariaempfehlungen und Karten").is_visible()
    assert originals.get_by_role("link",name="PAHO",exact=True).is_visible()
    footer.locator(":scope > summary").click()
    # Ambiguous Koh Chang must show two clickable locations, without checkboxes.
    region_input=page.locator("#rm-region")
    region_input.fill("Koh Chang")
    listbox=page.locator("#rm-region-suggest")
    options=listbox.locator("button")
    assert options.count() >= 2, f"Ambiguous Koh Chang suggestions absent: {options.all_text_contents()}"
    names=" / ".join(options.all_text_contents())
    assert "Little Koh Chang" in names and "Ko Chang (Trat" in names, names
    assert page.locator("#rm-region-picker input[type=checkbox]").count()==0
    assert "Fertig" not in listbox.inner_text()
    assert listbox.evaluate("el => getComputedStyle(el).maxHeight")=="210px"
    assert listbox.evaluate("el => getComputedStyle(el).overflowY")=="auto"
    assert options.first.evaluate("el => Math.abs(el.getBoundingClientRect().width-el.parentElement.clientWidth)<3")
    assert options.first.locator(".rm-region-tick").evaluate("el => getComputedStyle(el).visibility")=="hidden"

    # Select once: stays visibly open, selected row is colored and marked.
    options.filter(has_text="Little Koh Chang").first.click()
    assert page.locator("#rm-region-chips .rm-region-chip").count()==1
    assert listbox.is_visible(), "Dropdown must remain open after a choice"
    chosen=listbox.locator("button.rm-selected").filter(has_text="Little Koh Chang")
    assert chosen.count()==1 and chosen.first.get_attribute("aria-selected")=="true"
    assert chosen.first.evaluate("el => getComputedStyle(el).backgroundColor") in ("rgb(212, 233, 242)","rgb(192, 223, 237)")
    assert chosen.first.locator(".rm-region-tick").evaluate("el => getComputedStyle(el).visibility")=="visible"

    # Add a second place by a single further click, WITHOUT leaving the field.
    listbox.locator("button").filter(has_text="Bangkok").first.click()
    assert page.locator("#rm-region-chips .rm-region-chip").count()==2
    assert listbox.is_visible(), "Dropdown must remain open after second choice"
    assert listbox.locator("button.rm-selected").count()==2

    # Clicking a selected row again removes it, and chips update.
    listbox.locator("button.rm-selected").filter(has_text="Bangkok").first.click()
    assert page.locator("#rm-region-chips .rm-region-chip").count()==1
    assert listbox.is_visible()
    assert listbox.locator("button.rm-selected").count()==1
    listbox.locator("button").filter(has_text="Bangkok").first.click()
    assert page.locator("#rm-region-chips .rm-region-chip").count()==2

    # Keyboard highlight changes navigation, not the actual selected items.
    region_input.press("ArrowDown")
    assert listbox.locator("button.rm-selected").count()==2

    # Moving to the next field closes automatically (also via keyboard focus).
    page.locator("#rm-when").focus()
    assert not listbox.is_visible(), "Dropdown must close on moving to the next field"
    assert region_input.get_attribute("aria-expanded")=="false"
    region_input.focus()
    assert listbox.is_visible(), "Dropdown must open on return to region field"
    page.locator("#rm-when").click()
    assert not listbox.is_visible(), "Clicking next field must close dropdown"

    page.locator("#rm-check").click()
    page.locator("#rm-region-risk").wait_for(state="visible")
    details=page.locator("#rm-region-risk").inner_text()
    assert "Little Koh Chang" in details and "Bangkok" in details
    assert "Quellenabweichung" in details, details
    assert "Kein bekanntes lokales Malariavorkommen" not in details
    assert page.locator(".rm-malaria-uncertain").evaluate("el => getComputedStyle(el).backgroundColor")=="rgb(255, 248, 219)"
    assert page.locator(".rm-region-risk-item[data-rm-risk=uncertain]").first.evaluate("el => getComputedStyle(el).backgroundColor")=="rgb(255, 248, 219)"
    assert "Prophylaxe ungeklärt" in page.locator(".rm-malaria-uncertain").inner_text()
    # Standard vaccinations are the first card inside the common recommendation grid.
    standard=page.locator(".rm-standard-vax")
    assert standard.count()==1
    assert "insbesondere den Masernschutz" in standard.inner_text()
    assert "Für alle Reisenden: Thailand" not in standard.inner_text()
    assert page.locator(".rm-vax-unique .rm-vax-unique-card").first.locator(".rm-standard-vax").count()==0
    assert page.locator(".rm-vax-unique .rm-vax-unique-card").first.get_attribute("class").find("rm-standard-vax")>=0
    assert "STIKO-Standardimpfungen" not in page.locator(".rm-vax-schemata").inner_text()
    assert page.locator("#rm-shared-vaccinations").evaluate("el => el.children.length===1")
    assert standard.evaluate("el => el.parentElement.classList.contains('rm-vax-unique')")
    # Unverified free text must not be interpreted as a clinical region.
    page.locator("#rm-region").fill("Unbekannter Waldort")
    assert "Nicht bestätigte Ortsangabe" in page.locator("#rm-region-risk").inner_text()
    # A source-supported island works without an individual regional sign-off.
    page.locator("#rm-region").fill("Ko Samui")
    page.locator("#rm-region-suggest button").filter(has_text="Ko Samui").first.click()
    assert "Geringe Exposition" in page.locator("#rm-region-risk").inner_text()
    assert "separate ärztliche" not in page.locator("#rm-region-risk").inner_text()
    # All three multi-select fields are visible without an outer disclosure, in one row.
    assert page.locator(".rm-extra").count()==0
    assert page.locator("#rm-multi-row").evaluate("el => el.children.length===3")
    assert page.locator("#rm-multi-row").evaluate("el => {const y=[...el.children].map(x=>x.getBoundingClientRect().top);return Math.max(...y)-Math.min(...y)<2}")
    # Let the result navigation animation finish before returning to the inputs.
    page.wait_for_timeout(600)
    page.locator("#rm-activities-toggle").scroll_into_view_if_needed()
    if page.locator("#rm-activities-picker").get_attribute("open") is None:
        page.locator("#rm-activities-toggle").click()
    assert page.locator("#rm-activities-picker .rm-multi-panel").evaluate("el => {const r=el.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth}")
    assert page.locator("#rm-activities-picker").get_attribute("open") is not None
    page.locator("#rm-activity-4").click()
    page.locator("#rm-activity-5").click()
    page.locator("#rm-when").click()
    assert page.locator("#rm-special-notes details").count()==2
    dive = page.locator('details[data-rm-note="dive"]')
    dive.locator("summary").click()
    emergency = dive.locator(".rm-dive-emergency")
    assert emergency.get_by_role("link", name="112", exact=True).get_attribute("href") == "tel:112"
    hotline = emergency.get_by_role("link", name="+49 421 240 110-10", exact=True)
    assert hotline.is_visible() and hotline.get_attribute("href") == "tel:+4942124011010"
    assert emergency.get_by_role("link", name=re.compile("Originalquelle")).get_attribute("href") == "https://www.aqua-med.eu/notruf/"
    assert emergency.inner_text().index("örtlichen Rettungsdienst") < emergency.inner_text().index("aqua med")
    assert page.locator("#rm-special-notes").evaluate("el => !!(document.querySelector('#rm-print').compareDocumentPosition(el)&Node.DOCUMENT_POSITION_FOLLOWING)")
    assert page.locator("#rm-special-notes").evaluate("el => !!(el.compareDocumentPosition(document.querySelector('.rm-general'))&Node.DOCUMENT_POSITION_FOLLOWING)")
    if device == "desktop" and not stripped:
        with page.expect_popup() as print_window:
            page.locator("#rm-print").click()
        popup = print_window.value
        popup.emulate_media(media="print")
        print_consultation = popup.locator("main > header + aside.consultation")
        print_consultation.wait_for()
        assert print_consultation.locator("p").inner_text() == consultation.locator("p").first.inner_text()
        print_link = print_consultation.get_by_role("link", name=re.compile("Beratungstermin anfragen"))
        assert print_link.get_attribute("href") == booking_url
        assert "praxis-dr-muenster.de/kontakt/" in print_link.inner_text()
        assert popup.pdf(print_background=True, prefer_css_page_size=True).startswith(b"%PDF")
        popup.close()
    # Clear all states, especially region chip selections.
    page.locator("#rm-reset").click()
    assert page.locator("#rm-region-chips .rm-region-chip").count()==0
    assert page.locator("#rm-region").input_value()==""
    # A medically released Bhutan itinerary must keep the unresolved southern risk yellow.
    selected_country(page,"Bhutan")
    region_input.fill("Gelephu")
    listbox.locator("button").filter(has_text="Tiefer gelegener Süden").click(timeout=10000)
    page.locator("#rm-when").focus()
    page.locator("#rm-check").click()
    south = page.locator(".rm-region-risk-item").filter(has_text="Tiefer gelegener Süden")
    south.wait_for(state="visible")
    assert "Quellenabweichung" in south.inner_text()
    assert south.get_attribute("data-rm-risk") == "uncertain"
    assert south.evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(255, 248, 219)"
    assert page.locator(".rm-malaria-uncertain").evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(255, 248, 219)"
    page.locator("#rm-reset").click()
    selected_country(page,"Argentinien")
    region_input.fill("Iguaz")
    listbox.locator("button").filter(has_text="Igua").first.click(timeout=10000)
    page.locator("#rm-when").focus()
    page.locator("#rm-check").click()
    iguazu = page.locator(".rm-region-risk-item").filter(has_text="Igua")
    iguazu.wait_for(state="visible")
    assert "Gelbfieber" in iguazu.inner_text()
    assert "Genaue Reiseroute erforderlich" in iguazu.inner_text()
    page.locator("#rm-reset").click()
    selected_country(page,"Ecuador")
    region_input.fill("Yasun")
    listbox.locator("button").filter(has_text="Yasuní").click(timeout=10000)
    page.locator("#rm-when").focus()
    page.locator("#rm-check").click()
    yasuni = page.locator(".rm-region-risk-item").filter(has_text="Yasuní")
    yasuni.wait_for(state="visible")
    assert "Quellenabweichung" in yasuni.inner_text()
    assert yasuni.get_attribute("data-rm-risk") == "uncertain"
    assert page.locator(".rm-malaria-uncertain").evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(255, 248, 219)"
    page.locator("#rm-reset").click()
    selected_country(page,"Kolumbien")
    selected_country(page,"Martinique")
    page.locator("#rm-check").click()
    route_warning = page.locator("#rm-yellow-fever-route")
    assert "Martinique nach vorherigem Stopp in Kolumbien" in route_warning.inner_text()
    if device == "desktop" and not stripped:
        with page.expect_popup() as route_print:
            page.locator("#rm-print").click()
        popup = route_print.value
        popup.get_by_role("heading", name="Gelbfieber-Nachweis für deine Route prüfen").wait_for()
        assert "Kolumbien → Martinique" in popup.locator(".meta").inner_text()
        popup.close()
    page.get_by_role("button", name="Martinique nach vorn verschieben").click()
    assert route_warning.inner_text() == ""
    selected_country(page,"Saba")
    page.locator("#rm-check").click()
    assert route_warning.inner_text() == ""
    page.locator("#rm-reset").click()
    insurance = page.locator("#rm-tanzania-insurance")
    assert not insurance.is_visible()
    selected_country(page,"Kenia")
    assert not insurance.is_visible()
    selected_country(page,"Tansania")
    assert insurance.is_visible(), "Tanzania insurance must appear before running the check"
    assert insurance.get_by_role("link", name="Einreiseversicherung bei NIC abschließen").get_attribute("href") == "https://inbound.nicinsurance.co.tz/"
    assert insurance.get_by_role("link", name="Einreiseversicherung bei Visit Zanzibar abschließen").get_attribute("href") == "https://visitzanzibar.go.tz/"
    page.get_by_role("button", name="Tansania entfernen").click()
    assert not insurance.is_visible()
    selected_country(page,"Sansibar")
    assert insurance.is_visible()
    page.locator("#rm-reset").click()
    assert not insurance.is_visible()
    selected_country(page,"Kenia")
    selected_country(page,"Tansania")
    selected_country(page,"Südafrika")
    page.locator("#rm-check").click()
    assert "Tansania nach vorherigem Stopp in Kenia" in route_warning.inner_text()
    assert "Südafrika nach vorherigem Stopp in Kenia" in route_warning.inner_text()
    assert "Flughafentransit <12 Stunden" in route_warning.inner_text()
    page.get_by_role("button", name="Kenia nach hinten verschieben").click()
    assert "Tansania nach vorherigem Stopp in Kenia" not in route_warning.inner_text()
    assert "Südafrika nach vorherigem Stopp in Kenia" in route_warning.inner_text()
    page.locator("#rm-reset").click()
    selected_country(page,"Kenia")
    selected_country(page,"Kolumbien")
    page.locator("#rm-check").click()
    assert route_warning.inner_text() == ""
    if device == "desktop" and not stripped:
        page.locator("#rm-reset").click()
        access_labels = ["Antarktis","Französische Süd- und Antarktisgebiete","Heard und McDonaldinseln","Südgeorgien und die Südlichen Sandwichinseln"]
        access_codes = ["AQ","TF","HM","GS"]
        access_profiles = [countries["countries"][code] for code in access_codes]
        for label in access_labels:
            selected_country(page, label)
        page.locator("#rm-check").click()
        for label, profile in zip(access_labels, access_profiles, strict=True):
            card = page.locator(".rm-result").filter(
                has=page.get_by_role("heading", name=label, exact=True)
            )
            entry_box = card.locator(".rm-entry-note")
            assert entry_box.is_visible(), profile["name"]
            assert "Einreise & Impfnachweise" in entry_box.inner_text()
            for note in profile["vaccinations"]["entryRequirements"]:
                assert note in entry_box.inner_text(), profile["name"]
        with page.expect_popup() as access_print_window:
            page.locator("#rm-print").click()
        access_print = access_print_window.value
        for profile in access_profiles:
            for note in profile["vaccinations"]["entryRequirements"]:
                access_print.get_by_text(note, exact=False).wait_for(state="visible", timeout=5000)
        access_print.close()
        print("Polar access requirements visible in all four result cards and print output.")
    assert not errors, "Runtime JS errors: "+"; ".join(errors)
    ctx.close()
    print(f"Browser V24 OK ({device}) – country, ambiguous island, multi-city, missing-risk, unknown text, reset.")

if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for label in ("desktop","mobile"):
            smoke(browser,label)
            smoke(browser,label,stripped=True)
        browser.close()
