"""Capture the live grouped-v2 application; preserve historical screenshots."""
import csv
import json
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

from backend.app import app, ROOT
from scripts.browser import connect

CANDIDATE = ROOT / "experiments/grouped-v2/candidate"
OUT = ROOT / "docs/screenshots/grouped-v2"


def capture_views(client, page):
    page.set_default_timeout(15000)
    connect(client, page, lambda: False)
    info = client.get("/model-info").json()
    assert client.get("/health").json()["model_loaded"] is True
    assert info["dataset_summary"]["split_sizes"]["test"] == 194
    metrics = json.loads((CANDIDATE / "models/metrics.json").read_text())
    assert metrics["protocol"] == "grouped-v2" and metrics["seed"] == 42
    assert info["test_metrics"] == metrics["models"]["resnet18_improved"]["test_metrics"]
    labels = {x["name"]: x["display_name"] for x in info["classes"]}
    with (CANDIDATE / "results/predictions.csv").open(newline="") as f:
        recorded = {(r["filename"], r["raw_category"]): r for r in csv.DictReader(f)}
    samples = {Path(s["sample_file"]).name: s for s in metrics["exported_test_samples"]}

    def shot(name):
        page.evaluate("document.fonts.ready")
        page.wait_for_function("Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)")
        page.wait_for_timeout(250)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        page.screenshot(path=OUT / (name + ".png"), full_page=True, animations="disabled")

    def nav(label):
        page.locator("nav").get_by_text(label, exact=True).click()

    def choose(label):
        page.get_by_role("button", name=label, exact=True).click()

    page.goto("http://tilevision.test/")
    expect(page.get_by_text("En ligne", exact=True)).to_be_visible()
    shot("01-accueil")
    for i in (2, 3, 1):
        filename = f"exemple_{i}.jpg"
        sample = samples[filename]
        row = recorded[(sample["original_filename"], sample["raw_category"])]
        expected = row["resnet18_improved_prediction"]
        nav("Inspection")
        expect(page.locator("button.drop")).to_be_visible()
        page.locator("input[type=file]").set_input_files(CANDIDATE / "samples" / filename)
        expect(page.get_by_alt_text("Image sélectionnée")).to_be_visible()
        if i == 1:
            shot("02-inspection")
        page.get_by_text("Lancer l’inspection").click()
        expect(page.locator(".verdict .badge")).to_have_text(labels[expected])
        expect(page.locator(".bars .recharts-bar-rectangle")).to_have_count(3)
        expect(page.get_by_alt_text("Superposition Grad-CAM")).to_be_visible()
        if i == 1:
            shot("03-resultat-gradcam")
            choose("Superposition")
            expect(page.get_by_role("slider")).to_be_visible()
            page.get_by_role("slider").fill("48")
            shot("03b-resultat-superposition")
            choose("Côte à côte")
        if expected != sample["target_class"]:
            page.get_by_label("Avis", exact=True).select_option("incorrect")
            page.get_by_label("Classe réelle").select_option(sample["target_class"])
            page.get_by_label("Commentaire").fill("Contrôle humain : classe réelle vérifiée.")
            shot("04-correction-operateur")
        page.get_by_text("Enregistrer", exact=True).click()
        expect(page.get_by_text("Avis enregistré")).to_be_visible()
    nav("Tableau de bord")
    expect(page.locator(".kpis strong").first).to_have_text("3")
    shot("05-tableau-de-bord")
    nav("Historique")
    expect(page.locator("tbody tr")).to_have_count(3)
    shot("06-historique")

    nav("Modèle")
    expect(page.locator(".lab-kpis strong").first).to_have_text("97,94 %")
    shot("07-model-lab")
    choose("Matrices")
    expect(page.locator("table.matrix")).to_have_count(2)
    for key, label in [("baseline_cnn", "BaselineCNN"), ("resnet18_improved", "ResNet-18")]:
        matrix = info["models"][key]["test_metrics"]["confusion_matrix"]
        cells = page.get_by_role("table", name="Matrice de confusion de " + label).locator("td")
        expect(cells).to_have_text([str(n) for row in matrix for n in row])
    shot("08-matrices-confusion")
    choose("Apprentissage")
    expect(page.get_by_text("Courbes d’apprentissage")).to_be_visible()
    shot("09-apprentissage")
    choose("Playground")
    choose("Exemple 01")
    expect(page.get_by_alt_text("Image à comparer")).to_be_visible()
    choose("Comparer les prédictions")
    expect(page.locator(".play-result")).to_have_count(2)
    shot("10-comparaison")

    nav("Inspection")
    expect(page.locator(".drop:not(.lab-drop)")).to_be_visible()
    page.locator("input[type=file]").set_input_files(dict(name="illisible.jpg", mimeType="image/jpeg", buffer=b"corrupt"))
    launch = page.get_by_role("button", name="Lancer l’inspection", exact=True)
    expect(launch).to_be_enabled()
    launch.click()
    expect(page.get_by_role("alert")).to_contain_text("HTTP 400")
    shot("11-gestion-erreur")
    assert client.get("/stats").json()["total"] == 3
    page.goto("http://tilevision.test/api/docs")
    expect(page.locator(".opblock-post").filter(has_text="/compare")).to_be_visible()
    page.screenshot(path=OUT / "12-api-swagger.png", animations="disabled")
    print("Live grouped-v2 candidate screenshots captured from the actual frontend and API.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["TILEVISION_ARTIFACT_ROOT"] = str(CANDIDATE)
    os.environ["INFERENCE_DEVICE"] = "cpu"
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DATABASE_PATH"] = str(Path(tmp) / "report.db")
        with TestClient(app) as client, sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 925}, locale="fr-FR")
            capture_views(client, page)
            browser.close()
    (OUT / "README.md").write_text(
        "# Captures de l'application — grouped-v2\n\n"
        "Captures réelles du frontend TileVision avec le candidat ResNet-18, graine 42, "
        "calibration sur validation et test fixe de 194 images. Les statistiques d'interface "
        "sont issues de trois inspections démonstratives dans une base SQLite temporaire ; "
        "elles ne représentent pas une évaluation sur 194 images.\n\n"
        "Le cas de correction opérateur montre le faux positif normal → superficiel documenté "
        "dans les résultats du candidat.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
