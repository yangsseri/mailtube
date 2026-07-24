(function () {
  "use strict";
  var card = document.getElementById("searchCard");
  var toggle = document.getElementById("searchToggle");
  if (card && toggle) {
    toggle.addEventListener("click", function () {
      var collapsed = card.classList.toggle("is-collapsed");
      toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });
  }
  var form = document.getElementById("searchForm");
  if (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector("button[type=submit]");
      if (button) { button.disabled = true; button.textContent = "검색 중..."; }
    });
  }
  var tabs = document.querySelectorAll(".content-tab");
  var panels = document.querySelectorAll(".tab-panel");
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      var name = tab.getAttribute("data-tab");
      tabs.forEach(function (item) { item.classList.toggle("active", item === tab); });
      panels.forEach(function (panel) { panel.classList.toggle("active", panel.getAttribute("data-panel") === name); });
    });
  });
})();
(function () {
  "use strict";
  var loadButton = document.getElementById("loadExternalImages");
  var frame = document.getElementById("mailHtmlFrame");
  if (loadButton && frame) {
    loadButton.addEventListener("click", function () {
      var src = new URL(frame.src, window.location.href);
      src.searchParams.set("external", "1");
      frame.src = src.toString();
      loadButton.disabled = true;
      loadButton.textContent = "외부 이미지 로드됨";
    });
  }
})();
