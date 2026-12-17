// Both PDF and UI checks use the Chromium revision required by package-lock.json.
const locked = require('../package-lock.json').packages;
for (const name of ['playwright', 'playwright-core']) {
  if (require(name + '/package.json').version !== locked['node_modules/' + name].version) {
    throw new Error('Unexpected ' + name + ' version. Run ./build.sh to refresh dependencies.');
  }
}
const { chromium } = require('playwright');
const launchBrowser = () => chromium.launch({ headless: true });
module.exports = { launchBrowser };
