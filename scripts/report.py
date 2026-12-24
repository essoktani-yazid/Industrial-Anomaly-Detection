"""Print the editable French report using Chromium. Run from the repository root."""
import os
from io import BytesIO
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader


root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),
                                 args=os.getenv("CHROMIUM_ARGS", "").split())
    page = browser.new_page()
    page.goto((root / "docs/rapport.html").as_uri())
    page.emulate_media(media="print")
    page.evaluate("document.fonts.ready")
    assert page.evaluate("Array.from(document.images).every(i=>i.complete && i.naturalWidth)")
    space = page.locator("section").evaluate_all("""sections => sections.map(s=>
        Math.round(s.getBoundingClientRect().bottom-s.lastElementChild.getBoundingClientRect().bottom))""")
    print("Bottom margins (CSS pixels)", space)
    if min(space) < 62:
        raise ValueError("Content may overlap a footer")
    pdf = root / "rapport.pdf"
    content = page.pdf(prefer_css_page_size=True, print_background=True)
    browser.close()
reader = PdfReader(BytesIO(content))
print("Rendered pages", len(reader.pages))
assert len(reader.pages) == len(space) and 8 <= len(space) <= 12
text = " ".join(page.extract_text() for page in reader.pages)
assert not any("\ue000" <= c <= "\uf8ff" for c in text), "Check font encoding"
assert all(value in text for value in ("9.3", "validation.txt", "70,79", "0,2763", "97,52", "0,9573", "90,48"))
pdf.write_bytes(content)
