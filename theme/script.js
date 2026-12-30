// three small behaviours; the site works without them.

// 1. the "menu" button on phones
(function () {
  var toggle = document.querySelector(".menu-toggle");
  var nav = document.getElementById("nav");
  if (!toggle || !nav) return;
  toggle.addEventListener("click", function () {
    var open = nav.classList.toggle("open");
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  });
})();

// 2. the email button. the address is never written out whole in the page
//    (which is what spam harvesters look for); it is put together only
//    when a person clicks.
(function () {
  var buttons = document.querySelectorAll("[data-u][data-d]");
  for (var i = 0; i < buttons.length; i++) {
    buttons[i].addEventListener("click", function () {
      var user = this.getAttribute("data-u");
      var domain = this.getAttribute("data-d");
      window.location.href = "mailto:" + user + String.fromCharCode(64) + domain;
    });
  }
})();

// 3. the "bib" buttons on the publications page: show or hide the BibTeX
//    entry, and copy it.
(function () {
  var toggles = document.querySelectorAll(".bib-toggle");
  for (var i = 0; i < toggles.length; i++) {
    toggles[i].addEventListener("click", function () {
      var panel = document.getElementById(this.getAttribute("aria-controls"));
      var open = panel.hidden;
      panel.hidden = !open;
      this.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }
  var copies = document.querySelectorAll(".bib-copy");
  for (var k = 0; k < copies.length; k++) {
    copies[k].addEventListener("click", function () {
      var button = this;
      var code = button.parentNode.querySelector("code");
      var done = function () {
        button.textContent = "copied";
        setTimeout(function () { button.textContent = "copy"; }, 1500);
      };
      var selectIt = function () {   // if copying is blocked, select the text instead
        var range = document.createRange();
        range.selectNodeContents(code);
        var selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
      };
      try {
        navigator.clipboard.writeText(code.textContent).then(done, selectIt);
      } catch (error) {
        selectIt();
      }
    });
  }
})();
