"use strict";
(async () => {
  const source = "https://raw.githubusercontent.com/khushalr/Treasury-Yield-Curve-Factor-Research-and-a-Relative-Value-Trading-Framework/tenor-data/snapshot.json";
  const embedded = document.getElementById("data");
  const fallback = JSON.parse(embedded.textContent);
  const status = document.getElementById("sync");
  const cancel = new AbortController();
  const timer = setTimeout(() => cancel.abort(), 7000);
  const dates = ["cmt", "fed", "notes"];
  const validDate = s => /^\d{4}-\d{2}-\d{2}$/.test(s);
  try {
    const response = await fetch(source, {credentials:"omit", referrerPolicy:"no-referrer",
      signal:cancel.signal, cache:"no-cache"});
    if (!response.ok) throw Error("Snapshot unavailable");
    const data = await response.json();
    if (data.quotes.length || data.meta.quotes ||
        !Number.isInteger(data.meta.active_notes) ||
        !dates.every(k=>validDate(data.meta.dates[k]) &&
           data.meta.dates[k]>=fallback.meta.dates[k]) ||
        !["cmt","fed"].every(k=>data[k].length===504 &&
          data[k].at(-1).day===data.meta.dates[k] &&
          data[k].every(row=>validDate(row.day) && row.zero.length===9 && row.zero.every(Number.isFinite))) ||
        !Object.values(data.notes).every(([a,b,c])=>validDate(a)&&validDate(b)&&Number.isFinite(c))) {
      throw Error("Snapshot failed validation");
    }
    // Only the bundled, explicitly hypothetical practice rows are shown.
    data.demo = fallback.demo;
    embedded.textContent = JSON.stringify(data);
    status.hidden = true;
    if (Date.now()-Date.parse(data.meta.dates.cmt)>7*86400000) {
      status.textContent="The most recent Treasury observation is over a week old. Check the dates before using the results.";
      status.hidden=false;
    }
  } catch {
    status.textContent="Could not check for updates. Using the saved Treasury data through "+fallback.meta.dates.cmt+" and Fed data through "+fallback.meta.dates.fed+".";
  } finally {
    clearTimeout(timer);
  }
  /*desk.js*/
})();
