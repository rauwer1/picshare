(() => {
  const form = document.querySelector('[data-photo-editor]');
  if (!form) return;
  const find = (selector) => form.querySelector(selector);
  const zone = find('[data-photo-zone]');
  const input = find('input[type="file"]');
  const pick = find('[data-pick-photo]');
  const panel = find('[data-editor-panel]');
  const canvas = find('[data-preview]');
  const ratio = find('[data-ratio]');
  const zoom = find('[data-zoom]');
  const x = find('[data-x]');
  const y = find('[data-y]');
  const message = find('.file-message');
  const name = find('[data-file-name]');
  let photo, original, url, rotation = 0, submitting = false, generation = 0;
  input.disabled = false;

  const draw = () => {
    if (!photo) return;
    const sideways = rotation % 180 !== 0;
    const width = sideways ? photo.naturalHeight : photo.naturalWidth;
    const height = sideways ? photo.naturalWidth : photo.naturalHeight;
    const scale = Math.min(1, 2400 / Math.max(width, height));
    const rotated = document.createElement('canvas');
    rotated.width = Math.max(1, Math.round(width * scale));
    rotated.height = Math.max(1, Math.round(height * scale));
    const context = rotated.getContext('2d');
    context.translate(rotated.width / 2, rotated.height / 2);
    context.rotate(rotation * Math.PI / 180);
    context.drawImage(photo, -photo.naturalWidth * scale / 2, -photo.naturalHeight * scale / 2,
      photo.naturalWidth * scale, photo.naturalHeight * scale);
    const aspect = ratio.value === 'original' ? rotated.width / rotated.height : Number(ratio.value);
    let cropWidth = Math.min(rotated.width, rotated.height * aspect) / Number(zoom.value);
    let cropHeight = cropWidth / aspect;
    const left = (rotated.width - cropWidth) * Number(x.value) / 100;
    const top = (rotated.height - cropHeight) * Number(y.value) / 100;
    const outputScale = Math.min(1, 1600 / Math.max(cropWidth, cropHeight));
    canvas.width = Math.max(1, Math.round(cropWidth * outputScale));
    canvas.height = Math.max(1, Math.round(cropHeight * outputScale));
    canvas.getContext('2d').drawImage(rotated, left, top, cropWidth, cropHeight, 0, 0, canvas.width, canvas.height);
  };
  const reset = () => {
    rotation = 0;
    ratio.value = 'original';
    zoom.value = 1;
    x.value = y.value = 50;
    draw();
  };
  const clear = () => {
    generation++;
    if (url) URL.revokeObjectURL(url);
    url = photo = original = null;
    input.value = '';
    panel.hidden = true;
    zone.classList.remove('has-file', 'dragging');
    message.textContent = '';
  };
  const load = (file) => {
    clear();
    if (!file || !['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/avif'].includes(file.type)) {
      message.textContent = 'Выберите изображение JPG, PNG, GIF, WebP или AVIF.';
      return;
    }
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    original = file;
    url = URL.createObjectURL(file);
    const current = generation;
    const image = new Image();
    image.onload = () => {
      if (current !== generation) return;
      photo = image;
      name.textContent = file.name;
      panel.hidden = false;
      zone.classList.add('has-file');
      message.textContent = 'Фото добавлено';
      reset();
    };
    image.onerror = () => { if (current === generation) { clear(); message.textContent = 'Не удалось открыть фото.'; } };
    image.src = url;
  };
  pick.addEventListener('click', () => input.click());
  input.addEventListener('change', () => { const file = input.files[0]; if (file) load(file); });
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
    if (event.dataTransfer.files.length !== 1) { message.textContent = 'Добавьте одно фото.'; return; }
    load(event.dataTransfer.files[0]);
  });
  find('[data-rotate]').addEventListener('click', () => { rotation = (rotation + 90) % 360; draw(); });
  find('[data-reset]').addEventListener('click', reset);
  find('[data-remove]').addEventListener('click', () => { clear(); pick.focus(); });
  [ratio, zoom, x, y].forEach((control) => control.addEventListener('input', draw));
  form.addEventListener('submit', (event) => {
    if (submitting) return;
    if (!photo || !original) {
      event.preventDefault();
      message.textContent = 'Добавьте фото перед публикацией.';
      pick.focus();
      return;
    }
    const edited = rotation !== 0 || ratio.value !== 'original' || Number(zoom.value) !== 1;
    if (!edited) return;
    event.preventDefault();
    const type = original.type === 'image/jpeg' ? 'image/jpeg' : 'image/png';
    canvas.toBlob((blob) => {
      if (!blob) { message.textContent = 'Не удалось подготовить фото.'; return; }
      const transfer = new DataTransfer();
      transfer.items.add(new File([blob], type === 'image/jpeg' ? 'edited.jpg' : 'edited.png', { type }));
      input.files = transfer.files;
      submitting = true;
      form.requestSubmit();
    }, type, .92);
  });
})();
