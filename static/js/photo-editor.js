(() => {
  const form = document.querySelector('[data-photo-editor]');
  if (!form) return;
  const find = (selector) => form.querySelector(selector);
  const zone = find('[data-photo-zone]');
  const input = find('input[type="file"]');
  const pick = find('[data-pick-photo]');
  const panel = find('[data-editor-panel]');
  const list = find('[data-photo-list]');
  const canvas = find('[data-preview]');
  const ratio = find('[data-ratio]');
  const zoom = find('[data-zoom]');
  const x = find('[data-x]');
  const y = find('[data-y]');
  const message = find('.file-message');
  const name = find('[data-file-name]');
  const earlier = find('[data-earlier]');
  const later = find('[data-later]');
  const photos = [];
  let selected = -1, loading = 0, submitting = false;
  input.disabled = false;

  const render = (photo, target) => {
    const image = photo.image;
    const sideways = photo.rotation % 180 !== 0;
    const width = sideways ? image.naturalHeight : image.naturalWidth;
    const height = sideways ? image.naturalWidth : image.naturalHeight;
    const scale = Math.min(1, 2400 / Math.max(width, height));
    const rotated = document.createElement('canvas');
    rotated.width = Math.max(1, Math.round(width * scale));
    rotated.height = Math.max(1, Math.round(height * scale));
    const context = rotated.getContext('2d');
    context.translate(rotated.width / 2, rotated.height / 2);
    context.rotate(photo.rotation * Math.PI / 180);
    context.drawImage(image, -image.naturalWidth * scale / 2, -image.naturalHeight * scale / 2,
      image.naturalWidth * scale, image.naturalHeight * scale);
    const aspect = photo.ratio === 'original' ? rotated.width / rotated.height : Number(photo.ratio);
    const cropWidth = Math.min(rotated.width, rotated.height * aspect) / photo.zoom;
    const cropHeight = cropWidth / aspect;
    const left = (rotated.width - cropWidth) * photo.x / 100;
    const top = (rotated.height - cropHeight) * photo.y / 100;
    const outputScale = Math.min(1, 1600 / Math.max(cropWidth, cropHeight));
    target.width = Math.max(1, Math.round(cropWidth * outputScale));
    target.height = Math.max(1, Math.round(cropHeight * outputScale));
    target.getContext('2d').drawImage(rotated, left, top, cropWidth, cropHeight, 0, 0, target.width, target.height);
  };
  const fresh = () => ({ rotation: 0, ratio: 'original', zoom: 1, x: 50, y: 50 });
  const display = () => {
    panel.hidden = !photos.length;
    zone.classList.toggle('has-file', Boolean(photos.length));
    list.replaceChildren();
    photos.forEach((photo, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'photo-thumb';
      button.setAttribute('aria-label', 'Фото ' + (index + 1) + ', ' + photo.file.name);
      button.setAttribute('aria-pressed', String(index === selected));
      const image = document.createElement('img');
      image.src = photo.url;
      image.alt = '';
      const number = document.createElement('span');
      number.textContent = index + 1;
      button.append(image, number);
      button.addEventListener('click', () => { selected = index; display(); });
      list.append(button);
    });
    const photo = photos[selected];
    if (!photo) return;
    ratio.value = photo.ratio;
    zoom.value = photo.zoom;
    x.value = photo.x;
    y.value = photo.y;
    name.textContent = photo.file.name;
    earlier.disabled = selected === 0;
    later.disabled = selected === photos.length - 1;
    render(photo, canvas);
  };
  const loadPhoto = (file) => new Promise((resolve) => {
    if (!['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/avif'].includes(file.type)) {
      resolve(null); return;
    }
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => resolve({ file, url, image, ...fresh() });
    image.onerror = () => { URL.revokeObjectURL(url); resolve(null); };
    image.src = url;
  });
  const add = async (files) => {
    if (!files.length) return;
    loading++;
    message.textContent = 'Загрузка предпросмотра…';
    const loaded = await Promise.all(files.map(loadPhoto));
    const valid = loaded.filter(Boolean);
    photos.push(...valid);
    if (selected < 0 && photos.length) selected = 0;
    loading--;
    display();
    message.textContent = valid.length !== loaded.length ? 'Некоторые файлы не удалось открыть.' :
      'Добавлено фото: ' + photos.length;
  };
  pick.addEventListener('click', () => input.click());
  input.addEventListener('change', () => {
    const files = [...input.files];
    input.value = '';
    add(files);
  });
  let depth = 0;
  zone.addEventListener('dragenter', (event) => { event.preventDefault(); depth++; zone.classList.add('dragging'); });
  zone.addEventListener('dragover', (event) => event.preventDefault());
  zone.addEventListener('dragleave', (event) => {
    event.preventDefault();
    if (--depth <= 0) { depth = 0; zone.classList.remove('dragging'); }
  });
  zone.addEventListener('drop', (event) => {
    event.preventDefault();
    depth = 0;
    zone.classList.remove('dragging');
    add([...event.dataTransfer.files]);
  });
  find('[data-rotate]').addEventListener('click', () => {
    if (!photos[selected]) return;
    photos[selected].rotation = (photos[selected].rotation + 90) % 360;
    render(photos[selected], canvas);
  });
  find('[data-reset]').addEventListener('click', () => {
    if (photos[selected]) { Object.assign(photos[selected], fresh()); display(); }
  });
  find('[data-remove]').addEventListener('click', () => {
    if (!photos[selected]) return;
    URL.revokeObjectURL(photos[selected].url);
    photos.splice(selected, 1);
    selected = Math.min(selected, photos.length - 1);
    display();
    message.textContent = photos.length ? 'Добавлено фото: ' + photos.length : 'Фото удалено';
    if (!photos.length) pick.focus();
  });
  const move = (offset) => {
    const next = selected + offset;
    if (next < 0 || next >= photos.length) return;
    [photos[selected], photos[next]] = [photos[next], photos[selected]];
    selected = next;
    display();
  };
  earlier.addEventListener('click', () => move(-1));
  later.addEventListener('click', () => move(1));
  [[ratio, 'ratio'], [zoom, 'zoom'], [x, 'x'], [y, 'y']].forEach(([control, key]) => {
    control.addEventListener('input', () => {
      if (!photos[selected]) return;
      photos[selected][key] = key === 'ratio' ? control.value : Number(control.value);
      render(photos[selected], canvas);
    });
  });
  const prepare = async (photo, index) => {
    const edited = photo.rotation !== 0 || photo.ratio !== 'original' || photo.zoom !== 1;
    if (!edited) return photo.file;
    const result = document.createElement('canvas');
    render(photo, result);
    const type = photo.file.type === 'image/jpeg' ? 'image/jpeg' : 'image/png';
    const blob = await new Promise(resolve => result.toBlob(resolve, type, .92));
    if (!blob) throw new Error('Не удалось подготовить фото.');
    return new File([blob], 'edited-' + (index + 1) + (type === 'image/jpeg' ? '.jpg' : '.png'), { type });
  };
  form.addEventListener('submit', async (event) => {
    if (submitting) return;
    event.preventDefault();
    if (loading || !photos.length) {
      message.textContent = loading ? 'Дождитесь загрузки предпросмотра.' : 'Добавьте фото перед публикацией.';
      pick.focus();
      return;
    }
    submitting = true;
    const submit = form.querySelector('[type="submit"]');
    submit.disabled = true;
    try {
      const transfer = new DataTransfer();
      for (let i = 0; i < photos.length; i++) transfer.items.add(await prepare(photos[i], i));
      input.files = transfer.files;
      form.requestSubmit();
    } catch (error) {
      submitting = false;
      submit.disabled = false;
      message.textContent = error.message || 'Не удалось подготовить фотографии.';
    }
  });
})();
