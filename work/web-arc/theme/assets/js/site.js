(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") {
      fn();
    } else {
      document.addEventListener("DOMContentLoaded", fn);
    }
  }

  initTheme();

  ready(function () {
    startSort();
    startFilter();
    startLightbox();
    startShortcuts();
  });

  function initTheme() {
    var root = document.documentElement;
    var button = document.querySelector(".theme-toggle");
    if (!button) return;

    var modes = ["auto", "light", "dark"];
    var labels = { auto: "Automatisch", light: "Hell", dark: "Dunkel" };
    var icons = {
      auto: button.querySelector(".icon-auto"),
      light: button.querySelector(".icon-light"),
      dark: button.querySelector(".icon-dark")
    };
    var stored = null;
    try { stored = localStorage.getItem("arc-theme"); } catch (error) { stored = null; }
    var mode = modes.indexOf(stored) === -1 ? "auto" : stored;

    function apply(next) {
      mode = next;
      if (mode === "auto") {
        root.removeAttribute("data-theme");
        try { localStorage.removeItem("arc-theme"); } catch (error) {}
      } else {
        root.setAttribute("data-theme", mode);
        try { localStorage.setItem("arc-theme", mode); } catch (error) {}
      }
      Object.keys(icons).forEach(function (key) {
        if (!icons[key]) return;
        if (key === mode) {
          icons[key].removeAttribute("hidden");
        } else {
          icons[key].setAttribute("hidden", "");
        }
      });
      button.setAttribute("data-mode", mode);
      button.setAttribute("aria-label", "Darstellung: " + labels[mode]);
      button.setAttribute("title", "Darstellung: " + labels[mode]);
    }

    apply(mode);
    button.addEventListener("click", function () {
      apply(modes[(modes.indexOf(mode) + 1) % modes.length]);
    });
  }

  function startSort() {
    var list = document.querySelector(".chapter-list");
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-sort]"));
    if (!list || !buttons.length) return;

    var rows = Array.prototype.slice.call(list.querySelectorAll(".chapter-row"));
    var original = rows.slice();

    function setPressed(mode) {
      buttons.forEach(function (button) {
        button.setAttribute("aria-pressed",
          button.getAttribute("data-sort") === mode ? "true" : "false");
      });
    }

    function apply(mode, persist) {
      var ordered = mode === "chrono"
        ? rows.slice().sort(function (a, b) {
            var left = Number(a.getAttribute("data-number")) || 9999;
            var right = Number(b.getAttribute("data-number")) || 9999;
            return left - right ||
              a.getAttribute("data-name").localeCompare(b.getAttribute("data-name"), "de");
          })
        : original.slice();
      ordered.forEach(function (row) { list.appendChild(row); });
      setPressed(mode);
      if (persist) {
        try { localStorage.setItem("arc-sort", mode); } catch (error) {}
      }
    }

    var stored = null;
    try { stored = localStorage.getItem("arc-sort"); } catch (error) { stored = null; }
    apply(stored === "chrono" ? "chrono" : "alpha", false);

    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        apply(button.getAttribute("data-sort"), true);
      });
    });
  }

  function startFilter() {
    var input = document.querySelector("[data-filter]");
    if (!input) return;

    var rows = Array.prototype.slice.call(document.querySelectorAll(".chapter-row"));
    var empty = document.querySelector("[data-empty]");

    function apply() {
      var term = input.value.trim().toLowerCase();
      var visible = 0;

      rows.forEach(function (row) {
        var match = !term || row.getAttribute("data-search").indexOf(term) !== -1;
        row.classList.toggle("is-hidden", !match);
        if (match) visible += 1;
      });

      if (empty) empty.hidden = visible > 0;
    }

    input.addEventListener("input", apply);
  }

  function startLightbox() {
    var dialog = document.querySelector("dialog.lightbox");
    if (!dialog) return;

    var image = dialog.querySelector("img");
    var close = dialog.querySelector(".close");
    var caption = dialog.querySelector(".lightbox-caption");

    document.addEventListener("click", function (event) {
      var button = event.target.closest(".shot-button");
      if (!button) return;
      event.preventDefault();
      image.src = button.getAttribute("data-full");
      image.alt = button.querySelector("img").alt;
      var figure = button.closest("figure");
      var text = figure ? figure.querySelector("figcaption") : null;
      if (caption) caption.textContent = text ? text.textContent.trim() : "";
      if (typeof dialog.showModal === "function") {
        dialog.showModal();
      } else {
        window.open(button.getAttribute("data-full"), "_blank");
      }
    });

    if (close) close.addEventListener("click", function () { dialog.close(); });
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) dialog.close();
    });
  }

  function startShortcuts() {
    document.addEventListener("keydown", function (event) {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      var tag = document.activeElement.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      var input = document.querySelector("[data-filter]");
      if (!input) return;
      event.preventDefault();
      input.focus();
    });
  }
})();
