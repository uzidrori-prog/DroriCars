/* Small progressive enhancements. Everything works without JS. */
(function () {
  "use strict";

  // Mobile navigation toggle.
  var toggle = document.querySelector("[data-nav-toggle]");
  var nav = document.querySelector("[data-nav]");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Confirm before deleting a booking.
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  });

  // Quick-duration buttons on the booking form: set "end" from "start".
  var quick = document.querySelector("[data-quick]");
  if (quick) {
    var start = document.getElementById("start");
    var end = document.getElementById("end");
    quick.querySelectorAll("button[data-minutes]").forEach(function (button) {
      button.addEventListener("click", function () {
        if (!start || !start.value) return;
        var from = new Date(start.value);
        if (isNaN(from.getTime())) return;
        from.setMinutes(from.getMinutes() + parseInt(button.getAttribute("data-minutes"), 10));
        end.value = toLocalInput(from);
      });
    });

    // Keep "end" after "start" while typing.
    if (start && end) {
      start.addEventListener("change", function () {
        if (!start.value || !end.value) return;
        if (new Date(end.value) <= new Date(start.value)) {
          var from = new Date(start.value);
          from.setHours(from.getHours() + 2);
          end.value = toLocalInput(from);
        }
      });
    }
  }

  function toLocalInput(date) {
    var pad = function (n) { return String(n).padStart(2, "0"); };
    return (
      date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) +
      "T" + pad(date.getHours()) + ":" + pad(date.getMinutes())
    );
  }

  // If "now" sits below the fold, bring it into view once on load.
  var nowLine = document.querySelector(".now-line");
  if (nowLine) {
    var box = nowLine.getBoundingClientRect();
    if (box.top > window.innerHeight * 0.8) {
      window.scrollBy({ top: box.top - window.innerHeight * 0.45, behavior: "auto" });
    }
  }
})();
