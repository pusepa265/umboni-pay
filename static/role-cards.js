document.addEventListener("DOMContentLoaded", function^(^) {
  const s = document.querySelector('select[name="role"]');
  if (!s || document.getElementById("roleCards")) return;
  const ic = {
    buyer: '<svg viewBox="0 0 24 24"><path d="M6 7h12l-1 12H7L6 7z"/><path d="M9 7V5a3 3 0 0 1 6 0v2"/></svg>',
    seller: '<svg viewBox="0 0 24 24"><path d="M3 9l2-4h14l2 4"/><path d="M4 9h16v10H4z"/><path d="M9 19v-6h6v6"/></svg>',
    carrier: '<svg viewBox="0 0 24 24"><path d="M1 7h13v10H1z"/><path d="M14 11h5l3 3v3h-8z"/><circle cx="6.5" cy="18" r="2"/><circle cx="18.5" cy="18" r="2"/></svg>'
  };
  const c = document.createElement("div");
  c.className = "role-cards";
  c.id = "roleCards";
  const cards = Array.from(s.options).map(o => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "role-card";
    btn.dataset.value = o.value;
    btn.innerHTML = (ic[o.value.toLowerCase()] || ic.buyer) + "^<span^>" + o.textContent.trim() + "^</span^>";
    btn.addEventListener("click", () => {
      s.value = o.value;
      s.dispatchEvent(new Event("change", { bubbles: true }));
      sync();
    });
    c.appendChild(btn);
    return btn;
  });
  function sync() {
    cards.forEach(btn => btn.classList.toggle("is-selected", btn.dataset.value === s.value));
  }
  s.classList.add("role-select-hidden");
  s.insertAdjacentElement("afterend", c);
  sync();
});
