(function () {
  "use strict";

  var root = document.documentElement;
  var THEME_KEY = "adi-theme";

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    try { localStorage.setItem(THEME_KEY, theme); } catch (e) {}
  }

  var toggle = document.getElementById("themeToggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
    });
  }

  // Sidebar seluler
  var menuToggle = document.getElementById("menuToggle");
  var sidebar = document.getElementById("sidebar");
  var overlay = document.getElementById("sidebarOverlay");

  function closeSidebar() {
    if (sidebar) { sidebar.classList.remove("is-open"); }
    if (overlay) { overlay.hidden = true; }
  }

  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", function () {
      var open = sidebar.classList.toggle("is-open");
      if (overlay) { overlay.hidden = !open; }
    });
  }
  if (overlay) { overlay.addEventListener("click", closeSidebar); }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { closeSidebar(); }
  });

  // Tutup toast
  document.querySelectorAll(".toast-close").forEach(function (button) {
    button.addEventListener("click", function () {
      var toast = button.closest(".toast");
      if (toast) { toast.remove(); }
    });
  });

  // Konfirmasi aksi destruktif
  document.querySelectorAll("[data-confirm]").forEach(function (element) {
    element.addEventListener("submit", function (event) {
      if (!window.confirm(element.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  });

  // Tampilkan nama berkas yang dipilih
  document.querySelectorAll("input[type=file][data-filename-target]").forEach(function (input) {
    input.addEventListener("change", function () {
      var target = document.querySelector(input.getAttribute("data-filename-target"));
      if (target) {
        target.textContent = input.files && input.files.length ? input.files[0].name : "Belum ada berkas dipilih";
      }
    });
  });
})();