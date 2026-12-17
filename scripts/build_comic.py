"""Build the offline interactive reader and JSON export for Comic English Tenses."""
from __future__ import annotations

import base64
import json
import re
from collections import Counter
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image
from grammar_marks import target_spans
from timelines import timeline_svg

from paths import ROOT, OUTPUT, licensed_html

BOOK_PATH = ROOT / "data/comic-tenses/book.json"
LIT_LEX_PATH = ROOT / "data/comic-tenses/literary_lexicon.json"
ASSETS_DIR = ROOT / "assets/comic-tenses"
AVATARS_DIR = ASSETS_DIR / "avatars"
LEX_DIR = ROOT / "data/lexicon"
TEMPLATE_PATH = ROOT / "scripts/comic_reader.html"
OUT_HTML = OUTPUT / "Comic-Tenses.html"
OUT_JSON = OUTPUT / "Comic-Tenses.json"

IRREGULAR_FORMS = {
    "be": "am is are was were been being",
    "become": "became",
    "begin": "began begun",
    "blow": "blew blown",
    "break": "broke broken",
    "bring": "brought",
    "build": "built",
    "buy": "bought",
    "catch": "caught",
    "choose": "chose chosen",
    "come": "came",
    "dig": "dug",
    "do": "does did done",
    "draw": "drew drawn",
    "drink": "drank drunk",
    "drive": "drove driven",
    "eat": "ate eaten",
    "fall": "fell fallen",
    "feel": "felt",
    "fight": "fought",
    "find": "found",
    "fly": "flew flown",
    "forget": "forgot forgotten",
    "get": "got gotten",
    "give": "gave given",
    "go": "goes went gone",
    "grow": "grew grown",
    "hang": "hung",
    "have": "has had",
    "hear": "heard",
    "hide": "hid hidden",
    "hold": "held",
    "keep": "kept",
    "kneel": "knelt",
    "know": "knew known",
    "lay": "laid",
    "lead": "led",
    "learn": "learnt",
    "leave": "left",
    "lend": "lent",
    "lie": "lay lain lying",
    "light": "lit",
    "lose": "lost",
    "make": "made",
    "mean": "meant",
    "meet": "met",
    "pay": "paid",
    "ride": "rode ridden",
    "ring": "rang rung",
    "rise": "rose risen",
    "run": "ran running",
    "say": "said",
    "see": "saw seen",
    "sell": "sold",
    "send": "sent",
    "shake": "shook shaken",
    "shine": "shone",
    "show": "shown",
    "sing": "sang sung",
    "sit": "sat sitting",
    "sleep": "slept",
    "speak": "spoke spoken",
    "spend": "spent",
    "stand": "stood",
    "steal": "stole stolen",
    "strike": "strikes struck",
    "swim": "swam swum swimming",
    "take": "took taken",
    "teach": "taught",
    "tear": "tore torn",
    "tell": "told",
    "think": "thought",
    "throw": "threw thrown",
    "understand": "understood",
    "wake": "woke woken",
    "wear": "wore worn",
    "win": "won",
    "write": "wrote written",
    "tooth": "teeth",
    "woman": "women",
    "child": "children",
    "leaf": "leaves",
    "knife": "knives",
    "shelf": "shelves",
    "good": "better best",
    "bad": "worse worst",
    "far": "further farthest",
    "can": "can't cannot",
    "will": "won't",
    "shall": "shan't",
}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).replace("’", "'").lower().strip())


def build_lemmatizer(words: list[dict]):
    exact: dict[str, dict] = {}
    folded: dict[str, dict] = {}
    phrases: set[str] = set()
    for w in words:
        for t in [w["word"], *w.get("variants", [])]:
            if not t:
                continue
            if " " in t or "-" in t or "." in t:
                phrases.add(t)
            if t == w["word"] or t not in exact:
                exact[t] = w
            nt = norm(t)
            if t == t.lower() or nt not in folded:
                folded[nt] = w
    stems: dict[str, dict] = {}
    for base_word, forms in IRREGULAR_FORMS.items():
        if base_word in folded:
            for f in forms.split():
                stems[f] = folded[base_word]

    specials = "|".join(re.escape(p) for p in sorted(phrases, key=lambda value: (-len(value), value)))
    pattern = re.compile(
        (f"(?:{specials})(?![a-z])|" if specials else "") + r"[A-Za-z]+(?:['’][A-Za-z]+)*",
        re.IGNORECASE,
    )

    def lemma(raw: str):
        t = norm(raw)
        hit = exact.get(raw) or exact.get(t) or folded.get(t) or stems.get(t)
        if hit:
            return hit
        base = re.sub(r"(n't|'re|'ll|'s|'m|'d|'ve)$", "", t)
        if base != t:
            hit2 = exact.get(base) or folded.get(base) or stems.get(base)
            if hit2:
                return hit2
        if len(base) < 3:
            return None
        cands: list[str] = []
        if base.endswith("ily") and len(base) > 4:
            cands.append(base[:-3] + "y")
        if base.endswith("ly") and len(base) > 3:
            cands.extend([base[:-2], base[:-2] + "e", base[:-1]])
        if re.search(r"(ied|ies)$", base):
            cands.append(base[:-3] + "y")
        if re.search(r"(ches|shes|sses|xes|oes)$", base):
            cands.append(base[:-2])
        if base.endswith("ves") and len(base) > 4:
            cands.extend([base[:-3] + "f", base[:-3] + "fe"])
        if base.endswith("s") and not base.endswith("ss"):
            cands.append(base[:-1])
        if re.search(r"(ing|ed|er|est|en|y)$", base):
            s = re.sub(r"(ing|ed|er|est|en|y)$", "", base)
            cands.extend([s, s + "e"])
            if s.endswith("i"):
                cands.append(s[:-1] + "y")
            if re.search(r"([bdfglmnprst])\1$", s):
                cands.append(s[:-1])
        for k in cands:
            if k in folded:
                return folded[k]
            if k in stems:
                return stems[k]
        return None

    return pattern, lemma


def chapter_english_corpus(ch: dict) -> str:
    parts: list[str] = []
    for p in ch["panels"]:
        for ln in p["lines"]:
            parts.append(ln["en"])
    for ex in ch["classic"]["excerpt"]:
        parts.append(ex["en"])
    for rk in ("round1", "round2", "round3"):
        for it in ch["drills"][rk]["items"]:
            parts.append(it["prompt"].replace("______", it["choices"][it["answer"]]))
    if "round4" in ch["drills"]:
        for it in ch["drills"]["round4"]["items"]:
            parts.append(it["prompt"].replace("______", it["accepted"][0]))
    for kv in ch["keyWords"]:
        parts.append(kv["phrase"])
    if "wordCluster" in ch:
        for wc in ch["wordCluster"]["words"]:
            parts.append(wc["headword"] + " " + wc["note"])
    parts.append(ch["speak"]["model"])
    return "\n".join(parts)


def detect_panel_boxes(path: Path) -> list[list[float]]:
    """Detect the 4 panel rectangles [x_pct, y_pct, w_pct, h_pct] in a 2x2 comic page."""
    with Image.open(path) as im:
        gray = np.asarray(im.convert("L"))
    h, w = gray.shape
    mid_x = int(np.argmax(gray[:, int(w * 0.46) : int(w * 0.54)].mean(axis=0)) + int(w * 0.46))
    mid_y = int(np.argmax(gray[int(h * 0.46) : int(h * 0.54), :].mean(axis=1)) + int(h * 0.46))

    quads = [
        (0, 0, mid_x, mid_y),
        (mid_x, 0, w, mid_y),
        (0, mid_y, mid_x, h),
        (mid_x, mid_y, w, h),
    ]
    boxes: list[list[float]] = []
    for x0, y0, x1, y1 in quads:
        sub = gray[y0:y1, x0:x1]
        dark_cols = np.where((sub < 210).mean(axis=0) > 0.15)[0]
        dark_rows = np.where((sub < 210).mean(axis=1) > 0.15)[0]
        if len(dark_cols) > 10 and len(dark_rows) > 10:
            px0 = x0 + int(dark_cols[0])
            px1 = x0 + int(dark_cols[-1]) + 1
            py0 = y0 + int(dark_rows[0])
            py1 = y0 + int(dark_rows[-1]) + 1
        else:
            px0, py0, px1, py1 = x0 + 18, y0 + 18, x1 - 12, y1 - 12
        boxes.append([
            round(px0 * 100.0 / w, 2),
            round(py0 * 100.0 / h, 2),
            round((px1 - px0) * 100.0 / w, 2),
            round((py1 - py0) * 100.0 / h, 2),
        ])
    return boxes


def encode_webp(path: Path, max_width: int, quality: int = 82) -> str:
    with Image.open(path) as img:
        img = img.convert("RGB")
        if img.width > max_width:
            new_h = round(img.height * max_width / img.width)
            img = img.resize((max_width, new_h), Image.Resampling.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="WEBP", quality=quality, method=5)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main() -> None:
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    book = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    moe_words = json.loads((LEX_DIR / "national.json").read_text(encoding="utf-8"))
    gloss = json.loads((LEX_DIR / "gloss.json").read_text(encoding="utf-8"))
    supp = json.loads((LEX_DIR / "supplement.json").read_text(encoding="utf-8"))
    lit_bundle = json.loads(LIT_LEX_PATH.read_text(encoding="utf-8"))

    ipa_db: dict[str, dict] = lit_bundle.get("ipaDb", {})

    irregulars = [
        {
            "word": r["word"],
            "past": r.get("past", ""),
            "participle": r.get("participle", ""),
            "note": r.get("note", ""),
        }
        for r in supp
        if r.get("group") == "不规则动词"
    ]

    words: list[dict] = []
    seen_heads: set[str] = set()
    for w in moe_words:
        hw = w["word"].lower()
        seen_heads.add(hw)
        for v in w.get("variants", []):
            if v:
                seen_heads.add(v.lower())
        meta_ipa = ipa_db.get(hw, {})
        words.append({
            **w,
            "tier": "primary" if w["primary"] else "middle",
            "gloss": gloss.get(w["word"], w["word"]),
            "ipa": meta_ipa.get("ipa", ""),
            "pos": meta_ipa.get("pos", ""),
            "where": [],
            "count": 0,
            "sightings": [],
        })

    next_id = 2001
    for s in supp:
        hw = s["word"].lower()
        if "gloss" not in s or hw in seen_heads:
            continue
        seen_heads.add(hw)
        words.append({
            "id": next_id,
            "word": s["word"],
            "display": s["word"],
            "primary": True,
            "tier": "supp",
            "group": s.get("group", "课标附表"),
            "gloss": s["gloss"],
            "ipa": ipa_db.get(hw, {}).get("ipa", ""),
            "pos": ipa_db.get(hw, {}).get("pos", ""),
            "variants": [],
            "where": [],
            "count": 0,
            "sightings": [],
        })
        next_id += 1

    for lw in lit_bundle.get("literaryWords", []):
        hw = lw["word"].lower()
        if hw in seen_heads:
            # Still enrich existing entry variants if needed
            continue
        seen_heads.add(hw)
        for v in lw.get("variants", []):
            seen_heads.add(v.lower())
        words.append({
            "id": next_id,
            "word": lw["word"],
            "display": lw.get("display", lw["word"]),
            "primary": False,
            "tier": lw.get("tier", "lit"),
            "gloss": lw["gloss"],
            "ipa": lw.get("ipa", ""),
            "pos": lw.get("pos", ""),
            "variants": lw.get("variants", []),
            "where": [],
            "count": 0,
            "sightings": [],
        })
        next_id += 1

    pattern, lemma = build_lemmatizer(words)
    word_by_id = {w["id"]: w for w in words}

    # Track MOE 1..1600 stats separately from extended literary entries
    chapter_moe_sets: dict[int, set[int]] = {}
    global_counts: Counter[int] = Counter()

    # Collect multi-context sentence sightings across panels & classic excerpts
    sightings_by_id: dict[int, list[dict]] = {w["id"]: [] for w in words}

    for ch in book["chapters"]:
        cnum = ch["num"]
        moe_set: set[int] = set()
        chapter_seen_words: set[int] = set()

        # First index story & classic sentences for authentic multi-context sightings
        story_sentences: list[tuple[str, str, str]] = []
        for p in ch["panels"]:
            for ln in p["lines"]:
                story_sentences.append((f"Ch {cnum:02d}·格{p['num']}", ln["en"], ln["zh"]))
        for ex in ch["classic"]["excerpt"]:
            story_sentences.append((f"Ch {cnum:02d}·原著", ex["en"], ex["zh"]))

        sighted_in_ch: set[int] = set()
        for src_label, en_txt, zh_txt in story_sentences:
            for m in pattern.finditer(en_txt):
                hit = lemma(m.group(0))
                if hit and hit["id"] not in sighted_in_ch:
                    sighted_in_ch.add(hit["id"])
                    if len(sightings_by_id[hit["id"]]) < 5:
                        sightings_by_id[hit["id"]].append({
                            "ch": cnum,
                            "src": src_label,
                            "form": m.group(0),
                            "en": en_txt,
                            "zh": zh_txt,
                        })

        # Full chapter corpus count
        corpus = chapter_english_corpus(ch)
        for m in pattern.finditer(corpus):
            hit = lemma(m.group(0))
            if hit:
                wid = hit["id"]
                chapter_seen_words.add(wid)
                global_counts[wid] += 1
                if wid <= 1600:
                    moe_set.add(wid)

        chapter_moe_sets[cnum] = moe_set
        for wid in chapter_seen_words:
            word_by_id[wid]["where"].append(f"c{cnum}")

    for w in words:
        wid = w["id"]
        w["count"] = global_counts[wid]
        w["sightings"] = sightings_by_id[wid]

    # Verify near-100% clickable token coverage on panels & classic excerpts
    unmatched_tokens: set[str] = set()
    for ch in book["chapters"]:
        for p in ch["panels"]:
            for ln in p["lines"]:
                for m in re.finditer(r"[A-Za-z]+(?:['’][A-Za-z]+)*", ln["en"]):
                    if not lemma(m.group(0)) and len(m.group(0)) > 2:
                        unmatched_tokens.add(m.group(0))
        for ex in ch["classic"]["excerpt"]:
            for m in re.finditer(r"[A-Za-z]+(?:['’][A-Za-z]+)*", ex["en"]):
                if not lemma(m.group(0)) and len(m.group(0)) > 2:
                    unmatched_tokens.add(m.group(0))
    assert not unmatched_tokens, f"Found unclickable story/excerpt words (>2 chars): {sorted(unmatched_tokens)}"

    for ch in book["chapters"]:
        wset = chapter_moe_sets[ch["num"]]
        prim = sum(1 for wid in wset if word_by_id[wid]["primary"])
        mid = len(wset) - prim
        recycled = sum(1 for wid in wset if len(word_by_id[wid]["where"]) >= 2)
        tense_hits = sum(len(ln.get("targets", [])) for p in ch["panels"] for ln in p["lines"]) + sum(
            len(ex.get("targets", [])) for ex in ch["classic"]["excerpt"]
        )
        round_keys = [rk for rk in ("round1", "round2", "round3", "round4") if rk in ch["drills"]]
        drill_count = sum(len(ch["drills"][rk]["items"]) for rk in round_keys)
        ch["stats"] = {
            "total": len(wset),
            "primary": prim,
            "middle": mid,
            "recycled": recycled,
            "tenseTargets": tense_hits,
            "drillCount": drill_count,
        }

    all_moe_used = set().union(*chapter_moe_sets.values())
    recycled_words = [
        (word_by_id[wid]["word"], global_counts[wid])
        for wid in all_moe_used
        if len(word_by_id[wid]["where"]) >= 2 and len(word_by_id[wid]["word"]) >= 3
    ]
    recycled_words.sort(key=lambda kv: (-kv[1], kv[0]))

    lexicon_summary = {
        "lexiconTotal": len(moe_words),
        "clickableTotal": len(words),
        "uniqueTotal": len(all_moe_used),
        "uniquePrimary": sum(1 for wid in all_moe_used if word_by_id[wid]["primary"]),
        "uniqueMiddle": sum(1 for wid in all_moe_used if not word_by_id[wid]["primary"]),
        "crossChapterWords": sum(1 for wid in all_moe_used if len(word_by_id[wid]["where"]) >= 2),
        "totalTokens": sum(global_counts[wid] for wid in all_moe_used),
        "topRecycled": recycled_words[:40],
    }

    export_json = {
        "meta": book["meta"],
        "styles": book.get("styles", []),
        "acts": book["acts"],
        "toc": book["toc"],
        "chapters": book["chapters"],
        "lexiconSummary": lexicon_summary,
    }
    OUT_JSON.write_text(json.dumps(export_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Load preserved Ning portraits for Style A (Jiangnan Girl Ning's Sketchbook)
    meadow_avatars: dict[str, str] = {}
    for key in ("01", "03", "05", "08"):
        ap = AVATARS_DIR / f"ning-{key}.webp"
        if ap.exists():
            meadow_avatars[key] = "data:image/webp;base64," + base64.b64encode(ap.read_bytes()).decode("ascii")

    html_chapters = []
    for ch in book["chapters"]:
        img_path = ASSETS_DIR / ch["imageFile"]
        assert img_path.exists(), f"Missing artwork: {img_path}"
        boxes = detect_panel_boxes(img_path)
        for line in [line for panel in ch["panels"] for line in panel["lines"]] + ch["classic"]["excerpt"]:
            line["marks"] = target_spans(line["en"], line["targets"])
        html_chapters.append({
            **ch,
            "panelBoxes": boxes,
            "timelineSvg": timeline_svg(ch["grammar"]["timelineType"]),
            "image": encode_webp(img_path, max_width=1248, quality=80),
        })

    cover_path = ASSETS_DIR / "cover.jpg"
    cover_uri = encode_webp(cover_path, max_width=900, quality=84) if cover_path.exists() else ""

    payload_obj = {
        "meta": book["meta"],
        "styles": book.get("styles", []),
        "meadowAvatars": meadow_avatars,
        "acts": book["acts"],
        "toc": book["toc"],
        "chapters": html_chapters,
        "words": words,
        "irregulars": irregulars,
        "chunks": lit_bundle.get("chunks", []),
        "contextGloss": lit_bundle.get("contextGloss", {}),
        "cover": cover_uri,
        "lexiconSummary": lexicon_summary,
    }

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    assert template.count("__COMIC_DATA__") == 1
    payload_str = json.dumps(payload_obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    OUT_HTML.write_text(licensed_html(template.replace("__COMIC_DATA__", payload_str)), encoding="utf-8")

    print(f"Built {OUT_HTML.name} ({OUT_HTML.stat().st_size / 1024:.1f} KB)")
    print(f"Built {OUT_JSON.name} ({OUT_JSON.stat().st_size / 1024:.1f} KB)")
    print("Lexicon summary:", json.dumps({k: v for k, v in lexicon_summary.items() if k != "topRecycled"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
