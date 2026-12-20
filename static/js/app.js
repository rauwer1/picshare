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
  document.querySelectorAll('[data-gallery]').forEach((gallery) => {
    const slides = [...gallery.querySelectorAll('.gallery-slide')];
    const count = gallery.querySelector('[data-gallery-count]');
    let index = 0, touchX = null, suppressClick = false;
    const show = (next) => {
      index = (next + slides.length) % slides.length;
      slides.forEach((slide, i) => { slide.hidden = i !== index; });
      count.textContent = (index + 1) + ' / ' + slides.length;
    };
    gallery.querySelector('[data-gallery-prev]').addEventListener('click', () => show(index - 1));
    gallery.querySelector('[data-gallery-next]').addEventListener('click', () => show(index + 1));
    gallery.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        show(index + (event.key === 'ArrowRight' ? 1 : -1));
      }
    });
    gallery.addEventListener('touchstart', (event) => { touchX = event.changedTouches[0].clientX; }, { passive: true });
    gallery.addEventListener('touchend', (event) => {
      if (touchX === null) return;
      const distance = event.changedTouches[0].clientX - touchX;
      if (Math.abs(distance) > 40) {
        show(index + (distance < 0 ? 1 : -1));
        suppressClick = true;
        setTimeout(() => { suppressClick = false; }, 350);
      }
      touchX = null;
    }, { passive: true });
    gallery.addEventListener('click', (event) => {
      if (suppressClick) { event.preventDefault(); suppressClick = false; }
    }, true);
  });
  const search = document.querySelector('[data-people-search]');
  if (search) {
    const input = search.querySelector('input');
    const list = search.querySelector('[role="listbox"]');
    let timer, controller, selected = -1;
    const close = () => {
      list.hidden = true;
      list.replaceChildren();
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
      selected = -1;
    };
    const select = (index) => {
      const options = [...list.querySelectorAll('[role="option"]')];
      if (!options.length) return;
      selected = (index + options.length) % options.length;
      options.forEach((option, i) => option.setAttribute('aria-selected', String(i === selected)));
      input.setAttribute('aria-activedescendant', options[selected].id);
      options[selected].scrollIntoView({ block: 'nearest' });
    };
    const show = (people) => {
      close();
      people.forEach((person, index) => {
        const link = document.createElement('a');
        link.href = person.url;
        link.id = 'search-option-' + index;
        link.setAttribute('role', 'option');
        link.setAttribute('aria-selected', 'false');
        link.tabIndex = -1;
        const avatar = document.createElement('span');
        avatar.className = 'avatar';
        if (person.avatar) {
          const image = document.createElement('img');
          image.src = person.avatar;
          image.alt = '';
          avatar.append(image);
        } else {
          avatar.textContent = (person.username || '?').slice(0, 1).toUpperCase();
        }
        const text = document.createElement('span');
        const title = document.createElement('strong');
        title.textContent = person.name || person.username;
        const subtitle = document.createElement('small');
        subtitle.textContent = '@' + person.username;
        text.append(title, subtitle);
        link.append(avatar, text);
        list.append(link);
      });
      if (people.length) {
        list.hidden = false;
        input.setAttribute('aria-expanded', 'true');
      }
    };
    input.addEventListener('input', () => {
      clearTimeout(timer);
      controller?.abort();
      close();
      const query = input.value.trim();
      if (!query) return;
      timer = setTimeout(async () => {
        controller = new AbortController();
        try {
          const url = new URL(search.dataset.suggestionsUrl, location.origin);
          url.searchParams.set('q', query);
          const response = await fetch(url, { signal: controller.signal });
          if (!response.ok) return;
          const result = await response.json();
          if (input.value.trim() === query && document.activeElement === input) show(result.people);
        } catch (error) {
          if (error.name !== 'AbortError') close();
        }
      }, 180);
    });
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        clearTimeout(timer); controller?.abort(); close();
      } else if (!list.hidden && event.key === 'ArrowDown') {
        event.preventDefault(); select(selected + 1);
      } else if (!list.hidden && event.key === 'ArrowUp') {
        event.preventDefault(); select(selected < 0 ? list.children.length - 1 : selected - 1);
      } else if (!list.hidden && event.key === 'Enter' && selected >= 0) {
        event.preventDefault(); list.children[selected].click();
      }
    });
    search.addEventListener('focusout', (event) => {
      if (!search.contains(event.relatedTarget)) {
        clearTimeout(timer); controller?.abort(); close();
      }
    });
    search.addEventListener('submit', () => { clearTimeout(timer); controller?.abort(); close(); });
  }
  const zone = document.querySelector('[data-drop-zone]');
  if (zone) {
    const input = zone.querySelector('input[type="file"]');
    const preview = zone.querySelector('.file-preview');
    const image = preview.querySelector('img');
    const status = zone.querySelector('.file-message');
    let previewUrl;
    const showFile = () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      const file = input.files[0];
      if (!file) {
        preview.hidden = true;
        image.removeAttribute('src');
        zone.classList.remove('has-file');
        status.textContent = '';
        return;
      }
      if (!['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/avif'].includes(file.type)) {
        input.value = '';
        showFile();
        status.textContent = 'Выберите изображение JPG, PNG, GIF, WebP или AVIF.';
        return;
      }
      previewUrl = URL.createObjectURL(file);
      image.src = previewUrl;
      preview.querySelector('.file-name').textContent = file.name;
      preview.hidden = false;
      zone.classList.add('has-file');
      status.textContent = 'Изображение добавлено';
    };
    input.addEventListener('change', showFile);
    zone.querySelector('.remove-file').addEventListener('click', () => {
      input.value = '';
      showFile();
      input.focus();
    });
    let dragDepth = 0;
    zone.addEventListener('dragenter', (event) => {
      event.preventDefault();
      dragDepth++;
      zone.classList.add('dragging');
    });
    zone.addEventListener('dragover', (event) => { event.preventDefault(); });
    zone.addEventListener('dragleave', (event) => {
      event.preventDefault();
      if (--dragDepth <= 0) { dragDepth = 0; zone.classList.remove('dragging'); }
    });
    zone.addEventListener('drop', (event) => {
      event.preventDefault();
      dragDepth = 0;
      zone.classList.remove('dragging');
      if (event.dataTransfer.files.length !== 1) {
        status.textContent = 'Добавьте одно изображение.';
        return;
      }
      const transfer = new DataTransfer();
      transfer.items.add(event.dataTransfer.files[0]);
      input.files = transfer.files;
      showFile();
    });
  }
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
      if (action === 'follow') {
        document.querySelectorAll('[data-friend-status="' + target + '"]').forEach((badge) => {
          badge.hidden = !result.friends;
        });
      }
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
        follow: result.active ? 'Подписка оформлена' : 'Подписка отменена',
        comment_like: result.active ? 'Комментарий понравился' : 'Лайк убран'
      };
      notify(messages[action]);
    } catch (error) {
      notify(error.message || 'Не удалось сохранить действие');
    } finally {
      button.disabled = false;
    }
  });
})();

