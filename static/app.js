const byId = id => document.getElementById(id);
const fileInput = byId('file');
const drop = byId('drop');
const previewButton = byId('preview');
const sampleButton = byId('sample');
const invoiceButton = byId('create-invoice');
const verifyButton = byId('verify');
const analyzeButton = byId('analyze');
const consent = byId('consent');
const workspaceToken = document.querySelector('meta[name="workspace-token"]').content;
let selectedFile;
let invoice;
let paid = false;
let busy = false;

function notice(message = '', isError = false) {
  const box = byId('notice');
  box.textContent = message;
  box.hidden = !message;
  box.classList.toggle('error', isError);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {...options.headers, 'X-Workspace-Token': workspaceToken},
    signal: AbortSignal.timeout(24000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The request could not be completed.');
  return data;
}

function refreshButtons() {
  fileInput.disabled = busy;
  sampleButton.disabled = busy;
  previewButton.disabled = busy || !selectedFile;
  if (invoiceButton) {
    invoiceButton.hidden = Boolean(invoice && !['delivered', 'failed'].includes(invoice.state));
    invoiceButton.disabled = busy || !selectedFile;
    invoiceButton.textContent = invoice ? 'Create another testnet invoice' : 'Create testnet invoice';
    verifyButton.disabled = busy;
  }
  if (analyzeButton) {
    byId('analyze-controls').hidden = !paid || invoice?.state !== 'ready';
    analyzeButton.disabled = busy || !selectedFile || !consent.checked;
  }
}

async function run(action) {
  if (busy) return;
  busy = true;
  refreshButtons();
  try {
    await action();
  } catch (error) {
    notice(error.message, true);
  } finally {
    busy = false;
    refreshButtons();
  }
}

function selectFile(file) {
  if (consent) consent.checked = false;
  selectedFile = undefined;
  let kind = file.name.split('.').pop().toLowerCase();
  if (!['pdf', 'txt'].includes(kind) || !file.size || file.size > 4 * 1024 * 1024) {
    byId('file-name').textContent = 'Choose a PDF or TXT file';
    notice('Choose a non-empty PDF or TXT file of up to 4 MB.', true);
  } else {
    selectedFile = {file, kind};
    byId('file-name').textContent = file.name;
    notice();
  }
  refreshButtons();
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function renderReport(result) {
  const {report, source, model, cost_usd: cost} = result;
  byId('empty').hidden = true;
  byId('source').hidden = false;
  byId('source').textContent = source;
  const target = byId('report');
  target.hidden = false;
  target.replaceChildren();
  const section = title => {
    const block = element('section', null, 'report-section');
    block.append(element('h3', title));
    target.append(block);
    return block;
  };
  section('Summary').append(element('p', report.summary));
  const risks = section('Risk findings');
  if (!report.risks.length) risks.append(element('p', 'No material risks flagged within this review.'));
  for (const risk of report.risks) {
    const row = element('article', null, 'risk');
    const title = element('h4', risk.title);
    title.append(element('span', risk.severity, `severity ${risk.severity}`));
    row.append(title, element('p', risk.impact), element('blockquote', risk.evidence));
    risks.append(row);
  }
  const actions = section('Recommended next steps');
  if (report.recommendations.length) {
    const list = element('ol');
    for (const item of report.recommendations) list.append(element('li', item));
    actions.append(list);
  } else {
    actions.append(element('p', 'No additional steps suggested.'));
  }
  if (model || cost) {
    target.append(element('p', [model, cost ? `Inference cost $${cost} USD` : ''].filter(Boolean).join(' · '), 'helper'));
  }
}

function upload(path, external = false) {
  const headers = {'Content-Type': 'application/octet-stream', 'X-Document-Type': selectedFile.kind};
  if (external) headers['X-Overpay-Consent'] = 'yes';
  return api(path, {method: 'POST', body: selectedFile.file, headers});
}

function showInvoice(data) {
  invoice = data;
  paid = false;
  byId('invoice').hidden = false;
  byId('payment-qr').src = data.qr;
  byId('payment-address').textContent = data.address;
  byId('wallet-link').href = data.uri;
  byId('payment-status').textContent = `Waiting for ${data.confirmations_required} confirmation(s).`;
  refreshButtons();
}

async function checkPayment() {
  const result = await api(`/api/invoices/${invoice.id}/payment`);
  paid = result.paid;
  const status = byId('payment-status');
  status.textContent = paid ? `Confirmed · ${result.received} TAZ received` :
    `${result.received} of ${invoice.amount} TAZ confirmed. Check again after the next block.`;
  for (const txid of result.txids) status.append(element('code', txid, 'txids'));
  notice();
}

async function pollReport() {
  for (let attempt = 0; attempt < 24; attempt += 1) {
    const result = await api(`/api/invoices/${invoice.id}/analysis`);
    invoice.state = result.state;
    if (result.state === 'delivered') {
      renderReport(result);
      notice('Overpay analysis delivered.');
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 2500));
  }
  notice('The order is still pending. Check payment or reload this workspace to check its status again.');
}

fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) selectFile(fileInput.files[0]);
  fileInput.value = '';
});
drop.addEventListener('dragover', event => {
  event.preventDefault();
  if (!busy) drop.classList.add('over');
});
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', event => {
  event.preventDefault();
  drop.classList.remove('over');
  if (!busy && event.dataTransfer.files[0]) selectFile(event.dataTransfer.files[0]);
});
sampleButton.addEventListener('click', () => run(async () => {
  const response = await fetch('/sample.txt');
  if (!response.ok) throw new Error('Could not load the sample.');
  selectFile(new File([await response.blob()], 'vendor-agreement.txt', {type: 'text/plain'}));
}));
previewButton.addEventListener('click', () => run(async () => {
  notice('Reviewing the document locally…');
  renderReport(await upload('/api/preview'));
  notice();
}));

if (invoiceButton) {
  invoiceButton.addEventListener('click', () => run(async () => {
    notice('Creating a shielded testnet invoice…');
    const {invoice: data} = await api(`/api/invoices${invoice ? '?new=1' : ''}`, {method: 'POST'});
    showInvoice(data);
    notice();
  }));
  verifyButton.addEventListener('click', () => run(async () => {
    await checkPayment();
    if (['submitting', 'ordered', 'delivered'].includes(invoice.state)) await pollReport();
  }));
  byId('copy').addEventListener('click', () => run(async () => {
    await navigator.clipboard.writeText(invoice.address);
    notice('Testnet address copied.');
  }));
  run(async () => {
    const {invoice: existing} = await api('/api/invoices/current');
    if (!existing) return;
    showInvoice(existing);
    try {
      await checkPayment();
    } catch (error) {
      byId('payment-status').textContent = error.message;
    }
    if (['submitting', 'ordered', 'delivered'].includes(existing.state)) await pollReport();
  });
}
if (analyzeButton) {
  consent.addEventListener('change', refreshButtons);
  analyzeButton.addEventListener('click', () => run(async () => {
    notice('Submitting the extracted text to Overpay…');
    try {
      const result = await upload(`/api/invoices/${invoice.id}/analysis`, true);
      invoice.state = result.state;
    } catch (error) {
      const {invoice: current} = await api('/api/invoices/current');
      if (current) invoice.state = current.state;
      throw error;
    }
    notice('Waiting for Overpay to deliver the report…');
    await pollReport();
  }));
}
