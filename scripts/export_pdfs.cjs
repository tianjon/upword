// Render each sheet as one A4 page. Record print coordinates for the PDF's internal links.
const { launchBrowser } = require('./browser.cjs');
const { pathToFileURL } = require('url');
const { resolve } = require('path');
const fs = require('fs');

async function render(browser, job) {
  const page = await browser.newPage({ viewport: { width: 1240, height: 1754 } });
  try {
    await page.emulateMedia({ media: 'print' });
    await page.goto(pathToFileURL(resolve(job.html)).href);
    const { links, errors, count } = await page.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map(img => img.decode()));
      const errors = [...document.fonts].filter(f => f.status === 'error').map(f => f.family);
      const links = [];
      const sheets = [...document.querySelectorAll('.sheet')];
      sheets.forEach((sheet, page) => {
        const r = sheet.getBoundingClientRect();
        const name = sheet.dataset.label;
        if (sheet.scrollHeight > sheet.clientHeight + 1 || sheet.scrollWidth > sheet.clientWidth + 1) {
          errors.push(name + ' content exceeds A4');
        }
        const footer = sheet.querySelector('footer');
        if (footer && footer.getBoundingClientRect().bottom > r.bottom - parseFloat(getComputedStyle(sheet).paddingBottom) + 1) {
          errors.push(name + ' content enters the bottom margin');
        }
        for (const el of sheet.querySelectorAll('*')) {
          if (!el.clientWidth || el.classList.contains('frame-art') || el.tagName === 'IMG') continue;
          if (el.scrollWidth > el.clientWidth + 2) errors.push(name + ' width overflow: ' + el.className);
        }
        for (const el of sheet.querySelectorAll('[data-page]')) {
          const target = Number(el.dataset.page) - 1;
          const b = el.getBoundingClientRect();
          const rect = [(b.left-r.left)/r.width, (r.bottom-b.bottom)/r.height,
                        (b.right-r.left)/r.width, (r.bottom-b.top)/r.height];
          if (!sheets[target] || target === page || rect.some(v => v < 0 || v > 1)) {
            errors.push(name + ' invalid target ' + target);
          }
          links.push({ page, target, rect });
        }
      });
      return {links, errors, count:sheets.length};
    });
    if (errors.length || (job.pages && job.pages !== count)) {
      throw new Error(job.html + ', ' + count + ' pages. ' + errors.join(', '));
    }
    if (job.links) fs.writeFileSync(job.links, JSON.stringify(links));
    await page.pdf({
      path: resolve(job.pdf), format: 'A4', printBackground: true, preferCSSPageSize: true
    });
  } finally {
    await page.close();
  }
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await launchBrowser();
  try {
    for (const job of jobs) await render(browser, job);
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
