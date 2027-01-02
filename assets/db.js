/* LotterySpeed draw database search (TD 2027-01-01).
   Reads the game's published history JSON; no backend.
   Query: a date (2026-12-31 or 2026-12), a draw number, or
   one/more numbers separated by spaces/commas (all must appear). */
(function () {
  "use strict";
  document.querySelectorAll(".lotto-db").forEach(function (box) {
    var input = box.querySelector("input");
    var button = box.querySelector("button");
    var out = box.querySelector(".db-results");
    var url = box.getAttribute("data-history");
    var L = {
      loading: box.getAttribute("data-loading") || "Loading…",
      none: box.getAttribute("data-none") || "No matching draws.",
      found: box.getAttribute("data-found") || "{n} draw(s) found",
      date: box.getAttribute("data-date") || "Date",
      draw: box.getAttribute("data-draw") || "Draw",
      numbers: box.getAttribute("data-numbers") || "Numbers"
    };
    var draws = null;
    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
      });
    }
    function numbersOf(d) {
      var parts = [];
      (d.rounds || []).forEach(function (r) {
        var main = (r.main || []).join(" - ");
        var extra = (r.extra || []).join(", ");
        parts.push(main + (extra ? " + " + extra : ""));
      });
      if (d.extra_text) parts.push(d.extra_text);
      return parts.join(" · ");
    }
    function allNumbers(d) {
      var set = {};
      (d.rounds || []).forEach(function (r) {
        (r.main || []).concat(r.extra || []).forEach(function (n) {
          set[Number(n)] = true;
        });
      });
      return set;
    }
    function render(list) {
      if (!list.length) { out.innerHTML = "<p class='meta'>" + esc(L.none) + "</p>"; return; }
      var rows = list.slice(0, 100).map(function (d) {
        return "<tr><td>" + esc(d.date || "") + "</td><td class='num'>" +
          esc(d.draw_no == null ? "" : d.draw_no) + "</td><td>" +
          esc(numbersOf(d)) + "</td></tr>";
      }).join("");
      out.innerHTML = "<p class='meta'>" +
        esc(L.found.replace("{n}", list.length)) + "</p>" +
        "<div class='table-wrap db-table'><table><thead><tr><th>" +
        esc(L.date) + "</th><th class='num'>" + esc(L.draw) +
        "</th><th>" + esc(L.numbers) + "</th></tr></thead><tbody>" +
        rows + "</tbody></table></div>";
    }
    function search() {
      var q = (input.value || "").trim();
      if (!draws) { out.innerHTML = "<p class='meta'>" + esc(L.loading) + "</p>"; return; }
      if (!q) { render(draws); return; }
      var nums = q.split(/[\s,;]+/).filter(Boolean);
      var isDate = /^\d{4}(-\d{2}){0,2}$/.test(q);
      var list = draws.filter(function (d) {
        if (isDate) return String(d.date || "").indexOf(q) === 0;
        if (nums.length === 1 && String(d.draw_no) === q) return true;
        var set = allNumbers(d);
        return nums.every(function (n) { return set[Number(n)]; });
      });
      render(list);
    }
    fetch(url).then(function (r) { return r.json(); }).then(function (data) {
      draws = Array.isArray(data) ? data : (data.draws || data.history || []);
      render(draws);
    }).catch(function () {
      out.innerHTML = "<p class='meta'>" + esc(L.none) + "</p>";
    });
    button.addEventListener("click", search);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); search(); }
    });
  });
})();
