(() => {
  const rows = [...document.querySelectorAll('.track-list > .track-row')];
  if (!rows.length) return;

  const actions = document.querySelector('.board-actions');
  const button = actions.querySelector('.board-export');
  const feedback = actions.querySelector('.export-status');
  const buttonLabel = button.textContent;
  const elf = document.querySelector('.intro-elf');
  const logo = document.querySelector('.brand-logo');
  actions.hidden = false;

  async function loadImage(source) {
    const image = new Image();
    image.src = source;
    await image.decode();
    return image;
  }

  function routeImage(svg) {
    const copy = svg.cloneNode(true);
    const { width, height } = svg.viewBox.baseVal;
    copy.setAttribute('width', width);
    copy.setAttribute('height', height);

    // Keep the page's SVG strokes when rendering the isolated image.
    const paths = svg.querySelectorAll('.rail, .painted');
    copy.querySelectorAll('.rail, .painted').forEach((path, index) => {
      const style = getComputedStyle(paths[index]);
      for (const property of ['fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin']) {
        path.setAttribute(property, style.getPropertyValue(property));
      }
    });

    const markup = new XMLSerializer().serializeToString(copy);
    return loadImage('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(markup));
  }

  async function exportRow(row) {
    const number = row.querySelector('.participant-number');
    const badge = number?.querySelector('img');
    const place = row.querySelector('.place-title');
    const [route, badgeImage] = await Promise.all([
      routeImage(row.querySelector('.mini-route')),
      badge ? loadImage(badge.src) : null,
    ]);

    return {
      number: number?.textContent.trim(),
      place: place?.textContent.trim(),
      background: place ? getComputedStyle(row).backgroundColor : null,
      badge: badgeImage,
      route,
      days: [...row.querySelectorAll('.day-pill')].map((pill) => ({
        label: pill.firstChild.textContent.trim(),
        accepted: pill.classList.contains('is-accepted'),
      })),
      status: row.querySelector('.participant-status')?.textContent.trim(),
    };
  }

  function drawBoard(entries) {
    const styles = getComputedStyle(document.documentElement);
    const color = (name) => styles.getPropertyValue('--' + name).trim();
    const width = 900;
    const card = { x: 20, y: 20, width: 860 };
    const table = { x: 44, y: 153, width: 812, header: 44, row: 112 };
    const columns = { number: 113, route: 261, days: 410, status: 492 };
    const tableHeight = table.header + entries.length * table.row;
    const elfBox = { x: 639, y: table.y + tableHeight - 135, size: 232 };
    const footer = elfBox.y + elfBox.size + 2;
    const cardHeight = footer + 45 - card.y;
    const height = card.y + cardHeight + 26;
    // Stay within the canvas area and dimension limits on mobile browsers.
    const scale = Math.min(2, 16000 / height, Math.sqrt(16000000 / (width * height)));

    const canvas = document.createElement('canvas');
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    const ctx = canvas.getContext('2d');
    ctx.scale(scale, scale);
    ctx.textBaseline = 'middle';

    function box(x, y, w, h, radius, fill, border) {
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, radius);
      if (fill) {
        ctx.fillStyle = fill;
        ctx.fill();
      }
      if (border) {
        ctx.strokeStyle = border;
        ctx.stroke();
      }
    }

    function label(value, x, y, { size = 16, weight = 800, fill = color('green'), align = 'left', maxWidth } = {}) {
      ctx.font = weight + ' ' + size + 'px Nunito, sans-serif';
      ctx.fillStyle = fill;
      ctx.textAlign = align;
      ctx.fillText(value, x, y, maxWidth ?? width);
    }

    function wrappedLabel(value, x, y, { maxWidth, align = 'left' }) {
      ctx.font = '800 18px Nunito, sans-serif';
      const lines = [];
      let line = '';
      for (const word of value.split(/\s+/)) {
        const next = line ? line + ' ' + word : word;
        if (line && ctx.measureText(next).width > maxWidth) {
          lines.push(line);
          line = word;
        } else {
          line = next;
        }
      }
      lines.push(line);
      lines.forEach((value, i) => {
        label(value, x, y + (i - (lines.length - 1) / 2) * 22, { size: 18, maxWidth, align });
      });
    }

    ctx.fillStyle = color('paper');
    ctx.fillRect(0, 0, width, height);
    box(card.x + 5, card.y + 6, card.width, cardHeight, 20, color('shadow'));
    box(card.x, card.y, card.width, cardHeight, 20, color('paper'), color('green'));
    ctx.fillStyle = '#bdcbbb60';
    for (let y = 10; y < height; y += 20) {
      for (let x = 10; x < width; x += 20) ctx.fillRect(x, y, 1, 1);
    }

    box(card.x, card.y, card.width, 52, [20, 20, 0, 0], color('green'));
    box(card.x + 4, card.y + 4, 44, 44, [16, 8, 8, 8], color('cream'));
    ctx.drawImage(logo, card.x + 4, card.y + 7, 38, 38);
    label(document.querySelector('.brand-label').textContent.trim(), card.x + 58, card.y + 26, { fill: color('cream') });
    for (let dot = 0; dot < 3; dot++) {
      box(card.x + card.width - 55 + dot * 13, card.y + 23, 7, 7, 3.5,
        dot === 1 ? color('cream') : null, color('cream'));
    }

    const title = document.querySelector('.intro h1');
    const titleStart = title.firstChild.textContent.trim() + ' ';
    label(titleStart, table.x, 113, { size: 46, weight: 900 });
    label(title.querySelector('.title-accent').textContent.trim(), table.x + ctx.measureText(titleStart).width, 113,
      { size: 46, weight: 900, fill: color('orange') });

    box(table.x, table.y, table.width, tableHeight, 20, color('white'), color('line'));
    box(table.x, table.y, table.width, table.header, [20, 20, 0, 0], color('mist'));
    ctx.fillStyle = color('orange');
    ctx.fillRect(table.x, table.y + table.header - 1, table.width, 1);

    const headings = [...document.querySelector('.track-list-head').children];
    const headerY = table.y + table.header / 2;
    label(headings[0].textContent.trim(), columns.number, headerY, { align: 'center' });
    label(headings[1].textContent.trim(), columns.route, headerY, { align: 'center' });
    label(headings[2].textContent.trim(), columns.days, headerY, { align: 'center' });
    label(headings[3].textContent.trim(), columns.status, headerY);

    entries.forEach((entry, index) => {
      const top = table.y + table.header + table.row * index;
      const middle = top + table.row / 2;
      if (entry.place) {
        box(table.x + 1, top, table.width - 2, table.row - 1, [0, 0, 19, 19], entry.background);
      }
      if (index) {
        ctx.fillStyle = color('line');
        ctx.fillRect(table.x, top, table.width, 1);
      }

      if (entry.place) {
        wrappedLabel(entry.place, columns.number, middle, { align: 'center', maxWidth: 104 });
      } else {
        box(columns.number - 32, middle - 32, 64, 64, 14, color('mist'));
        if (entry.badge) {
          const imageScale = 52 / Math.max(entry.badge.naturalWidth, entry.badge.naturalHeight);
          const w = entry.badge.naturalWidth * imageScale;
          const h = entry.badge.naturalHeight * imageScale;
          ctx.drawImage(entry.badge, columns.number - w / 2, middle - h / 2, w, h);
        } else {
          label(entry.number, columns.number, middle, { align: 'center', maxWidth: 56 });
        }
      }

      ctx.drawImage(entry.route, columns.route - 74, middle - 68, 148, 116);
      entry.days.forEach((day, i) => {
        const y = middle + (i - 1) * 27;
        const outline = color(day.accepted ? 'orange' : 'line-strong');
        box(columns.days - 40, y - 11, 80, 22, 11, day.accepted ? outline : color('white'), outline);
        label(day.label, columns.days, y, {
          size: 14, align: 'center', weight: day.accepted ? 800 : 400,
          fill: day.accepted ? color('deep-green') : color('muted'),
        });
      });
      if (entry.status) {
        wrappedLabel(entry.status, columns.status, middle, { maxWidth: elfBox.x - columns.status - 4 });
      }
    });

    ctx.drawImage(elf, elfBox.x, elfBox.y, elfBox.size, elfBox.size);
    ctx.fillStyle = color('line');
    ctx.fillRect(card.x + 1, footer, card.width - 2, 1);
    label(document.querySelector('.footer .author').textContent.trim(), table.x + table.width, footer + 22,
      { size: 14, align: 'right' });
    return canvas;
  }

  button.addEventListener('click', async () => {
    button.disabled = true;
    button.textContent = 'Готовлю PNG…';
    feedback.textContent = '';
    try {
      const [entries] = await Promise.all([Promise.all(rows.map(exportRow)), document.fonts.ready, elf.decode(), logo.decode()]);
      const canvas = drawBoard(entries);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
      if (!blob) throw new Error('Empty PNG');

      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = 'tablo-marshruta-uchastniki.png';
      link.hidden = true;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch (error) {
      console.error(error);
      feedback.textContent = 'Не удалось скачать табло. Попробуй ещё раз.';
    } finally {
      button.textContent = buttonLabel;
      button.disabled = false;
    }
  });
})();
