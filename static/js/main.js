document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var message = form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  var flashes = document.querySelectorAll(".flash");
  if (flashes.length) {
    window.setTimeout(function () {
      flashes.forEach(function (flash) {
        flash.style.transition = "opacity 0.4s ease";
        flash.style.opacity = "0";
        window.setTimeout(function () {
          flash.remove();
        }, 400);
      });
    }, 4500);
  }

  document.querySelectorAll("img").forEach(function (img) {
    img.addEventListener("error", function () {
      img.style.opacity = "0.25";
    });
  });
});
