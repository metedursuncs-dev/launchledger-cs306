// LaunchLedger client-side behaviour: form validation, modal filling, delete confirmation.
(function () {
  "use strict";

  // 1) Validate inputs in the browser before they reach the server.
  document.querySelectorAll("form.needs-validation").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
        var firstInvalid = form.querySelector(":invalid");
        if (firstInvalid) firstInvalid.focus();
      }
      form.classList.add("was-validated");
    });
  });

  // 2) One modal per page serves both "Add" and "Edit".
  //    The button that opens it carries data-action, data-title and data-values (JSON).
  document.querySelectorAll(".modal[data-record-form]").forEach(function (modal) {
    modal.addEventListener("show.bs.modal", function (event) {
      var trigger = event.relatedTarget;
      if (!trigger || !trigger.dataset.action) return;
      var form = modal.querySelector("form");
      var values = JSON.parse(trigger.dataset.values || "{}");

      form.reset();
      form.classList.remove("was-validated");
      form.action = trigger.dataset.action;
      modal.querySelector(".modal-title").textContent = trigger.dataset.title || "";
      var submit = modal.querySelector("[type=submit]");
      if (submit && trigger.dataset.submit) submit.textContent = trigger.dataset.submit;

      Array.prototype.forEach.call(form.elements, function (el) {
        if (!el.name || el.name === "next" || !(el.name in values)) return;
        var v = values[el.name];
        if (el.type === "radio") {
          el.checked = String(v) === el.value;
        } else if (el.type === "checkbox") {
          el.checked = Array.isArray(v) ? v.map(String).indexOf(el.value) !== -1 : !!v;
        } else {
          el.value = v === null || v === undefined ? "" : v;
        }
      });

      // Elements that only make sense when editing (or only when adding).
      var editing = trigger.dataset.mode === "edit";
      modal.querySelectorAll("[data-edit-only]").forEach(function (el) { el.hidden = !editing; });
      modal.querySelectorAll("[data-add-only]").forEach(function (el) { el.hidden = editing; });
    });
    modal.addEventListener("shown.bs.modal", function () {
      var first = modal.querySelector("input:not([type=hidden]):not([readonly]), select, textarea");
      if (first) first.focus();
    });
  });

  // 3) Every delete goes through one confirmation dialog.
  var confirmModal = document.getElementById("confirmDelete");
  if (confirmModal) {
    confirmModal.addEventListener("show.bs.modal", function (event) {
      var trigger = event.relatedTarget;
      confirmModal.querySelector("form").action = trigger.dataset.action;
      confirmModal.querySelector("[data-name]").textContent = trigger.dataset.name;
      confirmModal.querySelector("[data-consequence]").textContent =
        trigger.dataset.consequence || "This can't be undone.";
      confirmModal.querySelector("[data-confirm-label]").textContent =
        trigger.dataset.confirmLabel || "Delete";
    });
  }

  // 4) Success messages fade on their own; errors stay until dismissed.
  document.querySelectorAll(".flash-stack .alert-success").forEach(function (alert) {
    setTimeout(function () {
      bootstrap.Alert.getOrCreateInstance(alert).close();
    }, 5000);
  });
})();
