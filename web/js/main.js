/* Wires the tabs together and starts everything. */
(function () {
  function showView(name) {
    document.body.dataset.view = name;
    document.querySelectorAll(".view").forEach(function (v) { v.classList.toggle("active", v.id === "view-" + name); });
    document.querySelectorAll(".tab").forEach(function (t) { t.classList.toggle("active", t.dataset.view === name); });
    if (name === "lab") Q.lab.loadCircuits();
  }
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".tab").forEach(function (t) {
      t.addEventListener("click", function () { showView(t.dataset.view); });
    });
    Q.stage.init();
    Q.lab.init();
    Q.intro.play();
  });
})();
