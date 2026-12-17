const tabs = JSON.parse(document.querySelector('#data').textContent);
const query = document.querySelector('#query');
const filters = document.querySelector('#filters');
const results = document.querySelector('#results');
const clearButton = document.querySelector('#clear');
const icons = {
  conferences: 'calendar', courses: 'book', training: 'cap',
  grants: 'money', awards: 'award', organizations: 'building'
};
let current;
let today;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function icon(id) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#' + id);
  svg.setAttribute('aria-hidden', 'true');
  svg.append(use);
  return svg;
}

function link(label, url) {
  const anchor = element('a', '', label);
  anchor.href = url;
  return anchor;
}

function localDay() {
  const now = new Date();
  return new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())).toISOString().slice(0, 10);
}

function status(item) {
  if (item.meeting && item.meeting.end < today) return 'Meeting over';
  if (!item.deadline) return 'Deadline not announced';
  const days = (Date.parse(item.deadline.start) - Date.parse(today)) / 86400000;
  if (days < 0) return 'Submissions closed';
  if (days === 0) return 'Due today';
  return 'Due in ' + days + (days === 1 ? ' day' : ' days');
}

function accepting(item) {
  return status(item).startsWith('Due');
}

function options(item, key) {
  const value = item.fields[key] || '';
  return value.split(',').map(part => part.trim()).filter(Boolean);
}

function addFilter(key, label, choices) {
  const wrapper = element('label', 'select');
  const select = element('select');
  select.name = key;
  select.setAttribute('aria-label', label);
  select.add(new Option(key === 'status' ? 'Any status' : label, ''));
  for (const option of choices) {
    const display = ['us','cme'].includes(key) ? label + ' · ' + option : option;
    select.add(new Option(display, option));
  }
  if (key === 'status') wrapper.append(icon('filter'));
  wrapper.append(select, icon('down'));
  filters.append(wrapper);
}

function selectTab() {
  const key = location.hash.slice(1);
  current = Object.hasOwn(tabs, key) ? key : Object.keys(tabs)[0];
  const tab = tabs[current];
  for (const anchor of document.querySelectorAll('#tabs a')) {
    if (anchor.hash === '#' + current) anchor.setAttribute('aria-current', 'page');
    else anchor.removeAttribute('aria-current');
  }
  query.value = '';
  query.placeholder = 'Search ' + tab.title.toLowerCase() + '…';
  query.setAttribute('aria-label', query.placeholder);
  filters.replaceChildren();
  if (current === 'conferences') addFilter('status', 'Abstract status', ['Accepting abstracts']);
  for (const [field, label] of Object.entries(tab.filters)) {
    const choices = new Set(tab.items.flatMap(item => options(item, field)));
    addFilter(field, label, [...choices].sort());
  }
  render();
}

function linkedText(container, text) {
  const pattern = /https?:\/\/[^\s<>"]+|[\w.+%-]+@[\w.-]+\.[a-z]{2,}/gi;
  let offset = 0;
  for (const match of text.matchAll(pattern)) {
    const value = match[0].replace(/[.,;]+$/, '');
    const href = /^https?:/i.test(value) ? value : 'mailto:' + value;
    container.append(text.slice(offset, match.index), link(value, href));
    offset = match.index + value.length;
  }
  container.append(text.slice(offset));
}

function field(label, value) {
  const row = element('p', 'field');
  if (label) row.append(element('strong', '', label + ' '));
  if (value.length <= 170 || /^https?:/i.test(value)) {
    linkedText(row, value);
    return row;
  }
  const excerpt = element('span', '', value.slice(0, 170).replace(/\s+\S*$/, '') + '…');
  const full = element('span');
  linkedText(full, value);
  full.hidden = true;
  const more = element('button', '', 'Show more');
  more.setAttribute('aria-expanded', 'false');
  more.onclick = () => {
    excerpt.hidden = !excerpt.hidden;
    full.hidden = !excerpt.hidden;
    more.textContent = full.hidden ? 'Show more' : 'Show less';
    more.setAttribute('aria-expanded', String(!full.hidden));
  };
  row.append(excerpt, full, ' ', more);
  return row;
}

function conference(article, body, item) {
  const fields = item.fields;
  const tile = element('div', 'date');
  tile.setAttribute('aria-hidden', 'true');
  if (item.meeting) {
    const date = new Date(item.meeting.start);
    tile.append(element('span', '', date.toLocaleString('en-US', {month:'short', timeZone:'UTC'})),
                element('b', '', String(date.getUTCDate())), String(date.getUTCFullYear()));
  } else {
    tile.append(icon('calendar'));
  }
  article.prepend(tile);
  const badge = element('span', accepting(item) ? 'badge open' : 'badge', status(item));
  body.querySelector('.heading').append(badge);
  const meta = element('div', 'meta');
  for (const [key, symbol] of [['meeting', 'calendar'], ['location', 'pin']]) {
    if (!fields[key]) continue;
    const part = element('span', '', fields[key]);
    part.prepend(icon(symbol));
    meta.append(part);
  }
  body.append(meta);
  if (fields.deadline && fields.deadline.toUpperCase() !== 'TBD') {
    body.append(field(/^deadline:/i.test(fields.deadline) ? '' : 'Abstract deadline', fields.deadline));
  }
  const details = element('details');
  const summary = element('summary', '', 'Conference details');
  summary.append(icon('down'));
  details.append(summary);
  for (const key of ['contact', 'membership']) {
    if (fields[key]) details.append(field(tabs[current].columns[key], fields[key]));
  }
  if (details.childElementCount > 1) body.append(details);
}

function card(item) {
  const article = element('article', 'card');
  const body = element('div', 'body');
  const heading = element('div', 'heading');
  const title = element('h2');
  if (item.url) {
    const anchor = link(item.name, item.url);
    anchor.append(' ', icon('arrow'));
    title.append(anchor);
  } else title.textContent = item.name;
  heading.append(title);
  body.append(heading);
  article.append(body);
  if (current === 'conferences') conference(article, body, item);
  for (const [key, label] of Object.entries(tabs[current].columns)) {
    const value = item.fields[key];
    if (!value || key === 'name') continue;
    if (key === 'url') {
      if (!item.url) body.append(field(label, value));
      else if (current === 'organizations') body.append(link(value, item.url));
    } else if (current !== 'conferences' || !['meeting','location','deadline','membership','contact'].includes(key)) {
      body.append(field(label, value));
    }
  }
  return article;
}

function render() {
  today = localDay();
  const search = query.value.trim().toLowerCase();
  const active = [...filters.querySelectorAll('select')].filter(select => select.value);
  const tab = tabs[current];
  const items = tab.items.filter(item => {
    const text = [item.group, ...Object.values(item.fields)].join(' ').toLowerCase();
    return text.includes(search) && active.every(select =>
      select.name === 'status' ? accepting(item) : options(item, select.name).includes(select.value));
  });
  if (current === 'conferences') {
    function order(item) {
      if (accepting(item)) return '0' + item.deadline.start;
      const next = item.meeting?.start || 'unknown';
      if (status(item) === 'Meeting over') return '3' + next;
      return (item.deadline ? '1' : '2') + next;
    }
    items.sort((a,b) => order(a).localeCompare(order(b)));
  }
  clearButton.hidden = !search && !active.length;
  const count = document.querySelector('#count');
  count.textContent = (clearButton.hidden ? items.length : items.length + ' of ' + tab.items.length)
    + ' ' + tab.title.toLowerCase();
  results.replaceChildren();
  let group = '';
  for (const item of items) {
    if (item.group && group !== item.group) {
      group = item.group;
      results.append(element('h2', 'group', group));
    }
    results.append(card(item));
  }
  if (!items.length) {
    const message = !search && active.length === 1 && active[0].name === 'status'
      ? 'No upcoming abstract deadlines are listed in the sheet.'
      : 'No matches. Try another search or clear the filters.';
    results.append(element('p', 'empty', message));
  }
}

for (const [key, tab] of Object.entries(tabs)) {
  const anchor = link(tab.title, '#' + key);
  anchor.prepend(icon(icons[key] || 'book'));
  document.querySelector('#tabs').append(anchor);
}
query.oninput = render;
filters.onchange = render;
clearButton.onclick = () => { selectTab(); query.focus(); };
window.addEventListener('hashchange', selectTab);
selectTab();
setInterval(() => { if (localDay() !== today) render(); }, 60000);

// Draw the layered signal at native screen resolution.
const canvas = document.querySelector('canvas');
function signal() {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext('2d');
  ctx.scale(width * scale / 500, height * scale / 230);
  const gradient = ctx.createLinearGradient(0, 0, 500, 0);
  gradient.addColorStop(0, 'rgba(85,108,219,0)');
  gradient.addColorStop(.32, 'rgba(85,108,219,.48)');
  gradient.addColorStop(.66, 'rgba(91,107,222,.85)');
  gradient.addColorStop(1, 'rgba(116,141,236,0)');
  ctx.strokeStyle = gradient;
  for (let i = 0; i <= 40; i++) {
    const t = i / 40;
    ctx.lineWidth = .72;
    ctx.beginPath();
    ctx.moveTo(0, 122);
    ctx.bezierCurveTo(95, 122, 98, 31 + t*154, 167, 107 + t*28);
    ctx.bezierCurveTo(230, 183 - t*96, 243 + t*18, 234 - t*265, 305, 95 - t*52);
    ctx.bezierCurveTo(372, -52 + t*108, 373, 167 + t*29, 500, 104);
    ctx.stroke();
  }
  for (let i = 0; i <= 18; i++) {
    ctx.lineWidth = .55;
    ctx.beginPath();
    ctx.moveTo(0, 134);
    ctx.bezierCurveTo(180, 205 - i*5, 226, -48 + i*6, 325, 133 + i*2);
    ctx.bezierCurveTo(392, 255 - i*3, 406, 86, 500, 97);
    ctx.stroke();
  }
}
new ResizeObserver(signal).observe(canvas);
