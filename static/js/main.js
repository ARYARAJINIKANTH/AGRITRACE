/* AgriTrace — main.js
   UI helpers: mobile nav, sidebar toggle, and Light/Dark/Liquid Glass theme switcher. */

(function () {
  var VALID_THEMES = { light: true, dark: true, glass: true };

  function syncChartDefaults(theme) {
    if (!window.Chart) return;
    var isDark = theme === "dark" || theme === "glass";
    window.Chart.defaults.color = isDark ? "#cfe6d8" : "#4b5548";
    window.Chart.defaults.borderColor = isDark
      ? "rgba(255, 255, 255, 0.12)"
      : "rgba(0, 0, 0, 0.08)";

    if (window.Chart.instances) {
      Object.keys(window.Chart.instances).forEach(function (id) {
        var chart = window.Chart.instances[id];
        if (chart && typeof chart.update === "function") {
          chart.update("none");
        }
      });
    }
  }

  function applyTheme(theme) {
    var next = VALID_THEMES[theme] ? theme : "light";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("agritrace-theme", next);
    } catch (e) {}

    document.querySelectorAll("[data-set-theme]").forEach(function (btn) {
      var active = btn.getAttribute("data-set-theme") === next;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });

    syncChartDefaults(next);
  }

  document.addEventListener("DOMContentLoaded", function () {
    /* Initialize theme switcher state + Chart.js defaults */
    var currentTheme = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(currentTheme);

    document.querySelectorAll("[data-set-theme]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyTheme(btn.getAttribute("data-set-theme"));
      });
    });

    /* Mobile navigation toggle (landing page) */
    var navToggle = document.getElementById("navToggle");
    var navLinks = document.getElementById("navLinks");
    if (navToggle && navLinks) {
      navToggle.addEventListener("click", function () {
        var isOpen = navLinks.classList.toggle("open");
        navToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      });

      navLinks.addEventListener("click", function (event) {
        if (event.target.tagName === "A") {
          navLinks.classList.remove("open");
        }
      });
    }

    /* Dashboard sidebar toggle (mobile) */
    var sidebarToggle = document.getElementById("sidebarToggle");
    var sidebar = document.getElementById("sidebar");
    if (sidebarToggle && sidebar) {
      sidebarToggle.addEventListener("click", function () {
        sidebar.classList.toggle("open");
      });
    }

    /* Placeholder sidebar links: stop the "#" jump */
    document.querySelectorAll('.side-link[aria-disabled="true"]').forEach(function (link) {
      link.addEventListener("click", function (event) {
        event.preventDefault();
      });
    });
  });
})();
