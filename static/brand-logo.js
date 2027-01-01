document.addEventListener("DOMContentLoaded", function () {
  const logoUrl = "/static/umboni-logo.png?v=4";
  document.querySelectorAll("link[rel~=icon]").forEach(function (el) { el.remove(); });
  const icon = document.createElement("link"); icon.rel = "icon"; icon.type = "image/png"; icon.href = logoUrl; document.head.appendChild(icon);
  const targets = document.querySelectorAll("header a, nav a, .navbar-brand, .brand, .admin-brand, .sidebar-brand, [data-brand]");
  targets.forEach(function (el) {
    if (el.querySelector(".umboni-brand-frame")) return;
    const text = (el.textContent || "").trim().toLowerCase();
    if (!text && !el.closest("header, nav, .navbar, .sidebar")) return;
    if (text && !text.includes("umboni") && !text.includes("admin") && !el.matches(".navbar-brand, .brand, .admin-brand, .sidebar-brand")) return;
    el.classList.add("umboni-brand");
    el.innerHTML = "\x3cspan class="umboni-brand-frame"\x3e\x3cimg src="" + logoUrl + "" alt="umboni pay logo"\x3e\x3c/span\x3e\x3cspan class="umboni-brand-label"\x3eumboni pay\x3c/span\x3e";
    const img = el.querySelector("img");
    if (img) { img.addEventListener("error", function () { img.src = "/static/umboni-logo.png"; }); }
  });
});
