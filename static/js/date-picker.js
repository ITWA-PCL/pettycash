(() => {
  const monthNames = ['มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน', 'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม'];
  let active = null;
  const parse = value => {
    const match = value.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    if (!match) return null;
    const day = Number(match[1]), month = Number(match[2]), year = Number(match[3]);
    const date = new Date(year, month - 1, day);
    return year >= 1000 && date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? date : null;
  };
  const format = date => `${String(date.getDate()).padStart(2, '0')}/${String(date.getMonth() + 1).padStart(2, '0')}/${date.getFullYear()}`;
  const initialize = () => document.querySelectorAll('input.date-display-input').forEach(input => {
    if (input.dataset.dateReady) return;
    input.dataset.dateReady = 'true';
    input.placeholder = 'dd/mm/yyyy'; input.inputMode = 'numeric';
    input.pattern = '[0-9]{2}/[0-9]{2}/[0-9]{4}';
    const normalize = () => {
      const iso = input.value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
      if (iso) input.value = `${iso[3]}/${iso[2]}/${iso[1]}`;
      else if (/^\d{8}$/.test(input.value)) input.value = `${input.value.slice(0, 2)}/${input.value.slice(2, 4)}/${input.value.slice(4)}`;
    };
    const validate = () => {
      normalize(); input.setCustomValidity(input.value && !parse(input.value) ? 'กรุณาระบุวันที่เป็น วัน/เดือน/ปี ค.ศ. เช่น 09/12/2026' : '');
    };
    normalize();
    const control = document.createElement('div'); control.className = 'date-input-control';
    input.before(control); control.append(input);
    const button = document.createElement('button'); button.type = 'button'; button.className = 'date-calendar-button';
    const caption = input.closest('.form-field, .table-filter-field, label')?.querySelector('label')?.textContent.trim() || 'วันที่';
    button.setAttribute('aria-label', `เลือก${caption}จากปฏิทิน`); button.setAttribute('aria-expanded', 'false');
    button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="5" width="14" height="15" rx="2"/><path d="M8 3v4m8-4v4M5 10h14"/></svg>';
    const panel = document.createElement('div'); panel.className = 'date-calendar-popover'; panel.hidden = true;
    panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'เลือกวันที่ วัน/เดือน/ปี ค.ศ.');
    control.append(button, panel);
    const today = new Date(); let viewed = new Date(today.getFullYear(), today.getMonth(), 1);
    const close = () => { panel.hidden = true; button.setAttribute('aria-expanded', 'false'); if (active?.control === control) active = null; };
    const choose = date => {
      input.value = date ? format(date) : ''; input.setCustomValidity('');
      input.dispatchEvent(new Event('change', {bubbles: true})); close(); input.focus();
    };
    const makeButton = (text, handler, label) => {
      const node = document.createElement('button'); node.type = 'button'; node.textContent = text;
      if (label) node.setAttribute('aria-label', label);
      node.addEventListener('click', event => {event.preventDefault(); event.stopPropagation(); handler();}); return node;
    };
    const render = () => {
      panel.replaceChildren();
      const head = document.createElement('div'); head.className = 'date-calendar-head';
      const title = document.createElement('span'); title.textContent = `${monthNames[viewed.getMonth()]} ${viewed.getFullYear()}`;
      head.append(makeButton('‹', () => {viewed = new Date(viewed.getFullYear(), viewed.getMonth() - 1, 1); render();}, 'เดือนก่อน'),
        title, makeButton('›', () => {viewed = new Date(viewed.getFullYear(), viewed.getMonth() + 1, 1); render();}, 'เดือนถัดไป'));
      const week = document.createElement('div'); week.className = 'date-calendar-week';
      ['อา', 'จ', 'อ', 'พ', 'พฤ', 'ศ', 'ส'].forEach(day => {const span = document.createElement('span'); span.textContent = day; week.append(span);});
      const days = document.createElement('div'); days.className = 'date-calendar-days';
      for (let i = 0; i < viewed.getDay(); i++) days.append(document.createElement('span'));
      const selected = parse(input.value);
      for (let day = 1; day <= new Date(viewed.getFullYear(), viewed.getMonth() + 1, 0).getDate(); day++) {
        const date = new Date(viewed.getFullYear(), viewed.getMonth(), day);
        const node = makeButton(String(day), () => choose(date), format(date));
        node.classList.toggle('is-selected', Boolean(selected && format(selected) === format(date)));
        node.classList.toggle('is-today', format(today) === format(date)); days.append(node);
      }
      const footer = document.createElement('div'); footer.className = 'date-calendar-footer';
      footer.append(makeButton('วันนี้', () => choose(today)));
      if (!input.required) footer.append(makeButton('ล้างวันที่', () => choose(null)));
      panel.append(head, week, days, footer);
    };
    button.addEventListener('click', () => {
      if (!panel.hidden) {close(); return;}
      active?.close(); validate(); const selected = parse(input.value);
      if (selected) viewed = new Date(selected.getFullYear(), selected.getMonth(), 1);
      render(); panel.hidden = false; button.setAttribute('aria-expanded', 'true');
      // Keep calendars usable on narrow filter fields and mobile screens.
      const rect = control.getBoundingClientRect(), width = panel.getBoundingClientRect().width;
      panel.style.left = `${Math.max(16 - rect.left, Math.min(0, innerWidth - 16 - rect.left - width))}px`;
      active = {control, close};
    });
    input.addEventListener('input', () => {normalize(); input.setCustomValidity('');});
    input.addEventListener('blur', validate); input.addEventListener('change', validate);
    input.form?.addEventListener('reset', () => {close(); queueMicrotask(() => {input.setCustomValidity(''); normalize();});});
  });
  document.addEventListener('click', event => {if (active && !active.control.contains(event.target)) active.close();});
  document.addEventListener('keydown', event => {if (event.key === 'Escape' && active) active.close();});
  document.addEventListener('DOMContentLoaded', initialize); document.addEventListener('page:loaded', initialize); initialize();
})();
