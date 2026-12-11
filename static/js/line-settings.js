(() => {
  const initialize = () => {
    const channel = document.getElementById('id_notification_channel');
    if (!channel || channel.dataset.lineInitialized) return;
    channel.dataset.lineInitialized = 'true';
    const fields = document.getElementById('user-line-fields');
    const telegram = document.querySelector('.telegram-card');
    const refresh = () => {
      const isLine = channel.value === 'LINE';
      fields.hidden = !isLine;
      if (telegram) telegram.hidden = isLine;
    };
    channel.addEventListener('change', refresh); refresh();
    const contacts = document.getElementById('id_line_contact');
    const identity = document.getElementById('id_line_user_id');
    const originalIdentity = identity.value;
    const selectContact = () => {
      const selected = contacts?.selectedOptions[0];
      identity.value = selected?.dataset.lineId || originalIdentity;
    };
    contacts?.addEventListener('change', selectContact);
    if (contacts && window.enhanceSearchableSelects) window.enhanceSearchableSelects(contacts.closest('.form-field'));
    // Keep current form values on an invalid POST; synchronize explicit changes only.
    const refreshContacts = document.getElementById('line-refresh-contacts');
    refreshContacts?.addEventListener('click', async () => {
      const result = document.getElementById('line-contacts-result');
      refreshContacts.disabled = true; result.textContent = 'กำลังอัปเดต…';
      try {
        const url = new URL(refreshContacts.dataset.url, window.location.origin);
        if (refreshContacts.dataset.userId) url.searchParams.set('user_id', refreshContacts.dataset.userId);
        const response = await fetch(url, {headers: {'Accept': 'application/json'}});
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error('contacts unavailable');
        const previous = contacts.value;
        while (contacts.options.length > 1) contacts.remove(1);
        data.contacts.forEach(contact => {
          const option = new Option(contact.label, String(contact.id));
          option.dataset.lineId = contact.line_user_id; contacts.add(option);
        });
        if ([...contacts.options].some(option => option.value === previous)) contacts.value = previous;
        else { contacts.value = ''; if (previous) identity.value = originalIdentity; }
        result.textContent = data.contacts.length ? `พบ ${data.contacts.length} บัญชี · เลือกชื่อให้ตรงแล้วกดบันทึก` : 'ยังไม่มีบัญชีใหม่ ให้ CEO เพิ่มเพื่อน OA แล้วอัปเดตอีกครั้ง';
      } catch { result.textContent = 'อัปเดตรายชื่อไม่สำเร็จ กรุณาลองใหม่'; }
      finally { refreshContacts.disabled = false; }
    });
    const button = document.getElementById('line-test-button');
    button.addEventListener('click', async () => {
      const result = document.getElementById('line-test-result');
      button.disabled = true; result.textContent = 'กำลังส่ง…';
      try {
        const response = await fetch(button.dataset.url, {
          method: 'POST',
          headers: {'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value, 'Accept': 'application/json'},
          body: new URLSearchParams({line_user_id: contacts?.selectedOptions[0]?.dataset.lineId || identity.value}),
        });
        const data = await response.json(); result.textContent = data.message || 'ส่งไม่สำเร็จ';
      } catch { result.textContent = 'ติดต่อระบบไม่สำเร็จ กรุณาลองใหม่'; }
      finally { button.disabled = false; }
    });
  };
  document.addEventListener('DOMContentLoaded', initialize);
  document.addEventListener('page:loaded', initialize);
  initialize();
})();
