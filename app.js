// Дашборд АПК Кяхтинского района. Данные: data.json (открытые данные администрации района)
const C = {green:'#3f6b3a', wheat:'#c8962e', clay:'#a4553a', brown:'#6b4f3a', grey:'#b9b3a3', up:'#2f7d3a', down:'#b23b2c'};
const fmt = (v, d = 0) => v == null ? '—' : Number(v).toLocaleString('ru-RU', {maximumFractionDigits: d});
Chart.defaults.font.family = '"PT Sans", Arial, sans-serif';
Chart.defaults.color = '#3a3c34';

let D, rows = [], built = {};

fetch('data.json').then(r => r.json()).then(d => { D = d; init(); });

function init() {
  rows = buildRows();
  kpis();
  document.getElementById('alert').innerHTML =
    `<b>Внимание:</b> из-за почвенной засухи в 2025 г. погибло ${fmt(D.drought.lost_ha)} га посевов зерновых; ` +
    `валовой сбор зерна — ${fmt(D.crops[0].harvest)} ц (${D.crops[0].harvest_pct}% к 2024 г.).`;
  document.getElementById('foot').innerHTML =
    `Источник: ${D.meta.source} — <a href="${D.meta.source_url}" target="_blank" rel="noopener">${D.meta.source_url}</a>. ` +
    `Значения 2024 г. рассчитаны по опубликованным процентам к прошлому году. Обновлено: ${D.meta.updated}. ` +
    `Курсовая работа «Проектный практикум», Литвинцев И. П., БГСХА, 2026.`;
  overview();
  document.querySelectorAll('#nav button').forEach(b => b.onclick = () => show(b.dataset.s));
  const g = document.getElementById('grp');
  [...new Set(rows.map(r => r.group))].forEach(x => g.insertAdjacentHTML('beforeend', `<option>${x}</option>`));
  document.getElementById('q').oninput = table;
  g.onchange = table;
  document.getElementById('csv').onclick = csv;
}

function show(id) {
  document.querySelectorAll('#nav button').forEach(b => b.classList.toggle('on', b.dataset.s === id));
  document.querySelectorAll('main section').forEach(s => s.classList.toggle('on', s.id === id));
  if (built[id]) return;
  built[id] = true;
  ({crops, livestock, economy, plan, map, data: table})[id]?.();
}

function kpi(label, value, pct, unit = '') {
  const d = pct == null ? '' : (pct >= 100
    ? `<span class="up">▲ ${fmt(pct - 100, 1)}% к 2024</span>`
    : `<span class="down">▼ ${fmt(100 - pct, 1)}% к 2024</span>`);
  return `<div class="kpi"><div class="l">${label}</div><div class="v">${value}${unit ? ' <small>' + unit + '</small>' : ''}</div><div class="d">${d}</div></div>`;
}

function kpis() {
  const L = n => D.livestock.find(x => x.name === n), P = n => D.production.find(x => x.name === n), E = n => D.economy.find(x => x.name.startsWith(n));
  document.getElementById('kpis').innerHTML = [
    kpi('Посевы зерновых', fmt(D.crops[0].area), D.crops[0].area_pct, 'га'),
    kpi('Валовой сбор зерна', fmt(D.crops[0].harvest), D.crops[0].harvest_pct, 'ц'),
    kpi('Поголовье КРС', fmt(L('КРС').v2025), L('КРС').pct, 'гол.'),
    kpi('Производство мяса', fmt(P('Мясо').v2025), P('Мясо').pct, 'ц'),
    kpi('Производство молока', fmt(P('Молоко').v2025), P('Молоко').pct, 'ц'),
    kpi('Инвестиции', fmt(E('Инвестиции').v2025, 2), E('Инвестиции').pct, 'млн ₽'),
    kpi('Господдержка', fmt(E('Господдержка').v2025, 1), E('Господдержка').pct, 'млн ₽'),
    kpi('Занято в АПК', fmt(D.employment.reduce((s, x) => s + x[1], 0)), null, 'чел.')
  ].join('');
}

function bar(id, labels, sets, opt = {}) {
  return new Chart(document.getElementById(id), {
    type: 'bar', data: {labels, datasets: sets},
    options: Object.assign({responsive: true, plugins: {legend: {display: sets.length > 1}},
      scales: {y: {beginAtZero: true, ticks: {callback: v => fmt(v)}}}}, opt)
  });
}
function donut(id, labels, data, colors) {
  return new Chart(document.getElementById(id), {type: 'doughnut',
    data: {labels, datasets: [{data, backgroundColor: colors, borderColor: '#fffdf8', borderWidth: 2}]},
    options: {plugins: {legend: {position: 'right'}}}});
}

function overview() {
  const items = [
    ...D.crops.filter(c => c.harvest_pct).map(c => ['Сбор: ' + c.name, c.harvest_pct]),
    ...D.livestock.map(l => ['Поголовье: ' + l.name, l.pct]),
    ...D.production.filter(p => p.pct).map(p => [p.name, p.pct]),
    ...D.economy.filter(e => e.pct).map(e => [e.name, e.pct])
  ].map(([n, p]) => [n, +(p - 100).toFixed(1)]).sort((a, b) => a[1] - b[1]);
  bar('chDelta', items.map(i => i[0]), [{label: 'Δ %', data: items.map(i => i[1]),
    backgroundColor: items.map(i => i[1] >= 0 ? C.up : C.down)}],
    {indexAxis: 'y', maintainAspectRatio: false, scales: {x: {ticks: {callback: v => v + '%'}}, y: {ticks: {autoSkip: false}}}});
  const s = D.structure.filter(x => x[0] !== 'ЛПХ');
  bar('chStruct', s.map(x => x[0]), [{label: 'Ед.', data: s.map(x => x[1]), backgroundColor: [C.green, C.wheat, C.brown, C.clay]}]);
  document.querySelector('#chStruct').insertAdjacentHTML('afterend', `<div class="note">Кроме того, ${fmt(D.structure[2][1])} личных подсобных хозяйств.</div>`);
}

function crops() {
  const cs = D.crops.slice(1);
  bar('chArea', cs.map(c => c.name), [
    {label: '2024', data: cs.map(c => c.area2024), backgroundColor: C.grey},
    {label: '2025', data: cs.map(c => c.area), backgroundColor: C.green}]);
  donut('chDrought', ['Убрано', 'Погибло от засухи', 'Переведено в кормовые'],
    [D.drought.harvested_ha, D.drought.lost_ha, D.drought.to_fodder_ha], [C.wheat, C.clay, C.green]);
  const h = D.crops.filter(c => c.harvest2024);
  bar('chHarvest', h.map(c => c.name), [
    {label: '2024', data: h.map(c => c.harvest2024), backgroundColor: C.grey},
    {label: '2025', data: h.map(c => c.harvest), backgroundColor: C.wheat}]);
  const y = D.crops.slice(1);
  bar('chYield', y.map(c => c.name), [{label: 'ц/га', data: y.map(c => c.yield), backgroundColor: C.brown}]);
}

function livestock() {
  bar('chHerd', D.livestock.map(l => l.name), [
    {label: '01.01.2025', data: D.livestock.map(l => l.v2024), backgroundColor: C.grey},
    {label: '01.01.2026', data: D.livestock.map(l => l.v2025), backgroundColor: C.green}]);
  document.getElementById('tblProd').innerHTML = '<table><tr><th>Продукция</th><th>2024</th><th>2025</th><th>%</th></tr>' +
    D.production.map(p => `<tr><td>${p.name}, ${p.unit}</td><td>${fmt(p.v2024, 1)}</td><td>${fmt(p.v2025, 1)}</td>` +
      `<td class="${p.pct >= 100 ? 'up' : 'down'}">${p.pct}</td></tr>`).join('') + '</table>';
}

function economy() {
  const e = D.economy.filter(x => x.v2024);
  bar('chEco', e.map(x => x.name), [
    {label: '2024', data: e.map(x => x.v2024), backgroundColor: C.grey},
    {label: '2025', data: e.map(x => x.v2025), backgroundColor: C.wheat}]);
  donut('chJobs', D.employment.map(x => x[0]), D.employment.map(x => x[1]), [C.green, C.wheat, C.brown]);
}

function plan() {
  const p = D.plan2026, c = n => D.crops.find(x => x.name === n);
  const lab = ['Зерновые', 'Пшеница', 'Овёс', 'Ячмень', 'Картофель', 'Овощи'];
  bar('chPlan', lab, [
    {label: 'Факт 2025', data: [c('Зерновые всего').area, c('Пшеница').area, c('Овёс').area, c('Ячмень').area, c('Картофель').area, c('Овощи').area], backgroundColor: C.grey},
    {label: 'План 2026', data: [p.grain, p.wheat, p.oats, p.barley, p.potato, p.veg], backgroundColor: C.green}]);
  donut('chPlanGrain', ['Пшеница', 'Овёс', 'Ячмень', 'Рожь'], [p.wheat, p.oats, p.barley, p.rye], [C.wheat, C.green, C.brown, C.clay]);
}

function map() {
  const m = L.map('map').setView(D.meta.center, 8);
  m.attributionControl.setPrefix('Leaflet');
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {attribution: '© OpenStreetMap'}).addTo(m);
  L.circleMarker(D.meta.center, {radius: 10, color: '#23251f', weight: 2, fillColor: C.green, fillOpacity: 1}).addTo(m).bindPopup(
    `<b>г. Кяхта — центр района</b><br>СХО: 4, К(Ф)Х: 52, ЛПХ: 3711<br>Зерновые 2025: ${fmt(D.crops[0].area)} га<br>КРС: ${fmt(D.livestock[0].v2025)} гол.`).openPopup();
  L.circle(D.meta.center, {radius: 45000, color: C.green, fillOpacity: .06}).addTo(m);
}

function buildRows() {
  const r = [];
  D.crops.forEach(c => {
    r.push({group: 'Растениеводство', name: 'Площадь: ' + c.name, unit: 'га', v2024: c.area2024, v2025: c.area, plan: c.plan2026 ?? null});
    r.push({group: 'Растениеводство', name: 'Сбор: ' + c.name, unit: 'ц', v2024: c.harvest2024 ?? null, v2025: c.harvest, plan: null});
  });
  D.livestock.forEach(l => r.push({group: 'Животноводство', name: 'Поголовье: ' + l.name, unit: 'гол.', v2024: l.v2024, v2025: l.v2025, plan: null}));
  D.production.forEach(p => r.push({group: 'Животноводство', name: p.name, unit: p.unit, v2024: p.v2024, v2025: p.v2025, plan: null}));
  D.economy.forEach(e => r.push({group: 'Экономика', name: e.name, unit: e.unit, v2024: e.v2024 ?? null, v2025: e.v2025, plan: null}));
  D.employment.forEach(e => r.push({group: 'Кадры', name: 'Занято: ' + e[0], unit: 'чел.', v2024: null, v2025: e[1], plan: null}));
  return r;
}

function filtered() {
  const q = document.getElementById('q').value.toLowerCase(), g = document.getElementById('grp').value;
  return rows.filter(r => (!g || r.group === g) && r.name.toLowerCase().includes(q));
}

function table() {
  document.getElementById('tbl').innerHTML = '<table><tr><th>Показатель</th><th>Раздел</th><th>Ед.</th><th>2024</th><th>2025</th><th>Δ, %</th><th>План 2026</th></tr>' +
    filtered().map(r => {
      const d = r.v2024 ? (r.v2025 / r.v2024 * 100 - 100) : null;
      return `<tr><td>${r.name}</td><td>${r.group}</td><td>${r.unit}</td><td>${fmt(r.v2024, 1)}</td><td>${fmt(r.v2025, 1)}</td>` +
        `<td class="${d == null ? '' : d >= 0 ? 'up' : 'down'}">${d == null ? '—' : fmt(d, 1)}</td><td>${fmt(r.plan, 1)}</td></tr>`;
    }).join('') + '</table>';
}

function csv() {
  const h = 'Раздел;Показатель;Ед.;2024;2025;План 2026\n';
  const body = filtered().map(r => [r.group, r.name, r.unit, r.v2024 ?? '', r.v2025 ?? '', r.plan ?? ''].join(';')).join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['﻿' + h + body], {type: 'text/csv;charset=utf-8'}));
  a.download = 'apk_kyakhta.csv';
  a.click();
}
