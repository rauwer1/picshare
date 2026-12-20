(() => {
  const root = document.documentElement;
  const themeButton = document.querySelector('.theme-toggle');
  const updateThemeLabel = () => {
    if (themeButton) themeButton.setAttribute('aria-label', root.dataset.theme === 'dark' ? 'Включить светлую тему' : 'Включить тёмную тему');
  };
  updateThemeLabel();
  themeButton?.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('picshare-theme', root.dataset.theme); } catch (e) {}
    updateThemeLabel();
  });

  let toastTimer;
  const toast = document.querySelector('.toast');
  const notify = (message) => {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add('visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('visible'), 2300);
  };
  document.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-action]');
    if (!button || button.disabled) return;
    const { action, target } = button.dataset;
    button.disabled = true;
    try {
      const response = await fetch('/social/' + action + '/' + target, { method: 'POST' });
      if (response.status === 401) {
        window.location.href = '/login';
        return;
      }
      if (!response.ok) throw new Error('Не удалось сохранить действие');
      const result = await response.json();
      document.querySelectorAll('button[data-action="' + action + '"][data-target="' + target + '"]').forEach((item) => {
        item.classList.toggle('is-active', result.active);
        item.setAttribute('aria-pressed', String(result.active));
        const count = item.querySelector('[data-count]');
        if (count) count.textContent = result.count;
        if (action === 'follow') item.textContent = result.active ? 'Вы подписаны' : 'Подписаться';
      });
      button.classList.remove('pulse');
      void button.offsetWidth;
      button.classList.add('pulse');
      const messages = {
        like: result.active ? 'Добавлено в понравившиеся' : 'Лайк убран',
        repost: result.active ? 'Публикация добавлена в репосты' : 'Репост убран',
        follow: result.active ? 'Подписка оформлена' : 'Подписка отменена'
      };
      notify(messages[action]);
    } catch (error) {
      notify(error.message || 'Не удалось сохранить действие');
    } finally {
      button.disabled = false;
    }
  });
})();
