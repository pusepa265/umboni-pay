document.addEventListener("DOMContentLoaded", function ^(^) {
  const logoUrl = "/static/umboni-logo.png";
  let icon = document.querySelector('link[rel~="icon"]');
  if (!icon) {
    icon = document.createElement("link");
    icon.rel = "icon";
    document.head.appendChild(icon);
  }
  icon.type = "image/png";
  icon.href = logoUrl;
  const brandLink = document.querySelector("header a, nav a, .navbar-brand, .brand");
  if (!brandLink) return;
  brandLink.classList.add("umboni-brand");
  brandLink.innerHTML =
    '<span class="umboni-brand-frame"><img src="/static/umboni-logo.png" alt="umboni pay logo"></span>' +
    '<span class="umboni-brand-label">umboni pay</span>';
  const img = brandLink.querySelector("img");
  if (img) {
    img.addEventListener("error", function () {
      const frame = brandLink.querySelector(".umboni-brand-frame");
      if (frame) frame.style.display = "none";
    });
  }
});
