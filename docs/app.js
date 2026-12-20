'use strict';

const $ = selector => document.querySelector(selector);
const money = new Intl.NumberFormat('ru-RU', {
  style: 'currency', currency: 'RUB', minimumFractionDigits: 0, maximumFractionDigits: 2,
});
const asRubles = kopecks => kopecks === null ? 'Уточняется' : money.format(kopecks / 100);
const filterButtons = document.querySelectorAll('[data-filter]');
const stages = ['received', 'matching', 'offer'];
let order;
let view;
let filter = 'all';

function showPayer(payer) {
  const fields = [
    ['Плательщик', payer.name], ['ИНН', payer.inn], ['КПП', payer.kpp],
    ['Адрес', payer.address], ['Эл. почта', payer.email],
  ];
  $('#company').textContent = payer.name;
  for (const [label, value] of fields) {
    const term = document.createElement('dt');
    const description = document.createElement('dd');
    term.textContent = label;
    description.textContent = value;
    $('#payer dl').append(term, description);
  }
  $('#payer p').textContent = payer.note;
}

function showProgress(stage) {
  const total = view.items.length;
  const n = view.matched;
  $('#progress').textContent = n ? `Подобрано ${n} из ${total} позиций` : 'Заявка получена';
  const segments = view.items.map((item, index) => {
    const part = document.createElement('span');
    if (index < n) part.className = 'filled';
    return part;
  });
  $('.bar').replaceChildren(...segments);

  const message = $('#message');
  const pending = view.items.filter(item => item.status === 'pending');
  if (stage === 'received') {
    message.textContent = `Проверим все ${total} позиций и начнём подбор. От вас пока ничего не требуется.`;
  } else {
    const link = document.createElement('button');
    link.className = 'link';
    link.textContent = pending.length === 1
      ? pending[0].clientName.replace(/^Тройник/, 'тройник')
      : `ещё ${pending.length} позиции`;
    link.addEventListener('click', () => {
      $('#query').value = '';
      selectFilter('pending');
      $('#items-title').focus({ preventScroll: true });
      $('#items').scrollIntoView({ block: 'start' });
    });
    const prefix = pending.length === 1 ? 'Ещё подбираем ' : 'Подбираем ';
    message.replaceChildren(prefix, link, '. Сейчас от вас ничего не требуется.');
  }

  const current = stages.indexOf(stage);
  document.querySelectorAll('.timeline li').forEach((item, index) => {
    if (index === 1) item.textContent = current > 1 ? 'Подбор начат' : 'Подбор товаров';
    item.classList.toggle('done', index < current);
    if (index === current) item.setAttribute('aria-current', 'step');
    else item.removeAttribute('aria-current');
    const state = index < current ? 'Пройдено' : index === current ? 'Сейчас' : 'Впереди';
    item.setAttribute('aria-label', `${state}. ${item.textContent}`);
  });
}

function showInvoice() {
  const { invoice, matched, totalKopecks } = view;
  $('#total').textContent = asRubles(totalKopecks);
  $('#explanation').textContent = matched
    ? `За ${matched} позиций. Итог может измениться.`
    : 'Стоимость появится после подбора товаров.';
  $('#document').hidden = !invoice;
  $('#not-issued').hidden = Boolean(invoice);
  $('#payment').hidden = !invoice;
  $('#invoice-title').textContent = invoice ? `Счёт № ${invoice.number}` : 'Предварительная сумма';
  if (!invoice) {
    $('.download').removeAttribute('href');
    $('#payment').textContent = '';
    return;
  }
  $('.download').href = invoice.url;
  $('#payment').textContent = { unpaid: 'Не оплачен', paid: 'Оплачен' }[invoice.paymentStatus];
  $('#payment').classList.toggle('paid', invoice.paymentStatus === 'paid');
}

function productRow(product) {
  const row = $('#product').content.firstElementChild.cloneNode(true);
  const pending = product.status === 'pending';
  const text = (selector, value) => { row.querySelector(selector).textContent = value; };
  row.classList.toggle('pending', pending);
  // Похожие типоразмеры используют общую условную пиктограмму.
  const part = ({ 2: 1, 10: 5 })[product.id] ?? product.id;
  row.querySelector('use').setAttribute('href', `#part-${part}`);
  text('.client', product.clientName);
  text('.supplier', pending ? 'Подбираем товар' : product.supplierName);
  text('small', pending ? 'В итог не входит' : product.supplierSku);
  text('.qty', `${product.quantity} ${product.unit}`);
  text('.price', pending ? '—' : asRubles(product.unitPriceKopecks));
  text('.sum', pending ? '—' : asRubles(product.lineTotalKopecks));
  const eta = product.shippingEta?.replace('-', '–') ?? 'Уточняем';
  const suffix = ' после оплаты';
  text('.shipping strong', eta.endsWith(suffix) ? eta.slice(0, -suffix.length) : eta);
  text('.after', eta.endsWith(suffix) ? suffix : '');
  return row;
}

// Фильтры меняют только видимую часть списка. Сумма счёта остаётся прежней.
function showRows() {
  const words = $('#query').value.trim().toLowerCase().split(/\s+/);
  const rows = view.items.filter(item => {
    if (filter !== 'all' && item.status !== filter) return false;
    const line = [item.clientName, item.supplierName, item.supplierSku].join(' ').toLowerCase();
    return words.every(word => line.includes(word));
  });
  $('#rows').replaceChildren(...rows.map(productRow));
  $('table').hidden = rows.length === 0;
  $('#empty').hidden = rows.length !== 0;
  $('#shown').textContent = `Показано ${rows.length} из ${view.items.length}`;
  $('#caption').textContent = view.invoice
    ? `В счёт входят только подобранные товары · ${asRubles(view.totalKopecks)}`
    : 'Учебная заявка';
  $('#announcement').textContent = $('#shown').textContent;
}

function selectFilter(value) {
  filter = value;
  for (const button of filterButtons) {
    button.setAttribute('aria-pressed', String(button.dataset.filter === filter));
  }
  showRows();
}

function showStage(key) {
  const stage = stages.includes(key) ? key : 'offer';
  view = order.stages[stage];
  $('#scenario').value = stage;
  $('#query').value = '';
  showProgress(stage);
  showInvoice();
  const all = view.items.length;
  const counts = { all, matched: view.matched, pending: all - view.matched };
  for (const button of filterButtons) {
    button.querySelector('span').textContent = counts[button.dataset.filter];
  }
  selectFilter('all');
  $('#announcement').textContent = `${$('#progress').textContent}. ${$('#total').textContent}`;
}

function fromLocation() {
  showStage(new URL(location.href).searchParams.get('scenario'));
}

function init() {
  order = JSON.parse($('#data').textContent);
  $('#title').textContent = `Заявка № ${order.number}`;
  document.title = `${$('#title').textContent} · Плазма`;
  showPayer(order.payer);
  fromLocation();
  $('#order').hidden = false;

  $('#scenario').addEventListener('change', event => {
    const key = event.target.value;
    showStage(key);
    if (location.protocol === 'file:') return;
    const url = new URL(location.href);
    url.searchParams.set('scenario', key);
    url.hash = '';
    history.pushState(null, '', url);
  });
  window.addEventListener('popstate', fromLocation);
  for (const button of filterButtons) {
    button.addEventListener('click', () => selectFilter(button.dataset.filter));
  }
  $('#query').addEventListener('input', showRows);
  $('#reset').addEventListener('click', () => {
    $('#query').value = '';
    selectFilter('all');
    $('#query').focus();
  });
  document.querySelectorAll('[aria-controls="payer"]').forEach(button => {
    button.addEventListener('click', () => $('#payer').showModal());
  });
  $('#payer').addEventListener('click', event => {
    const dialog = $('#payer');
    const box = dialog.getBoundingClientRect();
    const outside = event.clientX < box.left || event.clientX > box.right
      || event.clientY < box.top || event.clientY > box.bottom;
    if (event.target === dialog && outside) dialog.close();
  });
}

try {
  init();
} catch (error) {
  $('#error').hidden = false;
  console.error(error);
}
