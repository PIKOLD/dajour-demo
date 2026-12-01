(() => {
  const root = document.querySelector('.studio');
  const menu = root.querySelector('.studio-menu');
  const salon = root.querySelector('.studio-salon');
  const list = root.querySelector('.studio-list');
  const tabs = root.querySelector('.studio-tabs');
  const search = root.querySelector('input');
  let selected = CATS[0];

  function render() {
    const words = norm(search.value).split(/\s+/).filter(Boolean);
    const rows = SV.filter(s => words.length
      ? words.every(w => norm([s.name,s.cat,s.group].join(' ')).includes(w))
      : s.cat === selected);
    list.replaceChildren();
    tabs.hidden = !!words.length;
    for (const btn of tabs.children) btn.setAttribute('aria-pressed',String(btn.dataset.category === selected));
    if (!rows.length) { list.textContent = 'Ничего не найдено. Попробуйте другое название.'; return; }
    const groups = new Map();
    for (const row of rows) {
      const key = words.length ? row.cat : row.group || 'Основные услуги';
      if (!groups.has(key)) groups.set(key,[]);
      groups.get(key).push(row);
    }
    for (const [name, services] of groups) {
      const section = document.createElement('details');
      section.open = list.childElementCount === 0 || !!words.length;
      const heading = document.createElement('summary');
      heading.textContent = name;
      const count = document.createElement('small'); count.textContent = services.length;
      heading.append(count); section.append(heading);
      for (const s of services) {
        const button = document.createElement('button');
        button.className = 'studio-service';
        const label = document.createElement('strong'); label.textContent = s.name.replace(/^[•\s]+/,'');
        const info = document.createElement('small'); info.textContent = [dur(s.minutes),price(s.price)].filter(Boolean).join(' · ');
        const arrow = document.createElement('span'); arrow.textContent = 'Выбрать время ↗';
        button.append(label,info,arrow);
        button.onclick = () => openBooking(s.id);
        section.append(button);
      }
      list.append(section);
    }
  }
  for (const cat of CATS) {
    const btn = document.createElement('button'); btn.dataset.category = cat;
    btn.textContent = names[cat] || META[cat]?.[0] || cat;
    btn.onclick = () => { selected = cat; render(); btn.scrollIntoView({block:'nearest',inline:'nearest'}); };
    tabs.append(btn);
  }
  root.querySelectorAll('[data-view]').forEach(btn => btn.onclick = () => {
    if (btn.dataset.view === 'gift') { openGift(); return; }
    const showSalon = btn.dataset.view === 'salon';
    menu.hidden = showSalon; salon.hidden = !showSalon;
    root.querySelectorAll('[aria-pressed][data-view]').forEach(b => b.setAttribute('aria-pressed',String(b === btn)));
    window.scrollTo(0,0);
  });
  salon.querySelector('button').onclick = () => openBooking();
  search.oninput = render;
  render();
})();
