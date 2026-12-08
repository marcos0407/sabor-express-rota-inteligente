const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[char]);
const quantity = (value) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(value);
let products = [];
let donors = [];
let toastTimer;

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) }
  });
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const result = isJson ? await response.json() : null;
  if (!response.ok) throw new Error(result?.error || "Não foi possível concluir a operação.");
  return result;
}

function toast(message, error = false) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.toggle("error", error);
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), 3200);
}

function showEmpty(message) {
  return `<p class="empty-note">${escapeHtml(message)}</p>`;
}

function movementTable(rows) {
  if (!rows.length) return showEmpty("Nenhuma movimentação encontrada.");
  return `<div class="table-wrap"><table><thead><tr><th>Data</th><th>Tipo</th><th>Produto</th><th>Quantidade</th><th>Doador / destino</th><th>Observações</th></tr></thead><tbody>${rows.map((row) => {
    const dateText = new Date(row.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
    const counterpart = row.kind === "entrada" ? row.donor : row.recipient;
    return `<tr><td>${dateText}</td><td><span class="movement-kind ${row.kind === "entrada" ? "in" : "out"}">${row.kind === "entrada" ? "↑ Entrada" : "↓ Saída"}</span></td><td><strong>${escapeHtml(row.product)}</strong></td><td>${quantity(row.quantity)} ${escapeHtml(row.unit)}</td><td>${escapeHtml(counterpart || "—")}</td><td>${escapeHtml(row.notes || "—")}</td></tr>`;
  }).join("")}</tbody></table></div>`;
}

async function loadDashboard() {
  const data = await api("/api/dashboard");
  $("#summary").innerHTML = [
    ["▤", data.counts.products, "Produtos cadastrados"],
    ["♡", data.counts.donors, "Doadores registrados"],
    ["↕", data.counts.today, "Movimentações hoje"]
  ].map(([icon, value, label]) => `<article class="stat-card"><span class="stat-icon">${icon}</span><div><strong>${value}</strong><span>${label}</span></div></article>`).join("");
  $("#low-alerts").innerHTML = data.low_stock.length ? data.low_stock.map((item) => `<div class="alert-row"><strong>${escapeHtml(item.name)}</strong><span>${quantity(item.available)} ${escapeHtml(item.unit)} · mínimo ${quantity(item.min_stock)}</span></div>`).join("") : showEmpty("Nenhum item abaixo do estoque mínimo.");
  $("#expiry-alerts").innerHTML = data.expiring.length ? data.expiring.map((item) => `<div class="alert-row"><strong>${escapeHtml(item.product)}</strong><span>${quantity(item.quantity)} ${escapeHtml(item.unit)} · ${item.days_left === 0 ? "vence hoje" : `${item.days_left} dias`}</span></div>`).join("") : showEmpty("Nenhum produto vencendo nos próximos 30 dias.");
  $("#expired-panel").hidden = !data.expired.length;
  $("#expired-alerts").innerHTML = data.expired.map((item) => `<div class="alert-row"><strong>${escapeHtml(item.product)}</strong><span>${quantity(item.quantity)} ${escapeHtml(item.unit)} · vencido em ${new Date(`${item.expires_at}T00:00:00`).toLocaleDateString("pt-BR")}</span></div>`).join("");
  $("#recent-movements").innerHTML = movementTable(data.recent);
}

async function loadProducts(search = "") {
  products = await api(`/api/products?q=${encodeURIComponent(search)}`);
  $("#product-count").textContent = `${products.length} ${products.length === 1 ? "produto" : "produtos"}`;
  $("#products-table").innerHTML = products.length ? `<div class="table-wrap"><table><thead><tr><th>Produto</th><th>Categoria</th><th>Disponível</th><th>Mínimo</th><th>Situação</th></tr></thead><tbody>${products.map((item) => {
    const low = Number(item.available) <= Number(item.min_stock) && Number(item.min_stock) > 0;
    const expired = Number(item.expired) > 0;
    const availability = `<span class="badge ${low ? "warning" : ""}">${quantity(item.available)} ${escapeHtml(item.unit)}</span>${expired ? ` <span class="badge danger">${quantity(item.expired)} vencido</span>` : ""}`;
    return `<tr><td><strong>${escapeHtml(item.name)}</strong></td><td>${escapeHtml(item.category)}</td><td>${availability}</td><td>${quantity(item.min_stock)} ${escapeHtml(item.unit)}</td><td>${low ? '<span class="badge warning">Estoque baixo</span>' : '<span class="badge">Em dia</span>'}</td></tr>`;
  }).join("")}</tbody></table></div>` : showEmpty("Nenhum produto cadastrado. Use “Novo produto” para começar.");
  updateMovementChoices();
}

async function loadDonors() {
  donors = await api("/api/donors");
  $("#donors-table").innerHTML = donors.length ? `<div class="table-wrap"><table><thead><tr><th>Nome</th><th>Contato</th><th>Cadastro</th></tr></thead><tbody>${donors.map((item) => `<tr><td><strong>${escapeHtml(item.name)}</strong></td><td>${escapeHtml(item.contact || "—")}</td><td>${new Date(item.created_at).toLocaleDateString("pt-BR")}</td></tr>`).join("")}</tbody></table></div>` : showEmpty("Nenhum doador cadastrado.");
  updateMovementChoices();
}

function updateMovementChoices() {
  const productSelect = $("#movement-product");
  const selectedProduct = productSelect.value;
  productSelect.innerHTML = `<option value="">Selecione um produto</option>${products.map((item) => `<option value="${item.id}">${escapeHtml(item.name)} · ${quantity(item.available)} ${escapeHtml(item.unit)} disponíveis</option>`).join("")}`;
  if (selectedProduct) productSelect.value = selectedProduct;
  const donorSelect = $("#movement-donor");
  const selectedDonor = donorSelect.value;
  donorSelect.innerHTML = `<option value="">Não informado</option>${donors.map((item) => `<option value="${item.id}">${escapeHtml(item.name)}</option>`).join("")}`;
  if (selectedDonor) donorSelect.value = selectedDonor;
}

async function loadMovements() {
  const params = new URLSearchParams();
  if ($("#movement-since").value) params.set("since", $("#movement-since").value);
  if ($("#movement-until").value) params.set("until", $("#movement-until").value);
  const suffix = params.size ? `?${params}` : "";
  $("#movements-table").innerHTML = movementTable(await api(`/api/movements${suffix}`));
  $("#export-report").href = `/api/reports.csv${suffix}`;
}

async function refreshAll() {
  await Promise.all([loadProducts($("#product-search").value), loadDonors(), loadDashboard()]);
  if ($("#page-movimentacoes").classList.contains("active")) await loadMovements();
}

function navigate(page) {
  const names = { inicio: "Visão geral", estoque: "Estoque", movimentacoes: "Movimentações", doadores: "Doadores" };
  document.querySelectorAll(".page").forEach((section) => {
    const active = section.id === `page-${page}`;
    section.classList.toggle("active", active);
    section.hidden = !active;
  });
  document.querySelectorAll(".nav-link").forEach((button) => button.classList.toggle("active", button.dataset.page === page));
  $("#page-title").textContent = names[page];
  if (page === "movimentacoes") loadMovements().catch((error) => toast(error.message, true));
}

function openMovement(kind = "entrada") {
  $("#movement-form").reset();
  $("#movement-kind").value = kind;
  $("#movement-heading").textContent = kind === "entrada" ? "Registrar doação" : "Registrar saída";
  $("#donor-field").classList.toggle("hidden", kind !== "entrada");
  $("#expiry-field").classList.toggle("hidden", kind !== "entrada");
  $("#recipient-field").classList.toggle("hidden", kind !== "saida");
  updateMovementChoices();
  $("#movement-modal").hidden = false;
  $("#movement-product").focus();
}

document.querySelectorAll("[data-page]").forEach((button) => button.addEventListener("click", (event) => {
  event.preventDefault();
  navigate(button.dataset.page);
}));
$("#show-product-form").addEventListener("click", () => $("#product-form").classList.toggle("hidden"));
$("#show-donor-form").addEventListener("click", () => $("#donor-form").classList.toggle("hidden"));
document.querySelectorAll("[data-cancel]").forEach((button) => button.addEventListener("click", () => {
  $(`#${button.dataset.cancel}`).classList.add("hidden");
}));
$("#quick-movement").addEventListener("click", () => openMovement());
$("#close-movement").addEventListener("click", () => { $("#movement-modal").hidden = true; });
$("#cancel-movement").addEventListener("click", () => { $("#movement-modal").hidden = true; });
$("#movement-kind").addEventListener("change", (event) => {
  const outgoing = event.target.value === "saida";
  $("#movement-heading").textContent = outgoing ? "Registrar saída" : "Registrar doação";
  $("#donor-field").classList.toggle("hidden", outgoing);
  $("#expiry-field").classList.toggle("hidden", outgoing);
  $("#recipient-field").classList.toggle("hidden", !outgoing);
});
$("#product-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.currentTarget));
  form.min_stock = Number(form.min_stock);
  try {
    await api("/api/products", { method: "POST", body: JSON.stringify(form) });
    event.currentTarget.reset();
    $("#product-form").classList.add("hidden");
    toast("Produto cadastrado.");
    await refreshAll();
  } catch (error) { toast(error.message, true); }
});
$("#donor-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.currentTarget));
  try {
    await api("/api/donors", { method: "POST", body: JSON.stringify(form) });
    event.currentTarget.reset();
    $("#donor-form").classList.add("hidden");
    toast("Doador cadastrado.");
    await refreshAll();
  } catch (error) { toast(error.message, true); }
});
$("#movement-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.currentTarget));
  form.product_id = Number(form.product_id);
  form.quantity = Number(form.quantity);
  if (form.donor_id) form.donor_id = Number(form.donor_id);
  else delete form.donor_id;
  try {
    await api("/api/movements", { method: "POST", body: JSON.stringify(form) });
    $("#movement-modal").hidden = true;
    toast(form.kind === "entrada" ? "Doação registrada." : "Saída registrada.");
    await refreshAll();
  } catch (error) { toast(error.message, true); }
});
$("#apply-filters").addEventListener("click", () => loadMovements().catch((error) => toast(error.message, true)));
$("#product-search").addEventListener("input", (event) => {
  clearTimeout(event.currentTarget.searchTimer);
  event.currentTarget.searchTimer = setTimeout(() => loadProducts(event.target.value).catch((error) => toast(error.message, true)), 180);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") $("#movement-modal").hidden = true;
});

refreshAll().catch((error) => toast(error.message, true));
