(() => {
  const dialog = document.getElementById('idle-timeout-dialog');
  if (!dialog) return;

  const idleMinutes = Math.max(1, Number(dialog.dataset.idleMinutes || 30));
  const warningSeconds = Math.max(5, Number(dialog.dataset.warningSeconds || 60));
  const keepaliveUrl = dialog.dataset.keepaliveUrl;
  const logoutUrl = dialog.dataset.logoutUrl;
  const loginUrl = dialog.dataset.loginUrl || '/login/';
  const ciamBaseUrl = (dialog.dataset.ciamBaseUrl || '').replace(/\/+$/, '');
  const isSso = dialog.dataset.isSso === '1';
  const countdownEl = document.getElementById('idle-countdown-seconds');
  const extendBtn = document.getElementById('idle-extend-btn');
  const logoutBtn = document.getElementById('idle-logout-btn');

  const idleMs = idleMinutes * 60 * 1000;
  const warningMs = Math.min(idleMs - 1000, warningSeconds * 1000);
  const STORAGE_KEY = 'pettyCashLastActivity';
  const FORCE_REAUTH_KEY = 'pettyCashForceReauth';

  try {
    sessionStorage.removeItem(FORCE_REAUTH_KEY);
  } catch (_) {}

  let lastActivity = Date.now();
  let lastRecorded = 0;
  let expired = false;
  let timerId = null;

  const csrfToken = () =>
    document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1]
    || document.querySelector('[name=csrfmiddlewaretoken]')?.value
    || '';

  const persistActivity = (ts) => {
    try {
      localStorage.setItem(STORAGE_KEY, String(ts));
    } catch (_) {}
  };

  persistActivity(lastActivity);

  const buildFallbackIdleUrl = (nextPath) => {
    const absLogin = new URL(loginUrl, window.location.origin);
    absLogin.searchParams.set('reason', 'idle_timeout');
    if (nextPath) absLogin.searchParams.set('next', nextPath);
    if (isSso && ciamBaseUrl) {
      return `${ciamBaseUrl}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout&post_logout_redirect_uri=${encodeURIComponent(absLogin.toString())}`;
    }
    return `${absLogin.pathname}${absLogin.search}`;
  };

  const performIdleLogout = async (serverRedirectUrl = '') => {
    if (expired) return;
    expired = true;
    if (timerId) clearInterval(timerId);
    const nextPath = `${window.location.pathname}${window.location.search}`;
    try {
      sessionStorage.clear();
      sessionStorage.setItem(FORCE_REAUTH_KEY, 'idle_timeout');
      localStorage.removeItem(STORAGE_KEY);
    } catch (_) {}
    let targetUrl = serverRedirectUrl || '';
    if (!targetUrl && logoutUrl) {
      try {
        const res = await fetch(logoutUrl, {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'X-CSRFToken': csrfToken(),
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded',
          },
          body: new URLSearchParams({ reason: 'idle_timeout', next: nextPath }).toString(),
          keepalive: true,
        });
        if (res.ok) {
          const data = await res.json().catch(() => ({}));
          if (data && data.logout_redirect_url) {
            targetUrl = data.logout_redirect_url;
          }
        }
      } catch (_) {}
    }
    window.location.replace(targetUrl || buildFallbackIdleUrl(nextPath));
  };
  window.__performIdleLogout = performIdleLogout;

  const extendSession = async () => {
    if (expired || !keepaliveUrl) return;
    if (extendBtn) extendBtn.disabled = true;
    try {
      const res = await fetch(keepaliveUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'X-CSRFToken': csrfToken(),
          'Accept': 'application/json',
        },
      });
      if (res.status === 401) {
        const payload = await res.json().catch(() => ({}));
        await performIdleLogout(payload.logout_redirect_url || '');
        return;
      }
      if (res.ok) {
        lastActivity = Date.now();
        persistActivity(lastActivity);
        if (dialog.open) dialog.close();
      }
    } catch (_) {
    } finally {
      if (extendBtn) extendBtn.disabled = false;
    }
  };

  const onUserActivity = () => {
    if (expired || dialog.open) return;
    const now = Date.now();
    if (now - lastRecorded > 1500) {
      lastRecorded = now;
      lastActivity = now;
      persistActivity(now);
    }
  };

  ['mousemove', 'mousedown', 'keydown', 'touchstart', 'scroll', 'click'].forEach((evt) => {
    window.addEventListener(evt, onUserActivity, { passive: true });
  });

  window.addEventListener('storage', (event) => {
    if (event.key !== STORAGE_KEY || !event.newValue) return;
    const parsed = Number(event.newValue);
    if (Number.isFinite(parsed) && parsed > lastActivity) {
      lastActivity = parsed;
      if (dialog.open && Date.now() - lastActivity < idleMs - warningMs) {
        dialog.close();
      }
    }
  });

  extendBtn?.addEventListener('click', extendSession);

  logoutBtn?.addEventListener('click', () => {
    const topbarLogout = document.querySelector('.topbar form[action$="logout/"]');
    if (topbarLogout) {
      topbarLogout.submit();
    } else {
      performIdleLogout();
    }
  });

  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    extendSession();
  });

  timerId = window.setInterval(() => {
    if (expired) return;
    const elapsed = Date.now() - lastActivity;
    if (elapsed >= idleMs) {
      performIdleLogout();
      return;
    }
    if (elapsed >= idleMs - warningMs) {
      const remaining = Math.max(0, Math.ceil((idleMs - elapsed) / 1000));
      if (countdownEl) countdownEl.textContent = String(remaining);
      if (!dialog.open && typeof dialog.showModal === 'function') {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, 1000);
})();
