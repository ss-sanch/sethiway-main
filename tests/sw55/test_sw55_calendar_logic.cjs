#!/usr/bin/env node
/**
 * Offline Node logic test suite for SW-55 (Global Macro Calendar).
 *
 * Extracts the real calendar helper functions directly from sethimacro.html
 * and runs deterministic checks across sparse events, both edges, year rollover,
 * DST transitions, local midnight timezones, malformed payloads, invalid dates,
 * duplicates, outliers, and HTML escaping.
 *
 * Usage:
 *   node tests/sw55/test_sw55_calendar_logic.cjs
 */

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const REPO_ROOT = path.resolve(__dirname, "..", "..");
const HTML_PATH = path.join(REPO_ROOT, "sethimacro.html");
const FIXTURES = JSON.parse(
  fs.readFileSync(path.join(__dirname, "fixtures.json"), "utf8")
);

function extractCalendarModule(html) {
  const startMarker = "// SW55_CALENDAR_START";
  const endMarker = "// SW55_CALENDAR_END";
  const startIdx = html.indexOf(startMarker);
  const endIdx = html.indexOf(endMarker);
  if (startIdx === -1 || endIdx === -1 || endIdx <= startIdx) {
    throw new Error("Calendar markers (SW55_CALENDAR_START/END) not found in sethimacro.html");
  }
  const source = html.slice(startIdx, endIdx);
  const sandbox = {
    console,
    Date,
    Math,
    Number,
    String,
    Array,
    Object,
    Map,
    Set,
    RegExp,
    Intl,
    isNaN,
    isFinite,
    parseInt,
    window: {},
    document: { getElementById: () => null },
  };
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox, { filename: "sethimacro-calendar.js" });
  return sandbox;
}

const html = fs.readFileSync(HTML_PATH, "utf8");
const mod = extractCalendarModule(html);

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log(`[PASS] ${name}`);
}

const TODAY_DEC_22 = { year: 2026, month: 12, day: 22, isoDate: "2026-12-22", dayIndex: mod.calendarDayIndex(2026, 12, 22) };

test("parseCalendarDate preserves YYYY-MM-DD without timezone shift", () => {
  const d = mod.parseCalendarDate("2026-12-22");
  assert.deepEqual(
    { year: d.year, month: d.month, day: d.day, isoDate: d.isoDate },
    { year: 2026, month: 12, day: 22, isoDate: "2026-12-22" }
  );
  const dt = mod.parseCalendarDate("2026-12-23T00:15:00Z");
  assert.equal(dt.isoDate, "2026-12-23");
});

test("parseCalendarDate rejects impossible calendar dates and blanks", () => {
  assert.equal(mod.parseCalendarDate("2026-02-30"), null);
  assert.equal(mod.parseCalendarDate("2026-02-29"), null); // 2026 not leap year
  assert.notEqual(mod.parseCalendarDate("2024-02-29"), null); // 2024 is leap year
  assert.equal(mod.parseCalendarDate("2026-13-01"), null);
  assert.equal(mod.parseCalendarDate("2026-00-10"), null);
  assert.equal(mod.parseCalendarDate(""), null);
  assert.equal(mod.parseCalendarDate(null), null);
  assert.equal(mod.parseCalendarDate("not-a-date"), null);
});

test("getCalendarToday uses local calendar date at midnight boundaries", () => {
  // Construct local Date directly so it tests local year/month/day across any TZ.
  const localMidnight = new Date(2026, 11, 22, 0, 0, 0);
  const justBeforeMidnight = new Date(2026, 11, 22, 23, 59, 59);
  assert.equal(mod.getCalendarToday(localMidnight).isoDate, "2026-12-22");
  assert.equal(mod.getCalendarToday(justBeforeMidnight).isoDate, "2026-12-22");
});

test("calendarDayIndex yields exact integer deltas across UK/US DST transitions", () => {
  const springBefore = mod.calendarDayIndex(2026, 3, 28);
  const springAfter = mod.calendarDayIndex(2026, 3, 30);
  assert.equal(springAfter - springBefore, 2);

  const autumnBefore = mod.calendarDayIndex(2026, 10, 24);
  const autumnAfter = mod.calendarDayIndex(2026, 10, 26);
  assert.equal(autumnAfter - autumnBefore, 2);

  const dec31 = mod.calendarDayIndex(2026, 12, 31);
  const jan01 = mod.calendarDayIndex(2027, 1, 1);
  assert.equal(jan01 - dec31, 1);
});

test("formatCalendarDate shows UK short date and adds year on rollover", () => {
  const dec22 = mod.parseCalendarDate("2026-12-22");
  const jan01 = mod.parseCalendarDate("2027-01-01");
  assert.equal(mod.formatCalendarDate(dec22, false), "22 Dec");
  assert.equal(mod.formatCalendarDate(dec22, true), "22 Dec 2026");
  assert.equal(mod.formatCalendarDate(jan01, true), "1 Jan 2027");
});

test("normaliseCalendarEvents reclassifies stale buckets, deduplicates and counts skipped", () => {
  const model = mod.normaliseCalendarEvents(FIXTURES.yearRolloverAndBuckets, TODAY_DEC_22);
  assert.equal(model.skippedCount, 2); // 2026-02-30 and ""
  assert.equal(model.spansMultipleYears, true);
  assert.equal(model.outliers.length, 0);

  const byDate = new Map(model.groups.map((g) => [g.isoDate, g]));
  assert.equal(byDate.get("2026-12-21").bucket, "past");
  assert.equal(byDate.get("2026-12-22").bucket, "today");
  assert.equal(byDate.get("2026-12-22").items.length, 1); // deduplicated!
  assert.equal(byDate.get("2026-12-29").bucket, "future");
  assert.equal(byDate.get("2027-01-01").bucket, "future");
  assert.equal(byDate.get("2026-12-23").bucket, "future");

  // Chronological sorting preserved
  const offsets = model.groups.map((g) => g.dayOffset);
  for (let i = 1; i < offsets.length; i += 1) {
    assert.ok(offsets[i] > offsets[i - 1], `Expected strictly ascending day offsets, got ${offsets}`);
  }
});

test("year rollover on 2 January 2027 classifies 2026-12-31 as past with year shown", () => {
  const jan2 = { year: 2027, month: 1, day: 2, isoDate: "2027-01-02", dayIndex: mod.calendarDayIndex(2027, 1, 2) };
  const payload = {
    past: [{ date: "2026-12-31", release_id: 53 }],
    future: [{ date: "2027-01-05", release_id: 10 }],
  };
  const model = mod.normaliseCalendarEvents(payload, jan2);
  assert.equal(model.spansMultipleYears, true);
  assert.equal(model.groups[0].dayOffset, -2);
  assert.equal(model.groups[0].bucket, "past");
  assert.equal(model.groups[1].dayOffset, 3);
  assert.equal(model.groups[1].bucket, "future");
});

test("normaliseCalendarEvents handles empty and malformed payloads safely", () => {
  assert.equal(mod.normaliseCalendarEvents(null, TODAY_DEC_22).groups.length, 0);
  assert.equal(mod.normaliseCalendarEvents({}, TODAY_DEC_22).groups.length, 0);
  assert.equal(mod.normaliseCalendarEvents(FIXTURES.malformedPartial, TODAY_DEC_22).groups.length, 0);
  assert.equal(mod.normaliseCalendarEvents({ past: "bad", future: 42 }, TODAY_DEC_22).groups.length, 0);
});

test("normaliseCalendarEvents isolates extreme outliers beyond +/-120 days", () => {
  const model = mod.normaliseCalendarEvents(FIXTURES.outliers, TODAY_DEC_22);
  assert.equal(model.groups.length, 2); // 2026-12-19 and 2026-12-24
  assert.equal(model.outliers.length, 2); // 2024-01-10 and 2028-06-15
  assert.equal(model.outliers[0].isoDate, "2024-01-10");
  assert.equal(model.outliers[1].isoDate, "2028-06-15");
  assert.equal(model.spansMultipleYears, true);
});

test("computeCalendarLayout places ticks strictly linearly independent of event spacing", () => {
  const model = mod.normaliseCalendarEvents(FIXTURES.sparse, TODAY_DEC_22);
  const layout = mod.computeCalendarLayout(model.groups, TODAY_DEC_22);
  const byDate = new Map(layout.placedGroups.map((p) => [p.isoDate, p]));
  const px = layout.pxPerDay;
  assert.ok(px > 0);

  for (const p of layout.placedGroups) {
    assert.equal(p.tickX, layout.originX + p.dayOffset * px);
  }
  const dist14 = Math.abs(byDate.get("2026-12-08").tickX - layout.originX);
  const dist2p = Math.abs(byDate.get("2026-12-20").tickX - layout.originX);
  const dist2f = Math.abs(byDate.get("2026-12-24").tickX - layout.originX);
  const dist21 = Math.abs(byDate.get("2027-01-12").tickX - layout.originX);
  assert.equal(dist14 / dist2p, 7);
  assert.equal(dist21 / dist2f, 10.5);
  assert.ok(layout.axisLabels.some((l) => l.text === "1 Jan 2027"), "Expected 1 Jan 2027 rollover tick");
});

test("computeCalendarLayout separates dense adjacent clusters into non-overlapping lanes", () => {
  const model = mod.normaliseCalendarEvents(FIXTURES.denseCluster, TODAY_DEC_22);
  const layout = mod.computeCalendarLayout(model.groups, TODAY_DEC_22);
  assert.equal(layout.placedGroups.length, 6); // 20,21,22(2 grouped),23,24,25
  const byLane = new Map();
  for (const p of layout.placedGroups) {
    const key = `${p.side}:${p.lane}`;
    if (!byLane.has(key)) byLane.set(key, []);
    byLane.get(key).push(p);
  }
  for (const [key, items] of byLane.entries()) {
    items.sort((a, b) => a.tickX - b.tickX);
    for (let i = 1; i < items.length; i += 1) {
      const prevRight = items[i - 1].tickX + layout.cardWidth / 2;
      const currLeft = items[i].tickX - layout.cardWidth / 2;
      assert.ok(currLeft >= prevRight + 8, `Overlap in lane ${key}: ${prevRight} vs ${currLeft}`);
    }
  }
});

test("escapeCalendarHtml neutralises XSS payloads in ticker strings", () => {
  const escaped = mod.escapeCalendarHtml('<img src=x onerror="alert(1)"> & \'test\'');
  assert.equal(escaped, "&lt;img src=x onerror=&quot;alert(1)&quot;&gt; &amp; &#39;test&#39;");
});

test("27 Dec sits proportionally between sparse dates and reclassifies stale 24 Dec as past", () => {
  const dec27 = { year: 2026, month: 12, day: 27, isoDate: "2026-12-27", dayIndex: mod.calendarDayIndex(2026, 12, 27) };
  const modelCentered = mod.normaliseCalendarEvents(FIXTURES.sparseDec27, dec27);
  const layoutCentered = mod.computeCalendarLayout(modelCentered.groups, dec27);
  const byCentered = new Map(layoutCentered.placedGroups.map((p) => [p.isoDate, p]));
  assert.equal(Math.abs(byCentered.get("2026-12-13").tickX - layoutCentered.originX) / Math.abs(byCentered.get("2026-12-25").tickX - layoutCentered.originX), 7);
  assert.equal(Math.abs(byCentered.get("2027-01-17").tickX - layoutCentered.originX) / Math.abs(byCentered.get("2026-12-29").tickX - layoutCentered.originX), 10.5);
  assert.ok(layoutCentered.axisLabels.some((l) => l.text === "1 Jan 2027"));

  const modelStale = mod.normaliseCalendarEvents(FIXTURES.sparse, dec27);
  const byStale = new Map(modelStale.groups.map((g) => [g.isoDate, g]));
  assert.equal(byStale.get("2026-12-24").bucket, "past");
  assert.equal(byStale.get("2026-12-24").dayOffset, -3);
  assert.equal(byStale.get("2027-01-12").bucket, "future");
  assert.equal(byStale.get("2027-01-12").dayOffset, 16);
});

test("midnight rollover across 31 Dec 2026 -> 1 Jan 2027 shifts today and buckets cleanly", () => {
  const beforeMidnight = mod.getCalendarToday(new Date(2026, 11, 31, 23, 59, 59));
  const afterMidnight = mod.getCalendarToday(new Date(2027, 0, 1, 0, 0, 1));
  assert.equal(beforeMidnight.isoDate, "2026-12-31");
  assert.equal(afterMidnight.isoDate, "2027-01-01");

  const mBefore = mod.normaliseCalendarEvents(FIXTURES.yearEndRolloverSample, beforeMidnight);
  const mapBefore = new Map(mBefore.groups.map((g) => [g.isoDate, g]));
  assert.equal(mapBefore.get("2026-12-31").bucket, "today");
  assert.equal(mapBefore.get("2027-01-01").bucket, "future");

  const mAfter = mod.normaliseCalendarEvents(FIXTURES.yearEndRolloverSample, afterMidnight);
  const mapAfter = new Map(mAfter.groups.map((g) => [g.isoDate, g]));
  assert.equal(mapAfter.get("2026-12-31").bucket, "past");
  assert.equal(mapAfter.get("2026-12-31").dayOffset, -1);
  assert.equal(mapAfter.get("2027-01-01").bucket, "today");
  assert.equal(mapAfter.get("2027-01-01").dayOffset, 0);
});

test("formatEventLabel handles EARNINGS with missing ticker gracefully and darkColor exists", () => {
  assert.equal(mod.formatCalendarEventName({ release_id: "EARNINGS", ticker: "SYNA" }), "SYNA Earnings");
  assert.equal(mod.formatCalendarEventName({ release_id: "EARNINGS" }), "Company Earnings");
  assert.equal(mod.formatCalendarEventName({ release_id: 10 }), "US CPI");
  assert.equal(mod.formatCalendarEventName({ release_id: 9999 }), "Macro Release");
  const model = mod.normaliseCalendarEvents(FIXTURES.sparse, TODAY_DEC_22);
  assert.ok(model.groups[0].items[0].darkColor);
  assert.notEqual(model.groups[0].items[0].darkColor, model.groups[0].items[0].color);
});

console.log(`\nALL ${passed}/${passed} SW-55 calendar logic checks PASSED.`);
