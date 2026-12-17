const { launchBrowser } = require('./browser.cjs');
const { pathToFileURL } = require('url');
const { resolve } = require('path');
const assert = require('assert');
const fs = require('fs');
const root = resolve(__dirname, '..');
const output = resolve(root, process.env.UPWORD_OUTPUT || 'output');
const book = JSON.parse(fs.readFileSync(resolve(output, 'Comic-Tenses.json'), 'utf8'));
const sizes = [1440, 1320, 1024, 820, 768, 390, 340, 320];

(async () => {
  const browser = await launchBrowser();
  const errors = [];
  try {
    const page = await browser.newPage({ offline: true, viewport: { width: 1320, height: 880 } });
    page.on('pageerror', err => errors.push(String(err)));
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
    page.on('request', r => { if (r.url().startsWith('http')) errors.push('Unexpected remote request: ' + r.url()); });
    page.setDefaultTimeout(8000);

    const startUrl = pathToFileURL(resolve(output, 'START.html')).href;
    await page.goto(startUrl);
    for (const vw of sizes) {
      await page.setViewportSize({ width: vw, height: 860 });
      const stOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
      assert.strictEqual(stOverflow, false, `START.html overflow at ${vw}px`);
      if (vw === 1320) await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/start-1300.png') });
      if (vw === 390) await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/start-390.png') });
    }
    await page.setViewportSize({ width: 1320, height: 880 });
    assert(await page.locator('.cover-box img').evaluate(async el => { await el.decode(); return el.naturalWidth > 0; }), 'START cover image should decode');
    const pdfHrefs = await page.locator('a[href^="pdf/"]').evaluateAll(els => Array.from(new Set(els.map(e => e.getAttribute('href')))));
    assert.strictEqual(pdfHrefs.length, 5, 'START.html should link all 5 unique PDFs');

    const url = pathToFileURL(resolve(output, 'Comic-Tenses.html')).href;
    const targetLinks = await page.locator('.ix-row').evaluateAll(nodes => nodes.map(el => el.href));
    assert.strictEqual(targetLinks.length, 16);
    assert.deepStrictEqual(targetLinks, book.chapters.map(c => url + '#ch-' + String(c.num).padStart(2, '0')));
    await page.goto(url);

    // 1. Verify Chapter 1 initial load: Style A banner, single-panel crops, Panel 4 cliffhanger locked
    const h1 = await page.locator('h1').textContent();
    assert.strictEqual(h1.trim(), '钟表绅士的每一天', 'Unexpected Ch1 title');
    assert((await page.locator('#styleBanner').textContent()).includes('宁宁和乔乔的手账'), 'Expected Style A on Ch1');
    assert.strictEqual(await page.locator('#panels .panel-crop').count(), 3, 'Panels 1..3 should show cropped single panels while Panel 4 is locked');
    assert(await page.locator('.cliff-gate').isVisible(), 'Panel 4 cliffhanger blind-box should be visible initially');
    await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/comic-ch01-desktop.png') });

    // Unlock Panel 4 cliffhanger and verify all 4 single-panel crops + >200 clickable words
    await page.locator('[data-cliff-pick="0"]').click();
    assert.strictEqual(await page.locator('#panels .panel-crop').count(), 4, 'All 4 single panels should be visible after cliffhanger guess');
    const wordCount = await page.locator('.word').count();
    assert(wordCount > 200, `Expected >200 clickable words in Ch1, got ${wordCount}`);
    const tenseHits = await page.locator('.tense-hit').count();
    assert(tenseHits >= 20, `Expected >=20 highlighted tense hits in Ch1, got ${tenseHits}`);

    // Test single-sentence Peek translation toggle
    const firstPeek = page.locator('#panels [data-peek]').first();
    await firstPeek.click();
    assert.strictEqual(await firstPeek.getAttribute('aria-pressed'), 'true', 'Per-sentence Peek should toggle translation');

    // 2. Test clicking a literary word ("servant") -> 100% clickable + sightings + bookmark + dictionary
    const servantWord = page.locator('#panels .word', { hasText: 'servant' }).first();
    await servantWord.click();
    assert(await page.locator('#quick').isVisible(), 'Quick popup should open for literary word servant');
    assert((await page.locator('#qsights').textContent()).includes('书中例句'), 'Quick popup should display sentence sightings');
    await page.locator('#saveWord').click();
    await page.locator('#lookUp').click();
    assert(await page.locator('#dictionary').isVisible(), 'Dictionary modal should open');
    await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/comic-dict.png') });
    await page.keyboard.press('Escape');

    // 3. Reading notes are optional and do not appear in the table of contents.
    assert.strictEqual(await page.locator('#ratingBox').isVisible(), false);
    await page.locator('.optional-rating summary').click();
    await page.locator('#ratingBox [data-rate-val="4"]').click();
    await page.locator('#ratingBox [data-rate-tag="画风很美"]').click();
    await page.locator('#openStyleLab').click();
    assert(await page.locator('#styleModal').isVisible(), 'Style Scoreboard modal should open');
    assert((await page.locator('#reportPreview').inputValue()).includes('宁宁和乔乔的手账　平均 4.0 / 4 分'), 'Report should aggregate rating');
    await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/comic-style-lab.png') });
    await page.keyboard.press('Escape');

    // 4. Test Full 16-Chapter TOC modal -> Jump to Ch 16 (Style D Director) -> Test ZPD nudge & Round 4 typed production
    await page.locator('#openLibrary').click();
    assert(await page.locator('#library').isVisible(), 'TOC modal should open');
    const tocItems = await page.locator('.toc-item.ready').count();
    assert.strictEqual(tocItems, 16, `Expected 16 ready TOC entries, got ${tocItems}`);
    await page.locator('[data-go-ch="16"]').click();
    assert.strictEqual((await page.locator('h1').textContent()).trim(), '钟声敲响十二点之前');
    assert((await page.locator('#styleBanner').textContent()).includes('导演手记'), 'Expected Style D on Ch16');

    // Test Round 4 constructive typed production
    await page.locator('#drillsBox [data-round="round4"]').click();
    await page.locator('[data-prod-in="c16-r4-1"]').fill('had left');
    await page.locator('[data-prod-check="c16-r4-1"]').click();
    assert((await page.locator('#drillsBox').textContent()).includes('拼写与时态正确'), 'Round 4 typed production should validate answer');
    await page.locator('#drillsBox').scrollIntoViewIfNeeded();
    await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/comic-ch16-drills.png') });

    // 5. Test Spaced Flashback Modal
    await page.locator('#openFlashback').click();
    assert(await page.locator('#flashModal').isVisible(), 'Flashback modal should open');
    await page.keyboard.press('Escape');

    // 6. Switch Act via Act bar (Act II -> Ch 07 Witty style) + test mobile viewports (390px and 340px)
    await page.locator('#actTabs [data-act="act2"]').click();
    await page.locator('#quickTabs [data-ch="7"]').click();
    assert.strictEqual((await page.locator('h1').textContent()).trim(), '白兔突然跑过的时候');
    for (const vw of sizes) {
      await page.setViewportSize({ width: vw, height: 844 });
      await page.waitForTimeout(120);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
      assert.strictEqual(overflow, false, `Viewport ${vw}px should not horizontally overflow`);
      if (vw === 390) {
        await page.screenshot({ path: resolve(root, 'tmp/pdfs/web/comic-ch07-mobile.png') });
      }
    }

    // 7. Exercise all direct links in the published offline index with stored progress already set.
    await page.goto(startUrl);
    await page.locator('.ix-row').nth(13).click();
    await page.waitForURL(targetLinks[13]);
    assert.strictEqual(await page.locator('h1').textContent(), book.chapters[13].title);
    await page.locator('#bilingual').click();
    await page.locator('#textsize').click();
    await page.locator('#textsize').click();
    await page.locator('#highlightBtn').click();
    assert(await page.locator('.hl-off').count() === 1);
    await page.locator('#highlightBtn').click();
    for (const ch of book.chapters) {
      await page.goto(targetLinks[ch.num - 1]);
      await page.waitForFunction(title => document.querySelector('h1')?.textContent === title, ch.title);
      if (await page.locator('[data-cliff-pick="skip"]').count()) {
        await page.locator('[data-cliff-pick="skip"]').click();
      }
      assert.strictEqual(await page.locator('.panel-crop').count(), 4);
      assert.strictEqual(await page.locator('#panels .en-line').count(), ch.panels.flatMap(p => p.lines).length);
      assert.deepStrictEqual(await page.locator('#panels .en-line').allTextContents(), ch.panels.flatMap(p => p.lines.map(l => l.en)));
      assert.strictEqual(await page.locator('#timelineSvg svg').count(), 1);
      assert.strictEqual(await page.locator('.optional-rating').getAttribute('open'), null);
      await page.evaluate(async () => Promise.all([...document.images].filter(x => x.src).map(x => x.decode())));
      for (const vw of [320, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width: vw, height: 900 });
        const problem = await page.evaluate(() => {
          const root = document.documentElement;
          const labels = [...document.querySelectorAll('#timelineSvg svg>text')].map(t => t.getBoundingClientRect()).sort((a,b)=>a.left-b.left);
          const collides = labels.some((v,i) => i && labels[i-1].right > v.left);
          return [root.scrollWidth - window.innerWidth, collides];
        });
        assert(problem[0] <= 1, 'Horizontal overflow ' + JSON.stringify([ch.num, vw, problem]));
        assert(!problem[1], 'Timeline label overlap ' + JSON.stringify([ch.num,vw]));
      }
    }
    await page.locator('#prev').click();
    assert.strictEqual(page.url(), targetLinks[14]);
    await page.reload();
    assert.strictEqual(await page.locator('h1').textContent(), book.chapters[14].title);
    await page.locator('#openStyleLab').click();
    assert((await page.locator('#reportPreview').inputValue()).includes('画风很美'));
    await page.keyboard.press('Escape');
    assert.strictEqual(errors.length, 0, 'Console/page errors found: ' + errors.join('; '));
    console.log('ALL BROWSER E2E TESTS PASSED!', { wordCount, tenseHits, tocItems });
  } finally {
    await browser.close();
  }
})();
