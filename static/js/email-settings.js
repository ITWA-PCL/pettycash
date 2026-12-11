(() => {
  const settingsForm = document.querySelector('#email-settings-form');
  const testForm = document.querySelector('#email-test-form');
  if (!settingsForm || !testForm) return;
  if (window.enhanceSearchableSelects) window.enhanceSearchableSelects(document.querySelector('.email-bottom-grid'));
  let dirty = false;
  settingsForm.addEventListener('input', () => {
    dirty = true;
    document.querySelector('#email-unsaved-note').hidden = false;
    testForm.querySelector('button[type="submit"]').disabled = true;
  });
  testForm.addEventListener('submit', event => {
    if (dirty) { event.preventDefault(); return; }
    const button = testForm.querySelector('button[type="submit"]');
    button.disabled = true;
    button.textContent = 'กำลังส่งทดสอบ…';
  });
})();
