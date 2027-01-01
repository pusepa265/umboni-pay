document.addEventListener("DOMContentLoaded", function () {
  const logoUrl = "/static/umboni-logo.png?v=3";
  let icon = document.querySelector("link[rel~=icon]");
  if (!icon) { icon = document.createElement("link"); icon.rel = "icon"; document.head.appendChild(icon); }
  icon.type = "image/png"; icon.href = logoUrl;
  const targets = document.querySelectorAll("header a, nav a, .navbar-brand, .brand, .admin-brand, .sidebar-brand, [data-brand]");
  targets.forEach(function (brandLink) {
    if (brandLink.querySelector(".umboni-brand-frame")) return;
    const text = (brandLink.textContent || "").trim().toLowerCase();
    if (!text && !brandLink.closest("header, nav, .navbar, .sidebar")) return;
    if (text && !text.includes("umboni") && !text.includes("admin") && !brandLink.matches(".navbar-brand, .brand, .admin-brand, .sidebar-brand")) return;
    brandLink.classList.add("umboni-brand");
    brandLink.innerHTML = "\x3cspan class="umboni-brand-frame"\x3e\x3cimg src="" + logoUrl + "" alt="umboni pay logo"\x3e\x3c/span\x3e\x3cspan class="umboni-brand-label"\x3eumboni pay\x3c/span\x3e";
    const img = brandLink.querySelector("img");
    if (img) { img.addEventListener("error", function () { img.src = "/static/umboni-logo.png"; }); }
  });
});
