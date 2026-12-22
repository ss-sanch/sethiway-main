// SW-50: Offline layout test runner
// 
// Executes all SW-50 layout checks for SethiStock and SethiMacro
// Provides pass/fail summary and limitations
//
// Usage: node tests/sw50/run-sw50.cjs

'use strict';
const { execSync } = require('node:child_process');
const path = require('node:path');

console.log('\n========================================');
console.log('  SW-50 Offline Layout Tests');
console.log('  SethiStock & SethiMacro UI Checks');
console.log('========================================\n');

const testsDir = path.join(__dirname);
const testFiles = [
    'test-stock-layout.cjs',
    'test-macro-layout.cjs'
];

let totalPassed = 0;
let totalFailed = 0;
const results = [];

for (const testFile of testFiles) {
    const testPath = path.join(testsDir, testFile);
    console.log(`\n>>> Running ${testFile}...\n`);
    
    try {
        execSync(`node "${testPath}"`, { 
            cwd: path.resolve(__dirname, '../..'),
            stdio: 'inherit'
        });
        results.push({ file: testFile, passed: true });
        totalPassed++;
    } catch (e) {
        results.push({ file: testFile, passed: false });
        totalFailed++;
    }
}

// Summary
console.log('\n========================================');
console.log('  SW-50 Summary');
console.log('========================================\n');

console.log(`Tests run: ${testFiles.length}`);
console.log(`Passed: ${totalPassed}`);
console.log(`Failed: ${totalFailed}\n`);

if (totalFailed === 0) {
    console.log('Result: PASS - All static layout checks passed\n');
} else {
    console.log('Result: FAIL - Some checks failed\n');
}

console.log('--- Limitations ---\n');
console.log('1. These are static HTML/CSS analysis tests, not browser rendering tests');
console.log('2. Actual layout measurements require a browser (Chromium not available)');
console.log('3. Manual verification required at 320px, 390px, 1440px widths');
console.log('4. Watchlist clipping tests check for CSS patterns, not actual rendering');
console.log('5. Heading centre measurements require visual inspection before/after expansion');
console.log('6. Chart overflow and plot alignment need browser verification');
console.log('7. Synthetic data used: no real quotes or live data');

console.log('\n--- Recommended Manual Checks ---\n');
console.log('SethiStock:');
console.log('  - Load with 30 watchlist items, verify no clipped tickers');
console.log('  - Switch between Save/Key stats/Technicals/Risk tabs');
console.log('  - Check chart height and Insights panel height across tabs');
console.log('  - Verify no clipped controls at 320px, 390px, 1440px');
console.log('\nSethiMacro:');
console.log('  - Verify heading centres beside text panels');
console.log('  - Click "Read more" and verify layout stays centred');
console.log('  - Check plots are centred within cards');
console.log('  - Verify no page overflow at narrow widths');
console.log('  - Check axis labels, units and dates are preserved');

console.log('\n========================================\n');

process.exit(totalFailed > 0 ? 1 : 0);