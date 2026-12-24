(() => {
  const badges = document.querySelectorAll('[data-notification-count]');
  if (!badges.length) return;
  async function refresh() {
    if (document.hidden) return;
    try {
      const response = await fetch('/notifications/count', {cache:'no-store', credentials:'same-origin'});
      if (!response.ok) return;
      const data = await response.json();
      badges.forEach(b => { b.textContent = String(data.count); b.hidden = Number(data.count) === 0; });
    } catch (_) {}
  }
  setInterval(refresh, 30000);
  document.addEventListener('visibilitychange', refresh);
})();
