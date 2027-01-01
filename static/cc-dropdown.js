document.addEventListener("DOMContentLoaded", function() {
  const d = document.getElementById("ccDropdown");
  const t = document.getElementById("ccTrigger");
  const m = document.getElementById("ccMenu");
  const h = document.getElementById("countryCodeInput");
  const f = document.getElementById("ccSelectedFlag");
  const s = document.getElementById("ccSelectedText");
  if (!d) return;
  t.addEventListener("click", function() {
    const open = !m.hidden;
    m.hidden = open;
    t.setAttribute("aria-expanded", String(!open));
  });
  m.querySelectorAll("li").forEach(function(li) {
    li.addEventListener("click", function() {
      h.value = li.dataset.code;
      f.src = li.dataset.flag;
      s.textContent = li.dataset.label;
      m.hidden = true;
      t.setAttribute("aria-expanded", "false");
    });
  });
  document.addEventListener("click", function(e) {
    if (!d.contains(e.target)) { m.hidden = true; t.setAttribute("aria-expanded", "false"); }
  });
});
