"""Captioned walkthrough from actual Chromium states. Run after npm run build."""
import base64
import io
import json
import os
import struct
import tempfile
from contextlib import redirect_stderr
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from scripts.browser import connect, app, ROOT
from scripts.http_client import uvicorn_client

W, H = 1440, 1050


def element(tag, data):
    """One EBML element, using a variable-length payload size."""
    if isinstance(data, int):
        data = data.to_bytes(max(1, (data.bit_length() + 7) // 8), "big")
    n = 1
    while len(data) >= (1 << (7*n)) - 1:
        n += 1
    return bytes.fromhex(tag) + (len(data) | 1 << (7*n)).to_bytes(n, "big") + data


def webm(frames, duration):
    """Mux Chromium's VP8 key frames at their edited timestamps, in milliseconds."""
    tag = element
    head = tag("1a45dfa3", tag("4286", 1) + tag("42f7", 1) + tag("42f2", 4)
               + tag("42f3", 8) + tag("4282", b"webm") + tag("4287", 2) + tag("4285", 2))
    info = tag("1549a966", tag("2ad7b1", 1000000) + tag("4d80", b"TileVision")
               + tag("5741", b"Chromium") + tag("4489", struct.pack(">d", duration)))
    video = tag("e0", tag("b0", W) + tag("ba", H))
    tracks = tag("1654ae6b", tag("ae", tag("d7", 1) + tag("73c5", 1) + tag("83", 1)
                                  + tag("86", b"V_VP8") + video))
    stream = bytearray(info + tracks)
    cues = bytearray()
    for timestamp, payload in frames:
        cue = tag("b7", tag("f7", 1) + tag("f1", len(stream)))
        cues.extend(tag("bb", tag("b3", timestamp) + cue))
        block = tag("a3", bytes([129, 0, 0, 128]) + payload)
        stream.extend(tag("1f43b675", tag("e7", timestamp) + block))
    return head + tag("18538067", bytes(stream) + tag("1c53bb6b", bytes(cues)))


def record(page, client, startup):
    frames, chapters = [], []
    elapsed = 0
    cdp = page.context.new_cdp_session(page)
    connect(client, page, lambda: False)

    def frame(seconds):
        nonlocal elapsed
        picture = cdp.send("Page.captureScreenshot", {"format": "webp", "quality": 94})
        data = base64.b64decode(picture["data"])
        pos = 12
        while pos < len(data):
            size = int.from_bytes(data[pos+4:pos+8], "little")
            if data[pos:pos+4] == b"VP8 ":
                frames.append((elapsed, data[pos+8:pos+8+size]))
                elapsed += round(seconds * 1000)
                return
            pos += size + 8 + size % 2
        raise ValueError("Missing VP8 chunk")

    def caption(section, line, seconds=6, focus=None):
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(180)
        page.evaluate("""([section, line])=>{
          document.querySelector('#caption')?.remove()
          const bar=document.createElement('div')
          bar.id='caption'
          bar.style='box-sizing:border-box;position:fixed;bottom:0;left:0;z-index:9999;width:100%;height:93px;background:#0f172a;color:white;font:22px/1.4 Inter,Arial,sans-serif;display:flex;align-items:center;gap:34px;padding:0 64px;pointer-events:none'
          const tag=document.createElement('b')
          tag.style='flex:none;font-size:18px;color:#93c5fd;letter-spacing:.05em'
          tag.textContent=section
          bar.append(tag,document.createTextNode(line))
          document.body.append(bar)
        }""", [section, line])
        if focus:
            focus.evaluate("e=>e.style.outline='3px solid #2563eb'")
        print(f"{elapsed/1000:6.1f}s  {section}  {line}", flush=True)
        chapters.append((elapsed, section, line))
        frame(seconds)
        if focus:
            focus.evaluate("e=>e.style.outline=''")

    def nav(name):
        page.locator("nav").get_by_text(name, exact=True).click()

    def choose(name):
        return page.get_by_role("button", name=name, exact=True)

    health = client.get("/health")
    assert health.json()["model_loaded"]
    page.set_content("""<body style="margin:0;background:#f8fafc;color:#0f172a;font:24px Arial">
        <main style="margin:105px auto;width:1100px">
        <div style="color:#2563eb;font-weight:bold">TileVision AI &nbsp; / &nbsp; ENSET Mohammedia</div>
        <h1>Inspection de tuiles magnétiques</h1>
        <p>Imane Mekkaoui &nbsp; · &nbsp; Yazid Essoktani &nbsp; · &nbsp; Ahmed Douyry</p>
        <pre style="background:white;border:1px solid #cbd5e1;padding:30px;border-radius:16px;font:22px/1.5 monospace"></pre>
        <p style="font-size:20px;color:#475569">Chromium · Build React · Uvicorn HTTP/1.1 sur sockets locales · Base temporaire</p>
        </main></body>""")
    page.locator("pre").evaluate("(e,t)=>e.textContent=t", startup.strip() + "\n\nGET /health   HTTP " +
                                 str(health.status_code) + "\n" + json.dumps(health.json(), indent=2))
    caption("01   DÉMARRAGE", "FastAPI charge les réseaux PyTorch. Le contrôle /health confirme la disponibilité de ResNet-18.", 7)
    page.goto("http://tilevision.test/")
    expect(page.get_by_text("En ligne", exact=True)).to_be_visible()
    caption("01   ACCUEIL", "L’interface React est connectée. L’opérateur peut importer une photographie ou choisir un échantillon.", 6,
            page.locator(".hero .primary"))
    page.locator(".hero .primary").click()
    expect(page.locator(".drop:not(.lab-drop)")).to_be_visible()
    caption("02   INSPECTION", "La zone de dépôt accepte une image de 10 Mo maximum. Les exemples proviennent du jeu de test.", 5)
    for i, label in [(2, "État normal"), (1, "Défaut critique")]:
        page.locator("input[type=file]").set_input_files(ROOT / f"samples/exemple_{i}.jpg")
        expect(page.get_by_alt_text("Image sélectionnée")).to_be_visible()
        launch = choose("Lancer l’inspection")
        caption("02   IMPORT", "Vérification de l’aperçu avant l’envoi de la photo." if i == 2 else
                "Deuxième inspection avec une cassure réelle du dossier MT_Break.", 5, launch)
        with page.expect_response("**/api/predict") as event:
            launch.click()
        response = event.value
        result = response.json()
        assert result["predicted_label"] == label
        expect(page.locator(".verdict .badge")).to_have_text(label)
        score = str(result["confidence_percent"]).replace(".", ",")
        caption("03   PRÉDICTION", f"{response.request.method} /predict   ·   HTTP {response.status}   ·   {label} avec un score de {score} %. Les trois probabilités figurent à droite.", 7)
        if i == 2:
            page.get_by_text("Nouvelle inspection", exact=True).click()
            expect(page.locator(".drop:not(.lab-drop)")).to_be_visible()
    caption("03   GRAD-CAM", "Le curseur dévoile les zones qui contribuent à la prédiction. La carte ne délimite pas la cassure.", 3)
    for pos in [*range(48, 93, 4), *range(92, 6, -4), *range(8, 49, 4)]:
        page.get_by_role("slider").fill(str(pos))
        frame(.09)
    choose("Enregistrer").click()
    expect(page.get_by_text("Avis enregistré")).to_be_visible()
    caption("04   AVIS", "Le retour de l’opérateur est conservé séparément des scores du modèle.", 5, page.locator(".review"))
    nav("Historique")
    expect(page.locator("tbody tr")).to_have_count(2)
    caption("04   HISTORIQUE", "SQLite conserve la photo, la prédiction et l’avis. Les deux inspections sont consultables.", 5)
    page.locator("select").select_option("defaut_critique")
    expect(page.locator("tbody tr")).to_have_count(1)
    with page.expect_download() as download:
        choose("Exporter en CSV").click()
    assert "exemple_1" in download.value.path().read_text()
    caption("04   EXPORT", "Le filtre retient la pièce critique. L’export CSV reprend cette seule inspection.", 5, choose("Exporter en CSV"))
    nav("Tableau de bord")
    expect(page.locator(".kpis strong").first).to_have_text("2")
    caption("04   SUIVI", "Le tableau de bord résume l’activité des opérateurs. Les essais du laboratoire en sont exclus.", 6)
    nav("Modèle")
    expect(page.locator(".lab-summary")).to_be_visible()
    caption("05   MODEL LAB", "Sur 202 images de test, ResNet-18 détecte 19 défauts critiques sur 21. Le réseau de référence n’en détecte aucun.", 7)
    choose("BaselineCNN").click()
    caption("05   RÉFÉRENCE", "BaselineCNN prédit toujours l’état normal. Son exactitude de 70,79 % masque un rappel critique nul.", 6)
    choose("Comparer").click()
    choose("Matrices").click()
    caption("05   ERREURS", "La case sélectionnée montre les pièces critiques classées normales. Deux cassures échappent à ResNet-18.", 6)
    choose("% par ligne").click()
    caption("05   MATRICES", "En pourcentage, le dénominateur correspond à l’effectif réel de chaque ligne.", 4)
    choose("Apprentissage").click()
    page.evaluate("window.scrollTo(0,260)")
    caption("05   VALIDATION", "ResNet-18 atteint son meilleur macro-F1 de validation à l’époque 21. La figure est celle de l’entraînement initial.", 6)
    choose("Pertes").click()
    caption("05   PERTES", "Les pertes sont calculées avec des pondérations différentes. Comparez surtout leurs évolutions.", 5)
    page.evaluate("window.scrollTo(0,0)")
    choose("Playground").click()
    choose("Exemple 01").click()
    expect(page.get_by_alt_text("Image à comparer")).to_be_visible()
    caption("06   PLAYGROUND", "Une même photo est soumise aux deux réseaux, sans créer d’inspection.", 5, choose("Comparer les prédictions"))
    with page.expect_response("**/api/compare") as event:
        choose("Comparer les prédictions").click()
    expect(page.locator(".play-result .badge")).to_have_text(["Défaut critique", "État normal"])
    caption("06   COMPARAISON", f"POST /compare   ·   HTTP {event.value.status}   ·   Les modèles divergent sur cet exemple de cassure.", 6)
    nav("Inspection")
    expect(page.locator(".drop:not(.lab-drop)")).to_be_visible()
    page.locator("input[type=file]").set_input_files(dict(name="illisible.jpg", mimeType="image/jpeg", buffer=b"corrupt"))
    expect(page.get_by_text("Aperçu indisponible.", exact=False)).to_be_visible()
    caption("07   ERREUR", "Ce fichier porte l’extension JPG, mais ses octets ne correspondent à aucune image lisible.", 5, choose("Lancer l’inspection"))
    with page.expect_response("**/api/predict") as event:
        choose("Lancer l’inspection").click()
    assert event.value.status == 400
    expect(page.get_by_role("alert")).to_contain_text("HTTP 400")
    caption("07   REJET", "FastAPI refuse le fichier avec le code HTTP 400. L’opérateur peut sélectionner une autre photo.", 6)
    nav("Historique")
    expect(page.locator("tbody tr")).to_have_count(2)
    caption("07   CONTRÔLE", "L’historique contient toujours deux inspections. Le fichier corrompu et l’essai comparatif n’y figurent pas.", 5)
    nav("Modèle")
    page.get_by_text("Limites d’utilisation", exact=True).click()
    page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
    caption("08   LIMITES", "Des images proches existent entre partitions. Il faut valider les résultats sur de nouveaux lots et maintenir le contrôle humain.", 7)
    assert 120000 <= elapsed <= 180000
    frames.append((elapsed-50, frames[-1][1]))
    print("Duration", elapsed/1000, "s ·", len(frames), "frames")
    return webm(frames, elapsed), elapsed, chapters


def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        os.environ["DATABASE_PATH"] = str(Path(tmp) / "demo.db")
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),
                                     args=os.getenv("CHROMIUM_ARGS", "").split())
        page = browser.new_page(viewport={"width": W, "height": H}, locale="fr-FR")
        logs = io.StringIO()
        with redirect_stderr(logs), uvicorn_client(app, log_level="info") as client:
            content, elapsed, chapters = record(page, client, logs.getvalue())
        dest = ROOT / "docs/video_demo.webm"
        draft = Path(tmp) / "demo.webm"
        draft.write_bytes(content)
        player = Path(tmp) / "player.html"
        player.write_text('<video muted preload="auto" src="demo.webm"></video>')
        page.unroute_all()
        page.goto(player.as_uri())
        page.wait_for_function("document.querySelector('video').readyState >= 2")
        dimensions = page.locator("video").evaluate("v=>[v.videoWidth,v.videoHeight,v.duration]")
        assert dimensions[:2] == [W, H] and abs(dimensions[2] - elapsed / 1000) < .1
        for t, _, _ in chapters:
            page.locator("video").evaluate("""(v,t)=>new Promise((ok,fail)=>{
              v.onseeked=()=>ok(true);v.onerror=()=>fail(v.error.message);v.currentTime=t
            })""", (t+150)/1000)
        print(f"Chromium playback: {dimensions}, {len(chapters)} chapters seekable")
        browser.close()
        dest.write_bytes(content)


if __name__ == "__main__":
    main()
