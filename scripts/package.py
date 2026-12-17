"""Check the print and offline editions and assemble the portable reading folder."""
from __future__ import annotations

import json
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pypdf import PdfReader

from build_pdfs import VOLUMES, bookmarks

from paths import ROOT, OUTPUT

OUT = OUTPUT
FILES = ["START.html", "Comic-Tenses.html", "Comic-Tenses.json"] + [
    f"pdf/{slug}.pdf" for slug, *_ in VOLUMES
]
NOTICES = ["LICENSE", "NOTICE.md"] + [
    p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "assets/fonts").glob("*OFL*.txt"))
]
BUNDLE = FILES + NOTICES


def check_copy(txt: str, source: str) -> None:
    for prefix in (str(ROOT), ROOT.as_uri()):
        assert prefix not in txt, f"Local build path in {source}"
    # Keep legitimate dialogue and dictionary definitions of family terms.
    compact = re.sub(r"\s+", "", txt)
    editorial = re.search(
        r"女儿(?:的|最|阅读)|给女儿|(?:发给|帮)爸爸|(?:爸爸|家长)(?:陪练|留存)|她加入复习本|"
        r"小主编|穿插实验|偏好(?:榜|汇总)|风格(?:实验|榜)|调优报告|12岁(?:专属|定制)|12yo",
        compact,
    )
    assert not editorial, f"Unexpected editorial note in {source}: {editorial.group()}"


def check_font(font, source: str) -> None:
    if font["/Subtype"] == "/Type3":
        assert font.get("/CharProcs") and font.get("/ToUnicode"), f"Missing glyphs in {source}"
        return
    if font["/Subtype"] == "/Type0":
        font = font["/DescendantFonts"][0].get_object()
    desc = font["/FontDescriptor"]
    assert any(entry in desc for entry in ("/FontFile", "/FontFile2", "/FontFile3")), source


def check_pdf(vol: int, data: dict) -> None:
    slug, title, _, expected = VOLUMES[vol]
    path = OUT / "pdf" / f"{slug}.pdf"
    reader = PdfReader(path, strict=True)
    assert len(reader.pages) == expected, f"Incorrect page count in {slug}"
    assert title in reader.metadata.title
    check_copy(str(reader.metadata), slug)
    outline = [(str(x.title), reader.get_destination_page_number(x) + 1) for x in reader.outline]
    assert outline == bookmarks(data, vol), f"Incorrect outline in {slug}"
    page_nums = {page.indirect_reference.idnum: n for n, page in enumerate(reader.pages, 1)}
    fonts = set()
    links = []
    texts = []
    for n, page in enumerate(reader.pages, 1):
        src = f"{slug} page {n}"
        box = page.mediabox
        assert abs(float(box.width) - 595.28) < 1 and abs(float(box.height) - 841.89) < 1, src
        for ref in page["/Resources"]["/Font"].values():
            if ref.idnum not in fonts:
                check_font(ref.get_object(), src)
                fonts.add(ref.idnum)
        txt = page.extract_text() or ""
        assert "\ufffd" not in txt and "\x00" not in txt, f"Invalid Unicode in {src}"
        assert len(txt.strip()) > 20, f"Missing text in {src}"
        check_copy(txt, src)
        if not (vol == 1 and n in {18, 20, 21}):
            assert not re.search(r"爸爸|妈妈|女儿|家长", txt), src
        texts.append(re.sub(r"\s+", "", txt))
        targets = []
        for ref in page.get("/Annots", []):
            link = ref.get_object()
            assert link["/Subtype"] == "/Link" and "/Dest" in link, src
            targets.append(page_nums[link["/Dest"][0].idnum])
            x0, y0, x1, y1 = link["/Rect"]
            assert 0 <= x0 < x1 <= box.width and 0 <= y0 < y1 <= box.height, src
        links.append(targets)

    if vol == 0:
        assert links[0] == [2]
        for chapter in data["chapters"]:
            assert chapter["title"] in texts[1]
    if vol == 1:
        assert links[2] == list(range(4, 35, 2))
        assert all(3 in targets for i, targets in enumerate(links, 1) if i != 3)
        assert links[35] == [4, 8, 12, 16, 20, 26, 28, 34, 3]
    if vol == 4:
        assert links[0] == [n for n in range(2, 10) for _ in (1, 2)]
    for ch in data["chapters"]:
        n = ch["num"]
        index = [2, 2*n+2, n+2, n, (n+1)//2+1][vol] - 1
        assert ch["title"] in texts[index], f"Missing chapter {n} in {slug} page {index + 1}"
    print(f"{slug}: {len(texts)} pages, {len(outline)} bookmarks, {sum(map(len, links))} links")


def main() -> None:
    assert len(NOTICES) == 7, "Expected the code license, notice and five font licenses"
    for rel in NOTICES:
        output = OUT / rel
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes((ROOT / rel).read_bytes())
    for name in ("START.html", "Comic-Tenses.html"):
        assert (ROOT / "LICENSE").read_text(encoding="utf-8").strip() in (OUT / name).read_text(encoding="utf-8")
    for rel in FILES:
        path = OUT / rel
        assert path.exists() and path.stat().st_size > 0, f"Missing file: {path}"
        if path.suffix != ".pdf":
            check_copy(path.read_text(encoding="utf-8"), rel)

    data = json.loads((OUT / "Comic-Tenses.json").read_text(encoding="utf-8"))
    start = (OUT / "START.html").read_text(encoding="utf-8")
    hrefs = re.findall(r'href="([^"]+)"', start)
    assert {h.split("#")[0] for h in hrefs} == set(FILES[1:])
    assert [h for h in hrefs if "#" in h] == [
        f"Comic-Tenses.html#ch-{n:02d}" for n in range(1, 17)
    ]
    for vol in range(len(VOLUMES)):
        check_pdf(vol, data)

    target = OUT / "Comic-Tenses-Suite.zip"
    tmp = target.with_suffix(".zip.tmp")
    folder = target.stem + "/"
    try:
        with ZipFile(tmp, "w") as archive:
            for rel in BUNDLE:
                # Keep host clock, timezone and umask out of the published archive.
                info = ZipInfo(folder + rel, date_time=(2000, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, (OUT / rel).read_bytes(), ZIP_DEFLATED, compresslevel=9)
        with ZipFile(tmp) as archive:
            assert archive.testzip() is None
            assert archive.namelist() == [folder + rel for rel in BUNDLE]
            for rel in BUNDLE:
                assert archive.read(folder + rel) == (OUT / rel).read_bytes()
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"Verified {len(BUNDLE)} files in {target.name} ({target.stat().st_size/1024**2:.2f} MiB)")


if __name__ == "__main__":
    main()
