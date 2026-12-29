"""Exercise production JS in Chromium with real FastAPI requests via ASGI or Uvicorn HTTP/1.1.

This transport avoids a listening socket and uses a temporary, empty SQLite DB.
Pass --screenshots to publish the captured browser views.
"""
import argparse
import mimetypes
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

from backend.app import app, ROOT

DIST = ROOT / "frontend/dist"


def connect(client, page, offline):
    page.set_default_timeout(8000)

    def serve(route):
        req = route.request
        url = urlsplit(req.url)
        if url.hostname != "tilevision.test":
            return route.abort()
        if url.path.startswith(("/api/", "/swagger/")) or url.path in ("/openapi.json", "/health"):
            path = url.path.removeprefix("/api")
            if offline():
                return route.abort()
            response = client.request(req.method, path + "?" + url.query,
                                      content=req.post_data_buffer,
                                      headers={"content-type": req.headers.get("content-type", "")})
            return route.fulfill(status=response.status_code, body=response.content,
                                 headers=dict(response.headers))
        f = (DIST / (url.path.lstrip("/") or "index.html")).resolve()
        if not f.is_relative_to(DIST) or not f.is_file():
            return route.fulfill(status=404)
        route.fulfill(body=f.read_bytes(), content_type=mimetypes.guess_type(f)[0])

    # CDP omits file parts from post_data_buffer. Serialize the browser's own
    # multipart body before interception, preserving its bytes and boundary.
    page.add_init_script("""const nativeFetch = window.fetch.bind(window);
        window.fetch = async (url, options) => {
            if (options?.body instanceof FormData) {
                const body = new Response(options.body);
                options = {...options, headers: body.headers, body: await body.arrayBuffer()};
            }
            return nativeFetch(url, options);
        }""")
    page.route("**/*", serve)


def run(client, page, out):
    errors = []
    offline = False
    expected_failures = False
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def console(msg):
        if msg.type not in {"error", "warning"}:
            return
        if expected_failures and msg.text.startswith("Failed to load resource"):
            print("Expected rejection:", msg.text)
        else:
            errors.append(msg.text)

    page.on("console", console)
    connect(client, page, lambda: offline)

    def capture(name):
        page.evaluate("document.fonts.ready")
        assert page.evaluate("""() => {
            const styles = getComputedStyle(document.documentElement);
            const inter = [...document.fonts].filter(f => f.family === 'Inter');
            return styles.colorScheme === 'light' && styles.fontVariantNumeric === 'tabular-nums'
                && inter.length >= 2 && inter.every(f => f.status === 'loaded')
        }"""), name
        page.wait_for_function("Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)")
        page.wait_for_timeout(200)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if out:
            page.screenshot(path=out / (name + ".png"), full_page=True, animations="disabled")

    def nav(text):
        page.locator("nav").get_by_text(text, exact=True).click()

    page.goto("http://tilevision.test/")
    expect(page.get_by_text("En ligne", exact=True)).to_be_visible()
    capture("01-home")
    page.locator(".example").last.click()
    expect(page.get_by_alt_text("Image sélectionnée")).to_be_visible()
    nav("Résultats")
    expect(page.get_by_text("Aucune inspection sélectionnée.", exact=False)).to_be_visible()
    nav("Tableau de bord")
    expect(page.get_by_text("Aucune inspection enregistrée", exact=False)).to_be_visible()
    for i, label in [(2, "État normal"), (3, "Défaut superficiel"), (1, "Défaut critique")]:
        nav("Inspection")
        expect(page.locator("button.drop")).to_be_visible()
        if i == 3:
            import base64
            data = base64.b64encode((ROOT / "samples/exemple_3.jpg").read_bytes()).decode()
            page.locator(".drop").evaluate("""(el, b64) => {
                const dt = new DataTransfer()
                const bytes = Uint8Array.from(atob(b64), c=>c.charCodeAt(0))
                dt.items.add(new File([bytes], "exemple_3.jpg", {type:"image/jpeg"}))
                el.dispatchEvent(new DragEvent("drop", {bubbles:true, dataTransfer:dt}))
            }""", data)
        else:
            page.locator("input[type=file]").set_input_files(ROOT / f"samples/exemple_{i}.jpg")
        expect(page.get_by_alt_text("Image sélectionnée")).to_be_visible()
        if i == 1:
            capture("02-inspection")
        page.get_by_text("Lancer l’inspection").click()
        expect(page.locator(".verdict .badge")).to_have_text(label)
        expect(page.locator(".bars .recharts-bar-rectangle")).to_have_count(3)
        expect(page.get_by_alt_text("Superposition Grad-CAM")).to_be_visible()
        if i == 1:
            capture("03-results")
            page.get_by_role("button", name="Superposition", exact=True).click()
            page.get_by_role("slider").fill("30")
            expect(page.get_by_role("slider")).to_have_value("30")
            page.get_by_role("button", name="Côte à côte", exact=True).click()
            expect(page.get_by_alt_text("Tuile originale")).to_be_visible()
        if i == 1:
            with page.expect_download() as single:
                page.get_by_text("Exporter en CSV").click()
            csv = single.value.path().read_text(encoding="utf-8-sig")
            assert "exemple_1" in csv and "exemple_2" not in csv
        page.get_by_text("Enregistrer", exact=True).click()
        expect(page.get_by_text("Avis enregistré")).to_be_visible()
    nav("Tableau de bord")
    expect(page.locator(".kpis strong").first).to_have_text("3")
    capture("04-dashboard")
    page.locator("a.card[href='#historique/defaut_critique']").click()
    expect(page.locator("tbody tr")).to_have_count(1)
    expect(page.locator("tbody")).to_contain_text("exemple_1.jpg")
    page.get_by_text("Effacer les filtres").click()
    expect(page.locator("tbody tr")).to_have_count(3)
    capture("05-history")
    page.get_by_placeholder("Nom de fichier").fill("exemple_2")
    expect(page.locator("tbody tr")).to_have_count(1)
    with page.expect_download() as download:
        page.get_by_text("Exporter en CSV").click()
    assert "exemple_2" in download.value.path().read_text(encoding="utf-8-sig")
    page.get_by_text("exemple_2.jpg").click()
    expect(page.locator(".verdict .badge")).to_have_text("État normal")
    page.get_by_label("Avis", exact=True).select_option("incorrect")
    expect(page.get_by_label("Classe réelle")).to_have_value("")
    page.get_by_label("Classe réelle").select_option("defaut_superficiel")
    page.get_by_text("Enregistrer", exact=True).click()
    expect(page.get_by_text("Avis enregistré")).to_be_visible()
    page.reload()
    expect(page.get_by_label("Classe réelle")).to_have_value("defaut_superficiel")
    page.get_by_label("Avis", exact=True).select_option("correct")
    page.get_by_text("Enregistrer", exact=True).click()
    expect(page.get_by_text("Avis enregistré")).to_be_visible()
    nav("Modèle")
    expect(page.locator(".lab-kpis strong").first).to_have_text("97,52 %")
    expect(page.locator(".lab-summary")).to_contain_text("19 / 21")
    capture("06-model")
    def choose(title):
        page.get_by_role("button", name=title, exact=True).click()
    choose("BaselineCNN")
    expect(page.locator(".lab-kpis strong").first).to_have_text("70,79 %")
    expect(page.locator(".lab-summary article")).to_have_count(1)
    page.get_by_label("Classe étudiée").select_option("etat_normal")
    expect(page.locator(".lab-summary")).to_contain_text("143 / 143")
    choose("ResNet-18")
    choose("Comparer")
    choose("Matrices")
    expect(page.get_by_text("Matrices de confusion")).to_be_visible()
    expect(page.locator("table.matrix")).to_have_count(2)
    expected = client.get("/model-info").json()["models"]
    for key, label in [("baseline_cnn", "BaselineCNN"), ("resnet18_improved", "ResNet-18")]:
        matrix = expected[key]["test_metrics"]["confusion_matrix"]
        cells = page.get_by_role("table", name="Matrice de confusion de " + label).locator("td")
        expect(cells).to_have_text([str(n) for row in matrix for n in row])
    capture("06-matrices")
    choose("% par ligne")
    expect(page.locator(".matrix").first).to_contain_text("90,48 %")
    page.locator(".matrix").first.locator("td button").nth(5).click()
    expect(page.locator(".cell-readout")).to_contain_text("1 sur 38")
    choose("Apprentissage")
    choose("Pertes")
    page.get_by_role("slider").fill("12")
    choose("Validation")
    choose("Époque 21 sur 24")
    expect(page.get_by_role("slider")).to_have_value("21")
    if page.get_by_text("Agrandir").count():
        choose("Agrandir")
        choose("Réduire")
    capture("06-learning")
    choose("Playground")
    choose("Exemple 01")
    expect(page.get_by_alt_text("Image à comparer")).to_be_visible()
    choose("Comparer les prédictions")
    expect(page.locator(".play-result .badge")).to_have_text(["Défaut critique","État normal"])
    capture("06-playground")
    page.locator("input[type=file]").set_input_files(ROOT / "samples/exemple_2.jpg")
    expect(page.locator(".play-result")).to_have_count(0)
    choose("Comparer les prédictions")
    expect(page.locator(".play-result .badge")).to_have_text(["État normal","État normal"])
    for summary in page.locator("summary").all():
        summary.click()
        assert summary.evaluate("e=>e.parentElement.open")
        summary.click()
    nav("Inspection")
    expected_failures = True
    expect(page.locator(".drop:not(.lab-drop)")).to_be_visible()
    page.locator("input[type=file]").set_input_files(dict(name="illisible.jpg", mimeType="image/jpeg", buffer=b"corrupt"))
    page.get_by_text("Lancer l’inspection").click()
    expect(page.get_by_role("alert")).to_contain_text("corrompu")
    expect(page.get_by_role("alert")).to_contain_text("HTTP 400")
    capture("07-error")
    offline = True
    page.get_by_text("Réessayer").click()
    expect(page.get_by_role("alert")).to_contain_text("Connexion")
    offline = False
    expected_failures = False
    assert client.get("/stats").json()["total"] == 3
    for width in (320, 390, 820, 1024):
        page.set_viewport_size({"width": width, "height": 850})
        nav("Accueil")
        if width in (390, 820):
            capture("home-" + str(width))
        for tab, selector in [("Inspection", ".drop"), ("Résultats", ".verdict"), ("Historique", "tbody"),
                              ("Tableau de bord", ".kpis"), ("Modèle", ".model")]:
            nav(tab)
            expect(page.locator(selector)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, tab)
        for view in ("Par classe", "Matrices", "Apprentissage", "Playground"):
            choose(view)
            if view == "Matrices":
                choose("% par ligne")
            if view == "Playground":
                choose("Exemple 01")
                choose("Comparer les prédictions")
                expect(page.locator(".play-result")).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, view)
            if width == 390 and view in ("Matrices", "Par classe"):
                capture("lab-390" if view == "Par classe" else "matrix-390")
    assert client.get("/stats").json()["total"] == 3
    page.set_viewport_size({"width": 1280, "height": 880})
    page.goto("http://tilevision.test/api/docs")
    expect(page.locator(".opblock-post").filter(has_text="/compare")).to_be_visible()
    if out:
        page.screenshot(path=out / "08-swagger.png")
    page.locator(".opblock-get").filter(has_text="/health").locator(".opblock-summary").click()
    page.get_by_text("Try it out", exact=True).click()
    page.get_by_text("Execute", exact=True).click()
    expect(page.locator(".live-responses-table")).to_contain_text("healthy")
    assert not errors, errors
    print("Six pages, three classes, feedback, CSV, Model Lab, Swagger, failures and 5 widths passed.")
    print("No unexpected console warnings/errors or page errors.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--http", action="store_true", help="Use Uvicorn over HTTP/1.1 socket pairs")
    args = parser.parse_args()
    out = ROOT / "docs/screenshots" if args.screenshots else None
    if out:
        out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DATABASE_PATH"] = str(Path(tmp) / "e2e.db")
        from scripts.http_client import uvicorn_client
        print("Uvicorn HTTP/1.1 (socketpair)" if args.http else "FastAPI ASGI client")
        with (uvicorn_client(app) if args.http else TestClient(app)) as client, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),
                                         args=os.getenv("CHROMIUM_ARGS", "").split())
            print("Chromium", browser.version, flush=True)
            page = browser.new_page(viewport={"width": 1440, "height": 925}, locale="fr-FR")
            run(client, page, out)
            browser.close()


if __name__ == "__main__":
    main()
