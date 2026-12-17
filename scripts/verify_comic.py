"""Verify content integrity, 4 interleaved styles, balanced drills, constructive production, and 100% clickable lexicon for Comic English Tenses."""
from __future__ import annotations

import json
from collections import Counter

from grammar_marks import target_spans

from paths import ROOT, OUTPUT

BOOK = json.loads((ROOT / "data/comic-tenses/book.json").read_text(encoding="utf-8"))
EXPORT = json.loads((OUTPUT / "Comic-Tenses.json").read_text(encoding="utf-8"))
LEX = {
    t.lower(): w
    for w in json.loads((ROOT / "data/lexicon/national.json").read_text(encoding="utf-8"))
    for t in [w["word"], *w.get("variants", [])]
    if t
}
HTML = (OUTPUT / "Comic-Tenses.html").read_text(encoding="utf-8")


def main() -> None:
    assert EXPORT["toc"] == BOOK["toc"]
    assert EXPORT["meta"] == BOOK["meta"]
    assert [(c["num"], c["title"]) for c in EXPORT["chapters"]] == [
        (c["num"], c["title"]) for c in BOOK["chapters"]
    ]
    assert len(BOOK["acts"]) == 4, "Expected 4 acts"
    assert len(BOOK.get("styles", [])) == 4, "Expected 4 interleaved framing styles"
    style_ids = {s["id"] for s in BOOK["styles"]}
    assert style_ids == {"sketchbook", "detective", "witty", "director"}

    assert len(BOOK["toc"]) == 16, "Expected 16 TOC chapters"
    assert [t["num"] for t in BOOK["toc"]] == list(range(1, 17)), "TOC numbering must be 1..16"
    assert [t["num"] for t in BOOK["toc"] if t["ready"]] == list(range(1, 17)), "All 16 chapters should be marked ready"
    assert len(BOOK["chapters"]) == 16, f"Expected all 16 chapters, got {len(BOOK['chapters'])}"
    assert [c["num"] for c in BOOK["chapters"]] == list(range(1, 17)), "Chapters must be ordered 1..16"

    valid_timelines = {
        "habit", "truth", "now-vs-habit", "stative",
        "past", "past_did", "past_interrupt", "past_parallel",
        "future_will", "future_going", "future_clause", "past_future",
        "perfect_result", "perfect_duration", "past_vs_perfect", "past_perfect_all",
    }

    style_counter: Counter[str] = Counter()
    ans_counter: Counter[int] = Counter()

    for ch in BOOK["chapters"]:
        n = ch["num"]
        assert len(ch["panels"]) == 4, f"Ch {n} must have 4 comic panels"
        assert (ROOT / "assets/comic-tenses" / ch["imageFile"]).exists(), f"Missing image for Ch {n}"
        classic = ch["classic"]
        for field in ("workZh", "workEn", "authorEn", "year", "chapterRef", "licenseNote"):
            assert classic.get(field), f"Ch {n} missing attribution: {field}"
        assert len(ch["classic"]["excerpt"]) >= 2, f"Ch {n} needs at least 2 classic excerpt paragraphs"
        assert ch["grammar"]["timelineType"] in valid_timelines, f"Ch {n} invalid timelineType: {ch['grammar']['timelineType']}"

        # Verify interleaved styleGuide, Panel 4 cliffhanger, L1 bridge, and classic skeleton
        sg = ch.get("styleGuide", {})
        assert sg.get("styleId") in style_ids, f"Ch {n} missing valid styleId"
        style_counter[sg["styleId"]] += 1

        cf = ch.get("cliffhanger", {})
        assert len(cf.get("choices", [])) == 2 and cf.get("answer") in (0, 1), f"Ch {n} invalid cliffhanger"
        assert ch.get("l1Bridge", {}).get("cnHabit"), f"Ch {n} missing l1Bridge"
        assert len(ch["classic"].get("skeleton", {}).get("slots", [])) >= 2, f"Ch {n} missing classic skeleton"

        # Check word boundaries and ordering, not just substring containment.
        lines = [ln for p in ch["panels"] for ln in p["lines"]] + ch["classic"]["excerpt"]
        for line in lines:
            target_spans(line["en"], line.get("targets", []))
        assert ch["title"] == BOOK["toc"][n - 1]["title"]

        # Verify 3-round MC drills + Round 4 constructive typed production drills
        seen_ids: set[str] = set()
        for rk, expected_count in [("round1", 4), ("round2", 3), ("round3", 3)]:
            items = ch["drills"][rk]["items"]
            assert len(items) == expected_count, f"Ch {n} {rk} expected {expected_count} items"
            for it in items:
                assert it["id"] not in seen_ids, f"Duplicate drill id {it['id']}"
                seen_ids.add(it["id"])
                assert len(it["choices"]) == 3, f"{it['id']} must have 3 choices"
                assert 0 <= it["answer"] < 3, f"{it['id']} answer out of range"
                ans_counter[it["answer"]] += 1
                assert "______" in it["prompt"], f"{it['id']} missing blank"
                assert it["why"].strip() and it["hint"].strip(), f"{it['id']} missing why/hint"

        r4 = ch["drills"].get("round4", {}).get("items", [])
        assert len(r4) == 3, f"Ch {n} round4 expected 3 constructive production items"
        for it in r4:
            assert it["id"] not in seen_ids, f"Duplicate round4 id {it['id']}"
            seen_ids.add(it["id"])
            assert "______" in it["prompt"] and it.get("accepted"), f"{it['id']} invalid production item"

        # Verify curated keyWords and wordCluster all exist in the official MOE 1,600 lexicon
        assert len(ch["keyWords"]) == 10, f"Ch {n} should have 10 keyWords"
        for kv in ch["keyWords"]:
            assert kv["word"].lower() in LEX, f"Ch {n} keyWord '{kv['word']}' is NOT in MOE national.json"
        wc_words = ch.get("wordCluster", {}).get("words", [])
        assert len(wc_words) == 8, f"Ch {n} should have 8 thematic wordCluster items"
        for wc in wc_words:
            assert wc["headword"].lower() in LEX, f"Ch {n} cluster word '{wc['headword']}' NOT in MOE national.json"

    # Each of the 4 styles must appear in exactly 4 chapters
    assert all(style_counter[sid] == 4 for sid in style_ids), f"Unbalanced styles: {style_counter}"
    # No option index in the 160 MC drills should exceed 38% (eliminates the old 66.3% Option-B bias!)
    assert all(45 <= ans_counter[i] <= 60 for i in (0, 1, 2)), f"Option position bias detected: {ans_counter}"

    # Verify build outputs
    assert "__COMIC_DATA__" not in HTML, "Unreplaced template token in Comic-Tenses.html"
    assert "data:image/webp;base64," in HTML, "Expected embedded WebP comic artwork in HTML"
    ls = EXPORT["lexiconSummary"]
    assert ls["uniqueTotal"] >= 750, f"Expected >=750 MOE words across 16 chapters, got {ls['uniqueTotal']}"
    assert ls["uniqueMiddle"] >= 400, f"Expected >=400 middle-school MOE words, got {ls['uniqueMiddle']}"
    assert ls["crossChapterWords"] >= 450, f"Expected >=450 cross-chapter recycled words, got {ls['crossChapterWords']}"

    print("ALL STATIC VERIFICATIONS PASSED (FULL 16 CHAPTERS · 4 INTERLEAVED STYLES · 208 DRILLS)!")
    print(f"  Style balance: {dict(style_counter)} | MC Answer balance: {dict(ans_counter)}")
    print(f"  MOE Unique Words: {ls['uniqueTotal']} (Primary {ls['uniquePrimary']} + Middle {ls['uniqueMiddle']}) | Total Clickable Entries: {ls['clickableTotal']}")
    print(f"  Cross-Chapter Recycled Words: {ls['crossChapterWords']} | Total MOE Token Occurrences: {ls['totalTokens']}")


if __name__ == "__main__":
    main()
