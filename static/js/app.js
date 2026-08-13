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

  // Centre the calendar on the current hour — scrolling the grid's own box, so
  // the page itself stays where it is. On other weeks, start the view at 07:00
  // rather than at midnight.
  var scroller = document.querySelector("[data-week-scroll]");
  if (scroller) {
    var body = scroller.querySelector(".col-body");
    var head = scroller.querySelector(".col-head");
    if (body) {
      var headHeight = head ? head.offsetHeight : 0;
      var nowLine = scroller.querySelector(".now-line");
      var offset = nowLine
        ? (parseFloat(nowLine.style.top) / 100) * body.offsetHeight
        : (7 / 24) * body.offsetHeight;
      scroller.scrollTop = Math.max(0, headHeight + offset - scroller.clientHeight / 2);
    }
  }
})();
