// ====================================================
// STATE MANAGEMENT & AUTH
// ====================================================
let currentTab = 'analytics';
let currentMonth = '';
let priceReferencesCache = [];
let chartIncome = null;
let chartExpense = null;
let chartTrend = null;
let priceSearchTimeout = null;

let currentUser = null;
let authToken = localStorage.getItem('bujang_auth_token') || null;
let currentAuthMode = 'login'; // 'login' or 'register'

// Currency Formatter
function formatRupiah(number) {
  if (number === null || number === undefined || isNaN(number)) return 'Rp 0';
  return new Intl.NumberFormat('id-ID', {
    style: 'currency',
    currency: 'IDR',
    maximumFractionDigits: 0
  }).format(number);
}

// Format Date YYYY-MM-DD to Indonesian local date
function formatIndoDate(dateStr) {
  if (!dateStr) return '-';
  const parts = dateStr.split('-');
  if (parts.length !== 3) return dateStr;
  const d = new Date(parts[0], parts[1] - 1, parts[2]);
  return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
}

// Toast Notification
function showToast(message, type = 'success') {
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toastMessage');
  const toastIcon = document.getElementById('toastIcon');
  
  toastMsg.textContent = message;
  toast.className = `fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl shadow-xl flex items-center gap-3 text-sm transform transition-all duration-300 translate-y-0 opacity-100 ${
    type === 'success' ? 'bg-emerald-900 text-emerald-100 border border-emerald-700' : 'bg-rose-900 text-rose-100 border border-rose-700'
  }`;
  
  toastIcon.innerHTML = type === 'success' 
    ? '<i data-lucide="check-circle" class="w-5 h-5 text-emerald-400"></i>'
    : '<i data-lucide="alert-circle" class="w-5 h-5 text-rose-400"></i>';
    
  if (window.lucide) lucide.createIcons();
  
  setTimeout(() => {
    toast.className += ' translate-y-20 opacity-0 pointer-events-none';
  }, 3500);
}

// Authenticated Fetch Wrapper
async function authFetch(url, options = {}) {
  const headers = options.headers || {};
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }
  options.headers = headers;

  const res = await fetch(url, options);
  if (res.status === 401) {
    // Token expired or invalid
    localStorage.removeItem('bujang_auth_token');
    authToken = null;
    currentUser = null;
    openAuthModal('login');
    throw new Error('Autentikasi diperlukan');
  }
  return res;
}

// ====================================================
// AUTHENTICATION LOGIC (MULTI-USER PRIVATE)
// ====================================================
async function initAuth() {
  if (!authToken) {
    // If no token exists, log in automatically as the pre-seeded demo user (Budi Santoso)
    await quickLoginDemo(true);
    return;
  }

  try {
    const res = await fetch('/api/auth/me', {
      headers: { 'Authorization': `Bearer ${authToken}` }
    });
    if (res.ok) {
      currentUser = await res.json();
      updateUserNavbar();
    } else {
      await quickLoginDemo(true);
    }
  } catch (err) {
    await quickLoginDemo(true);
  }
}

function updateUserNavbar() {
  if (currentUser) {
    document.getElementById('userNameNav').textContent = currentUser.name.split(' ')[0];
    document.getElementById('userDropdownName').textContent = currentUser.name;
    document.getElementById('userDropdownEmail').textContent = currentUser.email;
  }
  if (window.lucide) lucide.createIcons();
}

function toggleUserDropdown() {
  const dd = document.getElementById('userDropdown');
  dd.classList.toggle('hidden');
}

// Close dropdown on outside click
document.addEventListener('click', (e) => {
  const btn = document.getElementById('userAccountBtn');
  const dd = document.getElementById('userDropdown');
  if (btn && dd && !btn.contains(e.target) && !dd.contains(e.target)) {
    dd.classList.add('hidden');
  }
});

function openAuthModal(mode = 'login') {
  currentAuthMode = mode;
  switchAuthTab(mode);
  document.getElementById('authForm').reset();
  document.getElementById('authModal').classList.remove('hidden');
  document.getElementById('userDropdown').classList.add('hidden');
  if (window.lucide) lucide.createIcons();
}

function closeAuthModal() {
  document.getElementById('authModal').classList.add('hidden');
}

function switchAuthTab(mode) {
  currentAuthMode = mode;
  const nameField = document.getElementById('authNameField');
  const nameInput = document.getElementById('authNameInput');
  const tabLogin = document.getElementById('authTabLogin');
  const tabRegister = document.getElementById('authTabRegister');
  const modalTitle = document.getElementById('authModalTitle');
  const modalDesc = document.getElementById('authModalDesc');
  const submitBtn = document.getElementById('authSubmitBtn');

  if (mode === 'register') {
    nameField.classList.remove('hidden');
    nameInput.required = true;
    tabRegister.className = 'flex-1 py-1.5 rounded-lg bg-white shadow-sm text-emerald-800 transition font-bold';
    tabLogin.className = 'flex-1 py-1.5 rounded-lg text-slate-500 transition font-medium';
    modalTitle.textContent = 'Daftar Akun Baru';
    modalDesc.textContent = 'Buat buku kas privat Anda sendiri di Bujang.';
    submitBtn.textContent = 'Daftarkan Akun Privat';
  } else {
    nameField.classList.add('hidden');
    nameInput.required = false;
    tabLogin.className = 'flex-1 py-1.5 rounded-lg bg-white shadow-sm text-emerald-800 transition font-bold';
    tabRegister.className = 'flex-1 py-1.5 rounded-lg text-slate-500 transition font-medium';
    modalTitle.textContent = 'Masuk ke Bujang';
    modalDesc.textContent = 'Akses buku anggaran & rekap biaya privat Anda.';
    submitBtn.textContent = 'Masuk ke Akun';
  }
}

async function submitAuth(e) {
  e.preventDefault();
  const email = document.getElementById('authEmailInput').value.trim();
  const password = document.getElementById('authPasswordInput').value;

  try {
    let url = '/api/auth/login';
    let body = { email, password };

    if (currentAuthMode === 'register') {
      url = '/api/auth/register';
      body = {
        name: document.getElementById('authNameInput').value.trim(),
        email,
        password
      };
    }

    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });

    if (res.ok) {
      const data = await res.json();
      authToken = data.access_token;
      currentUser = data.user;
      localStorage.setItem('bujang_auth_token', authToken);

      showToast(`Selamat datang, ${currentUser.name}!`);
      closeAuthModal();
      updateUserNavbar();
      
      // Reload current tab with fresh private data
      await loadPriceReferencesCache();
      refreshCurrentTabData();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Gagal autentikasi', 'error');
    }
  } catch (err) {
    showToast('Koneksi ke backend bermasalah', 'error');
  }
}

async function quickLoginDemo(silent = false) {
  try {
    const res = await fetch('/api/auth/demo', { method: 'POST' });
    if (res.ok) {
      const data = await res.json();
      authToken = data.access_token;
      currentUser = data.user;
      localStorage.setItem('bujang_auth_token', authToken);

      updateUserNavbar();
      if (!silent) {
        showToast('Masuk sebagai akun demo: Budi Santoso');
        closeAuthModal();
        await loadPriceReferencesCache();
        refreshCurrentTabData();
      }
    }
  } catch (err) {
    console.error('Demo login error:', err);
  }
}

function logoutUser() {
  localStorage.removeItem('bujang_auth_token');
  authToken = null;
  currentUser = null;
  showToast('Anda telah keluar');
  openAuthModal('login');
}

// ====================================================
// INITIAL SETUP
// ====================================================
document.addEventListener('DOMContentLoaded', async () => {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  currentMonth = `${year}-${month}`;
  
  const monthPicker = document.getElementById('globalMonthPicker');
  monthPicker.value = currentMonth;
  monthPicker.addEventListener('change', (e) => {
    currentMonth = e.target.value;
    const rFrom = document.getElementById('reportMonthFrom');
    const rTo = document.getElementById('reportMonthTo');
    // Laporan mengikuti bulan global kecuali pengguna sudah memilih rentang lain.
    if (rFrom) rFrom.value = currentMonth;
    if (rTo && rTo.value === rFrom?.dataset.prevMonth) rTo.value = currentMonth;
    if (rFrom) rFrom.dataset.prevMonth = currentMonth;
    refreshReportStats?.();
    resetQuickForms?.();
    refreshCurrentTabData();
  });

  const todayStr = `${year}-${month}-${String(now.getDate()).padStart(2, '0')}`;
  document.getElementById('expenseDateInput').value = todayStr;
  document.getElementById('incomeDateInput').value = todayStr;

  // Initialize auth first, then load data
  await initAuth();
  await loadPriceReferencesCache();
  loadAnalytics();
  initReportControls();
  initQuickForms();

  if (window.lucide) lucide.createIcons();
});

// Tab Switcher
function switchTab(tabId) {
  currentTab = tabId;
  if (tabId !== 'economy') ecoStopPolling();
  const sections = ['analytics', 'expenses', 'incomes', 'prices', 'budgets', 'economy', 'android'];
  
  sections.forEach(sec => {
    const el = document.getElementById(`section-${sec}`);
    const tabBtn = document.getElementById(`tab-${sec}`);
    if (sec === tabId) {
      el.classList.remove('hidden');
      el.classList.add('fade-in');
      tabBtn.className = 'tab-btn shrink-0 whitespace-nowrap flex items-center gap-2 px-3 py-1.5 rounded-lg text-emerald-700 bg-emerald-50 font-bold transition';
    } else {
      el.classList.add('hidden');
      el.classList.remove('fade-in');
      tabBtn.className = 'tab-btn shrink-0 whitespace-nowrap flex items-center gap-2 px-3 py-1.5 rounded-lg text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition';
    }
  });

  refreshCurrentTabData();
  if (window.lucide) lucide.createIcons();
}

function refreshCurrentTabData() {
  if (currentTab === 'analytics') loadAnalytics();
  else if (currentTab === 'expenses') loadExpenses();
  else if (currentTab === 'incomes') loadIncomes();
  else if (currentTab === 'prices') loadPrices();
  else if (currentTab === 'budgets') loadBudgets();
  else if (currentTab === 'economy') loadEconomy();
}

// ====================================================
// PRICE REFERENCES (KATALOG HARGA JAWA TENGAH)
// ====================================================
async function loadPriceReferencesCache() {
  try {
    const res = await authFetch('/api/prices');
    priceReferencesCache = await res.json();
    populatePriceReferenceDropdown();
  } catch (err) {
    console.error('Gagal memuat katalog harga:', err);
  }
}

function populatePriceReferenceDropdown() {
  const select = document.getElementById('expensePriceRefInput');
  select.innerHTML = '<option value="">-- Pilih Komoditas Acuan Jateng (Opsional) --</option>';
  
  const grouped = {};
  priceReferencesCache.forEach(item => {
    if (!grouped[item.category]) grouped[item.category] = [];
    grouped[item.category].push(item);
  });

  for (const [cat, items] of Object.entries(grouped)) {
    const optGroup = document.createElement('optgroup');
    optGroup.label = cat;
    items.forEach(it => {
      const opt = document.createElement('option');
      opt.value = it.id;
      opt.textContent = `${it.name} - ${formatRupiah(it.standard_price)} / ${it.unit} (${it.region})`;
      optGroup.appendChild(opt);
    });
    select.appendChild(optGroup);
  }
}

function onPriceRefSelected() {
  const select = document.getElementById('expensePriceRefInput');
  const selectedId = parseInt(select.value);
  if (!selectedId) return;

  const item = priceReferencesCache.find(p => p.id === selectedId);
  if (item) {
    document.getElementById('expenseCategoryInput').value = item.category;
    document.getElementById('expenseUnitInput').value = item.unit;
    document.getElementById('expenseUnitPriceInput').value = item.standard_price;
    if (!document.getElementById('expenseTitleInput').value) {
      document.getElementById('expenseTitleInput').value = item.name;
    }
    calculateExpenseTotal();
  }
}

function calculateExpenseTotal() {
  const qty = parseFloat(document.getElementById('expenseQtyInput').value) || 1;
  const unitPrice = parseFloat(document.getElementById('expenseUnitPriceInput').value) || 0;
  if (unitPrice > 0) {
    document.getElementById('expenseAmountInput').value = Math.round(qty * unitPrice);
  }
}

async function loadPrices() {
  const category = document.getElementById('priceFilterCategory').value;
  const search = document.getElementById('priceSearchInput').value;
  
  let url = '/api/prices?';
  if (category) url += `category=${encodeURIComponent(category)}&`;
  if (search) url += `search=${encodeURIComponent(search)}&`;

  try {
    const res = await authFetch(url);
    const data = await res.json();
    priceReferencesCache = data;

    const tbody = document.getElementById('pricesTableBody');
    document.getElementById('priceSummaryCount').textContent = `${data.length} komoditas terdaftar`;

    if (data.length === 0) {
      tbody.innerHTML = '<tr><td colspan="8" class="text-center py-8 text-slate-400">Tidak ada komoditas ditemukan.</td></tr>';
      return;
    }

    tbody.innerHTML = data.map(p => `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="py-3 px-4 font-bold text-slate-900">${p.name}</td>
        <td class="py-3 px-4">
          <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-slate-100 text-slate-700">
            ${p.category}
          </span>
        </td>
        <td class="py-3 px-4 font-medium">${p.unit}</td>
        <td class="py-3 px-4 text-right font-bold text-emerald-700">${formatRupiah(p.standard_price)}</td>
        <td class="py-3 px-4 text-right text-xs text-slate-500">
          ${formatRupiah(p.price_min)} - ${formatRupiah(p.price_max)}
        </td>
        <td class="py-3 px-4 text-xs text-slate-500">
          <div class="font-medium text-slate-700">${p.region}</div>
          <div class="truncate max-w-xs">${p.notes || '-'}</div>
        </td>
        <td class="py-3 px-4 text-center">
          ${p.is_custom 
            ? '<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-purple-100 text-purple-800 border border-purple-200">Custom Anda</span>'
            : '<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200">Acuan Jateng</span>'
          }
        </td>
        <td class="py-3 px-4 text-center">
          <div class="flex items-center justify-center gap-1">
            <button onclick="editPrice(${p.id})" title="Edit Harga" class="p-1.5 text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 rounded-lg transition">
              <i data-lucide="edit-3" class="w-4 h-4"></i>
            </button>
            ${p.is_custom ? `
              <button onclick="deletePrice(${p.id})" title="Hapus" class="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition">
                <i data-lucide="trash-2" class="w-4 h-4"></i>
              </button>
            ` : ''}
          </div>
        </td>
      </tr>
    `).join('');

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Error loadPrices:', err);
  }
}

function debounceLoadPrices() {
  clearTimeout(priceSearchTimeout);
  priceSearchTimeout = setTimeout(loadPrices, 300);
}

function openPriceModal(editItem = null) {
  document.getElementById('priceForm').reset();
  document.getElementById('priceId').value = '';
  document.getElementById('priceRegionInput').value = 'Jawa Tengah (Umum)';

  if (editItem) {
    document.getElementById('priceModalTitle').innerHTML = '<i data-lucide="edit-3" class="w-5 h-5 text-emerald-600"></i><span>Edit Acuan Harga</span>';
    document.getElementById('priceId').value = editItem.id;
    document.getElementById('priceNameInput').value = editItem.name;
    document.getElementById('priceCategoryInput').value = editItem.category;
    document.getElementById('priceUnitInput').value = editItem.unit;
    document.getElementById('priceStandardInput').value = editItem.standard_price;
    document.getElementById('priceMinInput').value = editItem.price_min || '';
    document.getElementById('priceMaxInput').value = editItem.price_max || '';
    document.getElementById('priceRegionInput').value = editItem.region || 'Jawa Tengah (Umum)';
    document.getElementById('priceNotesInput').value = editItem.notes || '';
  } else {
    document.getElementById('priceModalTitle').innerHTML = '<i data-lucide="tag" class="w-5 h-5 text-emerald-600"></i><span>Tambah Item Harga Acuan</span>';
  }

  document.getElementById('priceModal').classList.remove('hidden');
  if (window.lucide) lucide.createIcons();
}

function closePriceModal() {
  document.getElementById('priceModal').classList.add('hidden');
}

async function editPrice(id) {
  try {
    const res = await authFetch(`/api/prices/${id}`);
    const item = await res.json();
    openPriceModal(item);
  } catch (err) {
    showToast('Gagal mengambil data harga', 'error');
  }
}

async function deletePrice(id) {
  if (!confirm('Apakah Anda yakin ingin menghapus item acuan harga ini?')) return;
  try {
    const res = await authFetch(`/api/prices/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Item acuan harga berhasil dihapus');
      loadPrices();
      loadPriceReferencesCache();
    } else {
      showToast('Gagal menghapus item harga', 'error');
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

async function resetDefaultPrices() {
  if (!confirm('Kembalikan semua daftar harga standar Jawa Tengah ke nilai acuan default?')) return;
  try {
    const res = await authFetch('/api/prices/reset-defaults', { method: 'POST' });
    if (res.ok) {
      showToast('Katalog harga Jawa Tengah berhasil direset');
      loadPrices();
      loadPriceReferencesCache();
    }
  } catch (err) {
    showToast('Gagal mereset katalog harga', 'error');
  }
}

async function submitPrice(event) {
  event.preventDefault();
  const id = document.getElementById('priceId').value;
  const payload = {
    name: document.getElementById('priceNameInput').value.trim(),
    category: document.getElementById('priceCategoryInput').value,
    unit: document.getElementById('priceUnitInput').value.trim(),
    standard_price: parseFloat(document.getElementById('priceStandardInput').value),
    price_min: parseFloat(document.getElementById('priceMinInput').value) || null,
    price_max: parseFloat(document.getElementById('priceMaxInput').value) || null,
    region: document.getElementById('priceRegionInput').value.trim() || 'Jawa Tengah (Umum)',
    notes: document.getElementById('priceNotesInput').value.trim()
  };

  try {
    const url = id ? `/api/prices/${id}` : '/api/prices';
    const method = id ? 'PUT' : 'POST';
    const res = await authFetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast(id ? 'Harga acuan berhasil diperbarui' : 'Item harga baru berhasil ditambahkan');
      closePriceModal();
      loadPrices();
      loadPriceReferencesCache();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Terjadi kesalahan saat menyimpan', 'error');
    }
  } catch (err) {
    showToast('Koneksi ke backend bermasalah', 'error');
  }
}

// ====================================================
// EXPENSES (PENGELUARAN BELANJA)
// ====================================================
async function loadExpenses() {
  const cat = document.getElementById('expenseFilterCategory').value;
  const payment = document.getElementById('expenseFilterPayment').value;

  let url = `/api/expenses?month_year=${currentMonth}&`;
  if (cat) url += `category=${encodeURIComponent(cat)}&`;
  if (payment) url += `payment_method=${encodeURIComponent(payment)}&`;

  try {
    const res = await authFetch(url);
    const data = await res.json();

    // kategori buatan sendiri (iuran, cicilan, dst) ikut masuk ke dropdown filter
    syncExpenseFilterOptions([...new Set(data.map(e => e.category))]);

    const tbody = document.getElementById('expensesTableBody');
    document.getElementById('expenseSummaryCount').textContent = `${data.length} transaksi (${currentMonth})`;

    if (data.length === 0) {
      tbody.innerHTML = '<tr><td colspan="8" class="text-center py-8 text-slate-400">Belum ada catatan pengeluaran di akun Anda untuk bulan ini.</td></tr>';
      return;
    }

    tbody.innerHTML = data.map(e => `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="py-3 px-4 text-xs font-semibold text-slate-600 whitespace-nowrap">${formatIndoDate(e.date)}</td>
        <td class="py-3 px-4 font-bold text-slate-900">
          <div>${e.title}</div>
          ${e.notes ? `<div class="text-xs font-normal text-slate-500">${e.notes}</div>` : ''}
        </td>
        <td class="py-3 px-4">
          <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-slate-100 text-slate-700">
            ${e.category}
          </span>
        </td>
        <td class="py-3 px-4 text-right text-xs">
          ${e.quantity ? `${e.quantity} ${e.unit || ''}` : '-'}
        </td>
        <td class="py-3 px-4 text-right font-extrabold text-rose-600 whitespace-nowrap">
          ${formatRupiah(e.amount)}
        </td>
        <td class="py-3 px-4 text-xs text-slate-600">
          <span class="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 font-medium">${e.payment_method || 'Tunai'}</span>
        </td>
        <td class="py-3 px-4 text-xs">
          ${e.price_reference_name 
            ? `<div class="text-emerald-700 font-semibold flex items-center gap-1">
                 <i data-lucide="check" class="w-3.5 h-3.5"></i> ${e.price_reference_name}
               </div>
               <div class="text-[11px] text-slate-500">Acuan: ${formatRupiah(e.benchmark_price)}/${e.benchmark_unit || ''}</div>`
            : '<span class="text-slate-400 italic">Bebas / Tanpa acuan</span>'
          }
        </td>
        <td class="py-3 px-4 text-center">
          <div class="flex items-center justify-center gap-1">
            <button onclick="editExpense(${e.id})" title="Edit" class="p-1.5 text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 rounded-lg transition">
              <i data-lucide="edit-3" class="w-4 h-4"></i>
            </button>
            <button onclick="deleteExpense(${e.id})" title="Hapus" class="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition">
              <i data-lucide="trash-2" class="w-4 h-4"></i>
            </button>
          </div>
        </td>
      </tr>
    `).join('');

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Error loadExpenses:', err);
  }
}

const EXPENSE_CUSTOM_CATEGORY = '__custom__';

// Helper kategori dipakai dua tempat: modal lengkap (prefix 'expense') dan
// form catat-cepat di halaman pengeluaran (prefix 'quickExpense').
function expenseCategoryOptions(prefix = 'expense') {
  const sel = document.getElementById(`${prefix}CategoryInput`);
  return sel ? [...sel.options].map(o => o.value)
    .filter(v => v && v !== EXPENSE_CUSTOM_CATEGORY) : [];
}

function onExpenseCategoryChanged(prefix = 'expense') {
  const wrap = document.getElementById(`${prefix}CategoryCustomWrap`);
  const isCustom = document.getElementById(`${prefix}CategoryInput`).value === EXPENSE_CUSTOM_CATEGORY;
  wrap.classList.toggle('hidden', !isCustom);
  if (isCustom) document.getElementById(`${prefix}CategoryCustomInput`).focus();
}

function onExpenseCategoryCustomInput(prefix = 'expense') {
  const input = document.getElementById(`${prefix}CategoryCustomInput`);
  const hint = document.getElementById(`${prefix}CategoryCustomHint`);
  const val = input.value.trim();
  const dup = val && expenseCategoryOptions(prefix).some(v => v.toLowerCase() === val.toLowerCase());
  hint.textContent = dup
    ? `"${val}" sudah ada di daftar -- pilih saja dari dropdown.`
    : 'Tersimpan sebagai kategori baru dan otomatis muncul di filter serta laporan.';
  hint.className = dup
    ? 'text-[11px] text-amber-600 mt-1' : 'text-[11px] text-slate-400 mt-1';
}

function resolveExpenseCategory(prefix = 'expense') {
  const sel = document.getElementById(`${prefix}CategoryInput`).value;
  if (sel !== EXPENSE_CUSTOM_CATEGORY) return sel;
  const custom = document.getElementById(`${prefix}CategoryCustomInput`).value
    .replace(/\s+/g, ' ').trim().slice(0, 40);
  if (!custom) {
    showToast('Tulis dulu nama kategori buatan sendiri, cth: Iuran RT', 'error');
    document.getElementById(`${prefix}CategoryCustomInput`).focus();
    return null;
  }
  return custom;
}

// Saat mengedit: kategori buatan sendiri tidak ada di dropdown, jadi
// pilih opsi "+ Kategori Sendiri..." dan isi teksnya dengan nilai lama.
function applyExpenseCategory(category, prefix = 'expense') {
  const sel = document.getElementById(`${prefix}CategoryInput`);
  if ([...sel.options].some(o => o.value === category)) {
    sel.value = category;
    document.getElementById(`${prefix}CategoryCustomWrap`).classList.add('hidden');
  } else {
    sel.value = EXPENSE_CUSTOM_CATEGORY;
    document.getElementById(`${prefix}CategoryCustomInput`).value = category || '';
    document.getElementById(`${prefix}CategoryCustomWrap`).classList.remove('hidden');
  }
}

// Kategori buatan sendiri (iuran, cicilan, dst) hanya diketahui dari data;
// tambahkan ke dropdown filter tanpa menggeser pilihan yang sedang aktif.
function syncExpenseFilterOptions(categories) {
  const filter = document.getElementById('expenseFilterCategory');
  const current = filter.value;
  const known = new Set([...filter.options].map(o => o.value));
  for (const cat of categories) {
    if (cat && !known.has(cat)) {
      const opt = document.createElement('option');
      opt.value = cat;
      opt.textContent = cat;
      filter.appendChild(opt);
      known.add(cat);
    }
  }
  if (current && [...filter.options].some(o => o.value === current)) filter.value = current;
}

function openExpenseModal(editItem = null) {
  document.getElementById('expenseForm').reset();
  document.getElementById('expenseId').value = '';
  document.getElementById('expenseQtyInput').value = '1';
  document.getElementById('expensePaymentInput').value = 'Tunai';

  const now = new Date();
  const todayStr = `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`;
  document.getElementById('expenseDateInput').value = todayStr;

  if (editItem) {
    document.getElementById('expenseModalTitle').innerHTML = '<i data-lucide="edit-3" class="w-5 h-5 text-emerald-600"></i><span>Edit Pengeluaran</span>';
    document.getElementById('expenseId').value = editItem.id;
    document.getElementById('expenseTitleInput').value = editItem.title;
    applyExpenseCategory(editItem.category, 'expense');
    document.getElementById('expenseAmountInput').value = editItem.amount;
    document.getElementById('expenseQtyInput').value = editItem.quantity || 1;
    document.getElementById('expenseUnitInput').value = editItem.unit || '';
    document.getElementById('expenseUnitPriceInput').value = editItem.unit_price || '';
    document.getElementById('expensePriceRefInput').value = editItem.price_reference_id || '';
    document.getElementById('expenseDateInput').value = editItem.date;
    document.getElementById('expensePaymentInput').value = editItem.payment_method || 'Tunai';
    document.getElementById('expenseNotesInput').value = editItem.notes || '';
  } else {
    document.getElementById('expenseModalTitle').innerHTML = '<i data-lucide="receipt" class="w-5 h-5 text-emerald-600"></i><span>Catat Pengeluaran Baru</span>';
  }

  document.getElementById('expenseModal').classList.remove('hidden');
  if (window.lucide) lucide.createIcons();
}

function closeExpenseModal() {
  document.getElementById('expenseModal').classList.add('hidden');
}

async function editExpense(id) {
  try {
    const res = await authFetch(`/api/expenses/${id}`);
    const item = await res.json();
    openExpenseModal(item);
  } catch (err) {
    showToast('Gagal memuat detail pengeluaran', 'error');
  }
}

async function deleteExpense(id) {
  if (!confirm('Apakah Anda yakin ingin menghapus catatan pengeluaran ini?')) return;
  try {
    const res = await authFetch(`/api/expenses/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Catatan pengeluaran berhasil dihapus');
      loadExpenses();
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

async function submitExpense(event) {
  event.preventDefault();
  const id = document.getElementById('expenseId').value;
  const priceRefVal = document.getElementById('expensePriceRefInput').value;

  const category = resolveExpenseCategory();
  if (!category) return; // kategori buatan sendiri kosong

  const payload = {
    title: document.getElementById('expenseTitleInput').value.trim(),
    category: category,
    amount: parseFloat(document.getElementById('expenseAmountInput').value),
    quantity: parseFloat(document.getElementById('expenseQtyInput').value) || 1.0,
    unit: document.getElementById('expenseUnitInput').value.trim() || null,
    unit_price: parseFloat(document.getElementById('expenseUnitPriceInput').value) || null,
    price_reference_id: priceRefVal ? parseInt(priceRefVal) : null,
    date: document.getElementById('expenseDateInput').value,
    payment_method: document.getElementById('expensePaymentInput').value,
    notes: document.getElementById('expenseNotesInput').value.trim() || null
  };

  try {
    const url = id ? `/api/expenses/${id}` : '/api/expenses';
    const method = id ? 'PUT' : 'POST';
    const res = await authFetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast(id ? 'Pengeluaran berhasil diperbarui' : 'Pengeluaran baru berhasil dicatat');
      closeExpenseModal();
      loadExpenses();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Gagal menyimpan pengeluaran', 'error');
    }
  } catch (err) {
    showToast('Koneksi ke backend bermasalah', 'error');
  }
}

// ====================================================
// CATAT CEPAT DI HALAMAN PENGELUARAN & PEMASUKAN
// Tombol Simpan langsung di halaman, tanpa membuka modal.
// ====================================================
function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function resetQuickForms() {
  // Default tanggal: hari ini, kecuali bulan yang dipilih di navigasi bukan
  // bulan sekarang -- catatan harus langsung terlihat di daftar ter-filter.
  const today = todayISO();
  const d = currentMonth && currentMonth !== today.slice(0, 7)
    ? `${currentMonth}-01` : today;
  for (const id of ['quickExpenseDateInput', 'quickIncomeDateInput']) {
    const el = document.getElementById(id);
    if (el) el.value = d;
  }
}

function initQuickForms() {
  resetQuickForms();
  const exp = document.getElementById('quickExpenseForm');
  if (exp) exp.addEventListener('reset', () => setTimeout(resetQuickForms, 0));
  const inc = document.getElementById('quickIncomeForm');
  if (inc) inc.addEventListener('reset', () => setTimeout(resetQuickForms, 0));
}

async function submitQuickExpense(event) {
  event.preventDefault();
  const amount = parseFloat(document.getElementById('quickExpenseAmountInput').value);
  if (!amount || amount <= 0) {
    showToast('Isi nominal pengeluaran dengan angka lebih dari nol', 'error');
    return;
  }
  const category = resolveExpenseCategory('quickExpense');
  if (!category) return;

  const payload = {
    title: document.getElementById('quickExpenseTitleInput').value.trim(),
    category: category,
    amount: amount,
    date: document.getElementById('quickExpenseDateInput').value,
  };

  try {
    const res = await authFetch('/api/expenses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      showToast('Pengeluaran tersimpan');
      document.getElementById('quickExpenseForm').reset();
      resetQuickForms();
      loadExpenses();
      if (typeof refreshReportStats === 'function') refreshReportStats();
      return;
    }
    let detail = null;
    try { detail = (await res.json()).detail; } catch (_e) { /* bukan JSON */ }
    if (Array.isArray(detail) && detail[0] && detail[0].msg) {
      showToast(`Data tidak valid: ${detail[0].msg}`, 'error');
    } else if (typeof detail === 'string' && detail) {
      showToast(detail, 'error');
    } else {
      showToast(`Gagal menyimpan pengeluaran (kode ${res.status})`, 'error');
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

async function submitQuickIncome(event) {
  event.preventDefault();
  const amount = parseFloat(document.getElementById('quickIncomeAmountInput').value);
  if (!amount || amount <= 0) {
    showToast('Isi nominal pemasukan dengan angka lebih dari nol', 'error');
    return;
  }
  const type = document.getElementById('quickIncomeTypeInput').value;
  const payload = {
    title: document.getElementById('quickIncomeTitleInput').value.trim(),
    // kategori otomatis mengikuti tipe, sama seperti modal lengkap
    category: INCOME_TYPE_CATEGORY[type] || 'Lainnya',
    income_type: type,
    amount: amount,
    date: document.getElementById('quickIncomeDateInput').value,
  };

  try {
    const res = await authFetch('/api/incomes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      showToast('Pemasukan tersimpan');
      document.getElementById('quickIncomeForm').reset();
      resetQuickForms();
      loadIncomes();
      if (typeof refreshReportStats === 'function') refreshReportStats();
      return;
    }
    let detail = null;
    try { detail = (await res.json()).detail; } catch (_e) { /* bukan JSON */ }
    if (Array.isArray(detail) && detail[0] && detail[0].msg) {
      showToast(`Data tidak valid: ${detail[0].msg}`, 'error');
    } else if (typeof detail === 'string' && detail) {
      showToast(detail, 'error');
    } else {
      showToast(`Gagal menyimpan pemasukan (kode ${res.status})`, 'error');
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

// ====================================================
// INCOMES (PEMASUKAN & SUMBER SAMPINGAN)
// ====================================================
const INCOME_TYPE_CATEGORY = {
  salary: 'Gaji Utama',
  side_income: 'Pekerjaan Sampingan',
  investment: 'Investasi & Pasif',
  other: 'Bonus / Lain-lain',
};

function onIncomeTypeChanged() {
  const type = document.getElementById('incomeTypeInput').value;
  document.getElementById('incomeCategoryInput').value =
    INCOME_TYPE_CATEGORY[type] || 'Lainnya';
}

async function loadIncomes() {
  const type = document.getElementById('incomeFilterType').value;
  let url = `/api/incomes?month_year=${currentMonth}&`;
  if (type) url += `income_type=${encodeURIComponent(type)}&`;

  try {
    const res = await authFetch(url);
    const data = await res.json();

    const tbody = document.getElementById('incomesTableBody');
    document.getElementById('incomeSummaryCount').textContent = `${data.length} transaksi (${currentMonth})`;

    if (data.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="text-center py-8 text-slate-400">Belum ada catatan pemasukan di akun Anda untuk bulan ini.</td></tr>';
      return;
    }

    tbody.innerHTML = data.map(inc => {
      let typeBadge = '';
      if (inc.income_type === 'salary') {
        typeBadge = '<span class="px-2 py-0.5 rounded text-[11px] font-bold bg-blue-100 text-blue-800 border border-blue-200">Gaji Tetap</span>';
      } else if (inc.income_type === 'side_income') {
        typeBadge = '<span class="px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">Sampingan</span>';
      } else if (inc.income_type === 'investment') {
        typeBadge = '<span class="px-2 py-0.5 rounded text-[11px] font-bold bg-purple-100 text-purple-800 border border-purple-200">Investasi</span>';
      } else {
        typeBadge = '<span class="px-2 py-0.5 rounded text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">Lainnya</span>';
      }

      return `
        <tr class="hover:bg-slate-50/80 transition">
          <td class="py-3 px-4 text-xs font-semibold text-slate-600 whitespace-nowrap">${formatIndoDate(inc.date)}</td>
          <td class="py-3 px-4 font-bold text-slate-900">${inc.title}</td>
          <td class="py-3 px-4">
            <div class="flex items-center gap-1.5">
              ${typeBadge}
              <span class="text-xs text-slate-600">${inc.category}</span>
            </div>
          </td>
          <td class="py-3 px-4 text-xs text-slate-600 font-medium">${inc.source_or_client || '-'}</td>
          <td class="py-3 px-4 text-right font-extrabold text-emerald-600 whitespace-nowrap">
            ${formatRupiah(inc.amount)}
          </td>
          <td class="py-3 px-4 text-xs text-slate-500">${inc.notes || '-'}</td>
          <td class="py-3 px-4 text-center">
            <div class="flex items-center justify-center gap-1">
              <button onclick="editIncome(${inc.id})" title="Edit" class="p-1.5 text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 rounded-lg transition">
                <i data-lucide="edit-3" class="w-4 h-4"></i>
              </button>
              <button onclick="deleteIncome(${inc.id})" title="Hapus" class="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition">
                <i data-lucide="trash-2" class="w-4 h-4"></i>
              </button>
            </div>
          </td>
        </tr>
      `;
    }).join('');

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Error loadIncomes:', err);
  }
}

function openIncomeModal(editItem = null) {
  document.getElementById('incomeForm').reset();
  document.getElementById('incomeId').value = '';
  document.getElementById('incomeTypeInput').value = 'salary';
  document.getElementById('incomeCategoryInput').value = 'Gaji Utama';

  const now = new Date();
  const todayStr = `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`;
  document.getElementById('incomeDateInput').value = todayStr;

  if (editItem) {
    document.getElementById('incomeModalTitle').innerHTML = '<i data-lucide="edit-3" class="w-5 h-5 text-emerald-600"></i><span>Edit Pemasukan</span>';
    document.getElementById('incomeId').value = editItem.id;
    document.getElementById('incomeTitleInput').value = editItem.title;
    document.getElementById('incomeTypeInput').value = editItem.income_type;
    document.getElementById('incomeCategoryInput').value = editItem.category;
    document.getElementById('incomeAmountInput').value = editItem.amount;
    document.getElementById('incomeDateInput').value = editItem.date;
    document.getElementById('incomeSourceInput').value = editItem.source_or_client || '';
    document.getElementById('incomeNotesInput').value = editItem.notes || '';
  } else {
    document.getElementById('incomeModalTitle').innerHTML = '<i data-lucide="trending-up" class="w-5 h-5 text-emerald-600"></i><span>Catat Pemasukan Baru</span>';
  }

  document.getElementById('incomeModal').classList.remove('hidden');
  if (window.lucide) lucide.createIcons();
}

function closeIncomeModal() {
  document.getElementById('incomeModal').classList.add('hidden');
}

async function editIncome(id) {
  try {
    const res = await authFetch(`/api/incomes/${id}`);
    const item = await res.json();
    openIncomeModal(item);
  } catch (err) {
    showToast('Gagal memuat detail pemasukan', 'error');
  }
}

async function deleteIncome(id) {
  if (!confirm('Apakah Anda yakin ingin menghapus catatan pemasukan ini?')) return;
  try {
    const res = await authFetch(`/api/incomes/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Pemasukan berhasil dihapus');
      loadIncomes();
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

async function submitIncome(event) {
  event.preventDefault();
  const id = document.getElementById('incomeId').value;
  const payload = {
    title: document.getElementById('incomeTitleInput').value.trim(),
    category: document.getElementById('incomeCategoryInput').value.trim(),
    income_type: document.getElementById('incomeTypeInput').value,
    amount: parseFloat(document.getElementById('incomeAmountInput').value),
    date: document.getElementById('incomeDateInput').value,
    source_or_client: document.getElementById('incomeSourceInput').value.trim() || null,
    notes: document.getElementById('incomeNotesInput').value.trim() || null
  };

  try {
    const url = id ? `/api/incomes/${id}` : '/api/incomes';
    const method = id ? 'PUT' : 'POST';
    const res = await authFetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast(id ? 'Pemasukan berhasil diperbarui' : 'Pemasukan baru berhasil dicatat');
      closeIncomeModal();
      loadIncomes();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Gagal menyimpan pemasukan', 'error');
    }
  } catch (err) {
    showToast('Koneksi ke backend bermasalah', 'error');
  }
}

// ====================================================
// BUDGETS (ANGGARAN KATEGORI)
// ====================================================
async function loadBudgets() {
  try {
    const res = await authFetch(`/api/budgets?month_year=${currentMonth}`);
    const budgets = await res.json();
    const container = document.getElementById('budgetCardsContainer');

    if (budgets.length === 0) {
      container.innerHTML = '<div class="col-span-full text-center py-12 text-slate-400 bg-white rounded-2xl border border-slate-200">Belum ada pagu anggaran untuk bulan ini di akun Anda. Klik tombol "Tetapkan Anggaran" di atas.</div>';
      return;
    }

    container.innerHTML = budgets.map(b => {
      const pct = b.percentage || 0;
      let barColor = 'bg-emerald-500';
      let badge = '<span class="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">Aman</span>';
      
      if (pct > 100) {
        barColor = 'bg-rose-500';
        badge = '<span class="text-[10px] font-bold px-2 py-0.5 rounded bg-rose-100 text-rose-800 animate-pulse">Overbudget</span>';
      } else if (pct >= 80) {
        barColor = 'bg-amber-500';
        badge = '<span class="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-800">Waspada (>80%)</span>';
      }

      return `
        <div class="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div class="flex items-center justify-between mb-2">
              <span class="font-bold text-slate-800 text-sm">${b.category}</span>
              ${badge}
            </div>
            
            <div class="text-xs text-slate-500 flex justify-between mb-1">
              <span>Realisasi: <strong class="text-slate-800">${formatRupiah(b.spent)}</strong></span>
              <span>Batas: <strong class="text-slate-800">${formatRupiah(b.monthly_limit)}</strong></span>
            </div>

            <!-- Progress Bar -->
            <div class="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden">
              <div class="${barColor} h-2.5 rounded-full transition-all duration-500" style="width: ${Math.min(pct, 100)}%"></div>
            </div>

            <div class="flex justify-between items-center text-[11px] mt-1.5 text-slate-500">
              <span>Terpakai ${pct}%</span>
              <span>Sisa: <strong class="${b.remaining < 0 ? 'text-rose-600' : 'text-emerald-700'}">${formatRupiah(b.remaining)}</strong></span>
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2 border-t border-slate-100 text-xs">
            <button onclick="editBudgetCategory('${b.category}', ${b.monthly_limit})" class="text-emerald-700 hover:text-emerald-800 font-semibold flex items-center gap-1">
              <i data-lucide="edit-3" class="w-3.5 h-3.5"></i> Edit
            </button>
            <button onclick="deleteBudget(${b.id})" class="text-rose-600 hover:text-rose-700 font-semibold flex items-center gap-1 ml-2">
              <i data-lucide="trash-2" class="w-3.5 h-3.5"></i> Hapus
            </button>
          </div>
        </div>
      `;
    }).join('');

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Error loadBudgets:', err);
  }
}

function openBudgetModal() {
  document.getElementById('budgetForm').reset();
  document.getElementById('budgetModal').classList.remove('hidden');
}

function closeBudgetModal() {
  document.getElementById('budgetModal').classList.add('hidden');
}

function editBudgetCategory(cat, limit) {
  document.getElementById('budgetCategoryInput').value = cat;
  document.getElementById('budgetLimitInput').value = limit;
  document.getElementById('budgetModal').classList.remove('hidden');
}

async function deleteBudget(id) {
  if (!confirm('Hapus alokasi anggaran ini?')) return;
  try {
    const res = await authFetch(`/api/budgets/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Anggaran berhasil dihapus');
      loadBudgets();
    } else {
      showToast(`Gagal menghapus anggaran (kode ${res.status})`, 'error');
    }
  } catch (err) {
    showToast('Gagal menghapus anggaran', 'error');
  }
}

async function submitBudget(event) {
  event.preventDefault();
  const limit = parseFloat(document.getElementById('budgetLimitInput').value);
  if (!limit || limit <= 0) {
    showToast('Isi pagu anggaran dengan angka lebih dari nol', 'error');
    return;
  }
  const payload = {
    category: document.getElementById('budgetCategoryInput').value,
    monthly_limit: limit,
    month_year: currentMonth
  };

  try {
    const res = await authFetch('/api/budgets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast('Pagu anggaran berhasil diterapkan');
      closeBudgetModal();
      loadBudgets();
      return;
    }
    // Dulu kegagalan diabaikan diam-diam: modal tertutup tanpa pesan dan
    // pengeluaran tidak tersimpan, jadi tidak jelas apa yang salah.
    let detail = null;
    try { detail = (await res.json()).detail; } catch (_e) { /* respons bukan JSON */ }
    if (Array.isArray(detail) && detail[0] && detail[0].msg) {
      showToast(`Data tidak valid: ${detail[0].msg}`, 'error');
    } else if (typeof detail === 'string' && detail) {
      showToast(detail, 'error');
    } else {
      showToast(`Gagal menyimpan anggaran (kode ${res.status})`, 'error');
    }
  } catch (err) {
    showToast('Koneksi bermasalah', 'error');
  }
}

// ====================================================
// ANALYTICS & DASHBOARD (CHARTS & BENCHMARK)
// ====================================================
async function loadAnalytics() {
  try {
    const resSum = await authFetch(`/api/analytics/summary?month_year=${currentMonth}`);
    const summary = await resSum.json();

    document.getElementById('summaryTotalIncome').textContent = formatRupiah(summary.total_income);
    document.getElementById('summarySideIncomeBadge').textContent = 
      `Sampingan: ${formatRupiah(summary.side_income)} (${summary.side_income_percentage}%)`;

    document.getElementById('summaryTotalExpense').textContent = formatRupiah(summary.total_expense);
    document.getElementById('summaryTxCount').textContent = `${summary.transaction_count} transaksi`;
    document.getElementById('summaryDailyAvg').textContent = `Rata-rata: ${formatRupiah(summary.daily_average_expense)}/hari`;

    const netEl = document.getElementById('summaryNetSavings');
    netEl.textContent = formatRupiah(summary.net_savings);
    if (summary.net_savings >= 0) {
      netEl.className = 'text-2xl font-extrabold text-emerald-600';
    } else {
      netEl.className = 'text-2xl font-extrabold text-rose-600';
    }

    document.getElementById('summarySavingsRate').textContent = `${summary.savings_rate_percentage}%`;

    const resJateng = await authFetch(`/api/analytics/jateng-comparison?month_year=${currentMonth}`);
    const jateng = await resJateng.json();

    const diffEl = document.getElementById('summaryBenchmarkDiff');
    const netDiff = jateng.net_difference;
    diffEl.textContent = `${netDiff <= 0 ? '-' : '+'}${formatRupiah(Math.abs(netDiff))}`;
    
    const diffStatusEl = document.getElementById('summaryBenchmarkStatus');
    if (netDiff < 0) {
      diffEl.className = 'text-2xl font-extrabold text-emerald-600';
      diffStatusEl.innerHTML = `<span class="text-emerald-700 font-semibold">Hemat ${Math.abs(jateng.net_difference_percentage)}%</span> vs acuan Jateng`;
    } else if (netDiff > 0) {
      diffEl.className = 'text-2xl font-extrabold text-amber-600';
      diffStatusEl.innerHTML = `<span class="text-amber-700 font-semibold">+${jateng.net_difference_percentage}%</span> dari acuan Jateng`;
    } else {
      diffEl.className = 'text-2xl font-extrabold text-slate-800';
      diffStatusEl.textContent = 'Sesuai rata-rata Jateng';
    }
    document.getElementById('summaryBenchmarkCount').textContent = `${jateng.total_items_compared} item terbandingkan`;

    renderJatengComparisonTable(jateng.items);

    const resInsights = await authFetch(`/api/analytics/insights?month_year=${currentMonth}`);
    const insightsData = await resInsights.json();
    renderInsights(insightsData.insights);

    renderIncomeChart(summary);
    await renderCategoryExpenseChart();
    await renderDailyTrendChart();

  } catch (err) {
    console.error('Error loadAnalytics:', err);
  }
}

function renderInsights(insights) {
  const container = document.getElementById('insightsContainer');
  if (!insights || insights.length === 0) {
    container.innerHTML = '';
    return;
  }

  container.innerHTML = insights.map(item => {
    let bg = 'bg-blue-50 border-blue-200 text-blue-900';
    let icon = 'info';
    if (item.type === 'success') {
      bg = 'bg-emerald-50 border-emerald-200 text-emerald-900';
      icon = 'sparkles';
    } else if (item.type === 'warning') {
      bg = 'bg-amber-50 border-amber-200 text-amber-900';
      icon = 'alert-triangle';
    } else if (item.type === 'danger') {
      bg = 'bg-rose-50 border-rose-200 text-rose-900';
      icon = 'alert-circle';
    }

    return `
      <div class="p-3.5 rounded-xl border ${bg} flex items-start gap-3 text-xs leading-relaxed">
        <i data-lucide="${icon}" class="w-4 h-4 shrink-0 mt-0.5"></i>
        <div>
          <span class="font-extrabold mr-1.5 uppercase tracking-wide text-[11px]">${item.badge}:</span>
          <span>${item.message}</span>
        </div>
      </div>
    `;
  }).join('');

  if (window.lucide) lucide.createIcons();
}

function renderJatengComparisonTable(items) {
  const tbody = document.getElementById('jatengComparisonTableBody');
  if (!items || items.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center py-6 text-slate-400">Belum ada transaksi yang ditautkan ke komoditas acuan Jawa Tengah. Hubungkan transaksi Anda saat menambah pengeluaran!</td></tr>';
    return;
  }

  tbody.innerHTML = items.map(it => {
    let badgeClass = 'badge-fair';
    let label = 'Sesuai Standar';

    if (it.status === 'cheaper') {
      badgeClass = 'badge-cheaper';
      label = `Lebih Hemat (${Math.abs(it.diff_percentage)}%)`;
    } else if (it.status === 'expensive') {
      badgeClass = 'badge-expensive';
      label = `Di Atas Acuan (+${it.diff_percentage}%)`;
    }

    return `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="py-3 px-4">
          <div class="font-bold text-slate-900">${it.expense_title}</div>
          <div class="text-xs text-slate-500">${formatIndoDate(it.date)}</div>
        </td>
        <td class="py-3 px-4">
          <span class="font-semibold text-slate-800">${it.standard_item_name}</span>
          <span class="text-xs text-slate-500">(${it.region})</span>
        </td>
        <td class="py-3 px-4 text-right font-bold text-slate-900 whitespace-nowrap">
          ${formatRupiah(it.user_unit_price)} / ${it.unit}
        </td>
        <td class="py-3 px-4 text-right text-slate-600 whitespace-nowrap">
          ${formatRupiah(it.benchmark_price)} / ${it.unit}
        </td>
        <td class="py-3 px-4 text-right font-semibold whitespace-nowrap ${it.diff_nominal_per_unit > 0 ? 'text-rose-600' : 'text-emerald-700'}">
          ${it.diff_nominal_per_unit > 0 ? '+' : ''}${formatRupiah(it.diff_nominal_per_unit)}
        </td>
        <td class="py-3 px-4 text-center">
          <span class="px-2.5 py-1 rounded-full text-xs font-bold inline-block ${badgeClass}">
            ${label}
          </span>
        </td>
      </tr>
    `;
  }).join('');
}

function renderIncomeChart(summary) {
  const ctx = document.getElementById('incomeCompositionChart').getContext('2d');
  if (chartIncome) chartIncome.destroy();

  const labels = ['Gaji Utama', 'Pemasukan Sampingan', 'Investasi/Pasif', 'Lainnya'];
  const dataVals = [
    summary.salary_income,
    summary.side_income,
    summary.investment_income,
    summary.other_income
  ];

  const total = dataVals.reduce((a, b) => a + b, 0);

  chartIncome = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: total > 0 ? dataVals : [1],
        backgroundColor: total > 0 ? ['#0284c7', '#10b981', '#8b5cf6', '#cbd5e1'] : ['#f1f5f9'],
        borderWidth: 2,
        borderColor: '#ffffff'
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { boxWidth: 12, font: { size: 11 } }
        },
        tooltip: {
          callbacks: {
            label: function(context) {
              if (total === 0) return 'Belum ada data';
              const val = context.raw || 0;
              const pct = Math.round((val / total) * 100);
              return ` ${context.label}: ${formatRupiah(val)} (${pct}%)`;
            }
          }
        }
      },
      cutout: '65%'
    }
  });
}

async function renderCategoryExpenseChart() {
  const ctx = document.getElementById('expenseCategoryChart').getContext('2d');
  if (chartExpense) chartExpense.destroy();

  const res = await authFetch(`/api/analytics/category-breakdown?month_year=${currentMonth}`);
  const categories = await res.json();

  const labels = categories.map(c => c.category);
  const dataVals = categories.map(c => c.total_amount);
  const colors = [
    '#059669', '#0284c7', '#d97706', '#dc2626',
    '#7c3aed', '#db2777', '#4b5563', '#14b8a6', '#6366f1'
  ];

  chartExpense = new Chart(ctx, {
    type: 'pie',
    data: {
      labels: labels.length > 0 ? labels : ['Belum ada pengeluaran'],
      datasets: [{
        data: dataVals.length > 0 ? dataVals : [1],
        backgroundColor: dataVals.length > 0 ? colors.slice(0, dataVals.length) : ['#f1f5f9'],
        borderWidth: 2,
        borderColor: '#ffffff'
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { boxWidth: 12, font: { size: 10 } }
        },
        tooltip: {
          callbacks: {
            label: function(context) {
              const val = context.raw || 0;
              return ` ${context.label}: ${formatRupiah(val)}`;
            }
          }
        }
      }
    }
  });
}

async function renderDailyTrendChart() {
  const ctx = document.getElementById('dailyTrendChart').getContext('2d');
  if (chartTrend) chartTrend.destroy();

  const res = await authFetch(`/api/analytics/daily-trend?month_year=${currentMonth}`);
  const trend = await res.json();

  const labels = trend.data.map(d => d.date.split('-')[2]);
  const expenseData = trend.data.map(d => d.expense);
  const incomeData = trend.data.map(d => d.income);

  chartTrend = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Pengeluaran',
          data: expenseData,
          borderColor: '#ef4444',
          backgroundColor: 'rgba(239, 68, 68, 0.08)',
          fill: true,
          tension: 0.3,
          borderWidth: 2,
          pointRadius: 3
        },
        {
          label: 'Pemasukan',
          data: incomeData,
          borderColor: '#10b981',
          backgroundColor: 'rgba(16, 185, 129, 0.08)',
          fill: true,
          tension: 0.3,
          borderWidth: 2,
          pointRadius: 3
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          beginAtZero: true,
          ticks: {
            callback: function(value) {
              return value >= 1000000 ? (value / 1000000).toFixed(1) + ' jt' : (value / 1000) + ' rb';
            },
            font: { size: 10 }
          }
        },
        x: {
          ticks: { font: { size: 10 } }
        }
      },
      plugins: {
        legend: {
          position: 'bottom',
          labels: { boxWidth: 12, font: { size: 11 } }
        },
        tooltip: {
          callbacks: {
            label: function(context) {
              return ` ${context.dataset.label}: ${formatRupiah(context.raw)}`;
            }
          }
        }
      }
    }
  });
}

// ====================================================
// ANALISA EKONOMI PENDUDUK JAWA TENGAH
// ====================================================
let chartEconomyCurve = null;
let chartEconomyComposition = null;
let chartEcoCompare = null;
let chartEcoImpact = null;
let chartEcoImpactCurve = null;
let chartEcoFoodAnomaly = null;
let chartEcoMarketPrices = null;
let economyDebounce = null;

// ---- Kurs live ----
const ECO_POLL_MS = 60000;       // cek kurs tiap 60 detik
let ecoLiveKurs = null;          // nilai kurs live terakhir
let ecoKursTouched = false;      // true jika user mengetik manual
let ecoPollTimer = null;

function ecoUpdateLiveBadge(info) {
  const stateEl = document.getElementById('ecoLiveState');
  const srcEl = document.getElementById('ecoKursSource');
  const iconEl = document.getElementById('ecoLiveIcon');
  const btn = document.getElementById('ecoLiveBtn');
  if (!stateEl) return;

  const modes = {
    live: { text: 'live', cls: 'text-emerald-700 hover:text-emerald-900', icon: 'refresh-cw' },
    cache: { text: 'terakhir', cls: 'text-amber-600 hover:text-amber-800', icon: 'clock' },
    fallback: { text: 'offline', cls: 'text-rose-600 hover:text-rose-800', icon: 'wifi-off' },
  };
  const m = modes[info.mode] || modes.fallback;
  stateEl.textContent = m.text;
  btn.className = `flex items-center gap-1 text-[10px] font-bold transition ${m.cls}`;

  if (iconEl) {
    const fresh = document.createElement('i');
    fresh.setAttribute('data-lucide', m.icon);
    fresh.className = 'w-3 h-3';
    fresh.id = 'ecoLiveIcon';
    iconEl.replaceWith(fresh);
  }

  if (srcEl) {
    srcEl.textContent = `${info.source} · ${info.change_pct >= 0 ? '+' : ''}${info.change_pct}%`;
    srcEl.title = `Sumber: ${info.source} | ${info.as_of || '-'}`;
  }
  if (window.lucide) lucide.createIcons();
}

async function fetchLiveKurs(force = false) {
  try {
    const res = await fetch(`/api/economy/kurs${force ? '?force_refresh=true' : ''}`);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const info = await res.json();
    ecoLiveKurs = info;
    ecoUpdateLiveBadge(info);

    // Isi input hanya jika user belum mengubah manual atau saat refresh eksplisit
    if (!ecoKursTouched || force) {
      const input = document.getElementById('ecoKurs');
      if (input) input.value = Math.round(info.kurs);
      ecoKursTouched = false;
    }
    return info;
  } catch (e) {
    ecoUpdateLiveBadge({ mode: 'fallback', source: 'offline', change_pct: 0, as_of: null });
    return null;
  }
}

async function refreshLiveKurs() {
  const btn = document.getElementById('ecoLiveBtn');
  const icon = document.getElementById('ecoLiveIcon');
  if (btn) btn.disabled = true;
  if (icon) icon.classList.add('animate-spin');

  const info = await fetchLiveKurs(true);

  if (icon) icon.classList.remove('animate-spin');
  if (btn) btn.disabled = false;

  if (info) {
    showToast(`Kurs live: Rp ${info.kurs.toLocaleString('id-ID')} (${info.source})`, 'success');
    loadEconomy();
  } else {
    showToast('Gagal ambil kurs live — memakai nilai terakhir', 'error');
  }
}

function ecoStartPolling() {
  if (ecoPollTimer) clearInterval(ecoPollTimer);
  ecoPollTimer = setInterval(async () => {
    if (currentTab !== 'economy') return;
    const before = ecoLiveKurs ? ecoLiveKurs.kurs : null;
    const info = await fetchLiveKurs();
    if (info && before !== null && info.kurs !== before && !ecoKursTouched) {
      loadEconomy();
    }
  }, ECO_POLL_MS);
}

function ecoStopPolling() {
  if (ecoPollTimer) {
    clearInterval(ecoPollTimer);
    ecoPollTimer = null;
  }
}

function onEconomyInput() {
  // Perubahan manual di input kurs → jangan ditimpa polling
  if (document.activeElement && document.activeElement.id === 'ecoKurs') {
    ecoKursTouched = true;
  }
  clearTimeout(economyDebounce);
  economyDebounce = setTimeout(() => loadEconomy(), 350);
}

function ecoCurrentKurs() {
  const v = parseFloat(document.getElementById('ecoKurs').value);
  if (!isNaN(v)) return v;
  return ecoLiveKurs ? ecoLiveKurs.kurs : 16650;
}

function ecoCurrentScenario() {
  return document.getElementById('ecoScenario').value;
}

function ecoCurrentHousehold() {
  const v = parseInt(document.getElementById('ecoHousehold').value, 10);
  return isNaN(v) || v < 1 ? 1 : Math.min(v, 8);
}

function ecoTrendIcon(trend) {
  if (trend === 'naik') return '<i data-lucide="trending-up" class="w-3.5 h-3.5"></i>';
  if (trend === 'turun') return '<i data-lucide="trending-down" class="w-3.5 h-3.5"></i>';
  return '<i data-lucide="minus" class="w-3.5 h-3.5"></i>';
}

function ecoFormatValue(ind) {
  if (ind.unit === 'Rp' || ind.unit === 'Rp/bulan') {
    return formatRupiah(ind.value);
  }
  if (ind.unit === '%') return `${Number(ind.value).toFixed(2)}%`;
  return `${ind.value} ${ind.unit}`;
}

async function loadEconomy() {
  // Pastikan kurs live sudah diketahui sebelum menghitung apa pun
  if (!ecoLiveKurs) await fetchLiveKurs();

  const kurs = ecoCurrentKurs();
  const scenario = ecoCurrentScenario();
  const household = ecoCurrentHousehold();
  const q = `kurs=${kurs}&scenario=${scenario}&household=${household}`;

  try {
    const [macro, sim, curve, goods, impact, insights, compare, food, market, bench, sdetail] = await Promise.all([
      fetch('/api/economy/macro').then(r => r.json()),
      fetch(`/api/economy/simulation?${q}`).then(r => r.json()),
      fetch(`/api/economy/simulation-curve?scenario=${scenario}&household=${household}`).then(r => r.json()),
      fetch(`/api/economy/imported-goods?kurs=${kurs}`).then(r => r.json()),
      fetch(`/api/economy/exchange-impact?kurs_now=${kurs}`).then(r => r.json()),
      fetch(`/api/economy/insights?kurs=${kurs}`).then(r => r.json()),
      fetch('/api/economy/trend-compare').then(r => r.json()),
      fetch('/api/economy/food-anomaly').then(r => r.json()),
      fetch('/api/economy/market-prices').then(r => r.json()),
      fetch('/api/economy/commodity-benchmark').then(r => r.json()),
      // Rincian skenario tidak bergantung pilihan skenario, jadi cukup
      // refetch bila kurs atau jumlah jiwa berubah.
      (ecoScenarioDetailCache && ecoScenarioDetailCache.household === household
          && ecoScenarioDetailCache.kurs === kurs
        ? Promise.resolve(ecoScenarioDetailCache)
        : fetch(`/api/economy/scenario-detail?kurs=${kurs}&household=${household}`).then(r => r.json())),
    ]);

    renderEcoMacro(macro);
    renderEcoInsights(insights);
    renderEcoSimulation(sim);
    renderEcoCurve(curve);
    renderEcoComposition(sim);
    renderEcoExchangeImpact(impact);
    renderEcoImportedGoods(goods);
    renderEcoCompare(compare);
    renderEcoFoodAnomaly(food);
    renderEcoMarketPrices(market);
    renderEcoBenchmark(bench);
    renderEcoScenarioDetail(sdetail);

    ecoStartPolling();
    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Gagal memuat analisa ekonomi:', err);
    showToast('Gagal memuat analisa ekonomi', 'error');
  }
}

function renderEcoMacro(data) {
  const el = document.getElementById('ecoMacroCards');
  if (!el) return;
  const palette = {
    naik: 'text-rose-600 bg-rose-50',
    turun: 'text-emerald-600 bg-emerald-50',
    stabil: 'text-slate-600 bg-slate-100',
  };

  el.innerHTML = data.indicators.map(ind => {
    const sign = ind.delta_pct > 0 ? '+' : '';
    const liveBadge = ind.live
      ? '<span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[9px] font-bold uppercase tracking-wide"><span class="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>live</span>'
      : '<span class="inline-flex items-center px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 text-[9px] font-bold uppercase tracking-wide">acuan</span>';
    return `
      <div class="bg-white rounded-2xl p-4 border border-slate-100 shadow-sm">
        <div class="flex items-start justify-between gap-2">
          <p class="text-xs font-semibold text-slate-500 leading-snug">${ind.label}</p>
          <span class="shrink-0 flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold ${palette[ind.trend] || palette.stabil}">
            ${ecoTrendIcon(ind.trend)} ${sign}${ind.delta_pct}%
          </span>
        </div>
        <div class="flex items-baseline gap-2 mt-2">
          <p class="text-xl font-extrabold text-slate-900">${ecoFormatValue(ind)}</p>
          ${liveBadge}
        </div>
        <p class="text-[11px] text-slate-400 mt-1">${ind.period} · ${ind.source}</p>
        <p class="text-[11px] text-slate-500 mt-2 leading-relaxed">${ind.note}</p>
      </div>`;
  }).join('');
}

function renderEcoInsights(data) {
  const el = document.getElementById('ecoInsights');
  if (!el) return;
  const styles = {
    danger: 'bg-rose-50 border-rose-200 text-rose-800',
    warning: 'bg-amber-50 border-amber-200 text-amber-800',
    info: 'bg-sky-50 border-sky-200 text-sky-800',
    success: 'bg-emerald-50 border-emerald-200 text-emerald-800',
  };
  const icons = { danger: 'alert-triangle', warning: 'alert-circle', info: 'info', success: 'lightbulb' };

  el.innerHTML = data.insights.map(x => `
    <div class="flex gap-3 p-3 rounded-2xl border ${styles[x.type] || styles.info}">
      <i data-lucide="${icons[x.type] || 'info'}" class="w-4 h-4 shrink-0 mt-0.5"></i>
      <div>
        <p class="text-[11px] font-bold uppercase tracking-wide opacity-80">${x.badge}</p>
        <p class="text-xs mt-0.5 leading-relaxed">${x.message}</p>
      </div>
    </div>`).join('');
}

function renderEcoSimulation(sim) {
  const totalEl = document.getElementById('ecoTotal');
  const subEl = document.getElementById('ecoTotalSub');
  const kursEffectEl = document.getElementById('ecoKursEffect');
  const perCapitaEl = document.getElementById('ecoPerCapita');
  const surplusEl = document.getElementById('ecoSurplus');
  if (!totalEl) return;

  totalEl.textContent = formatRupiah(sim.total);
  subEl.textContent = `${sim.scenario_label} · ${sim.household} jiwa · kurs Rp ${(sim.kurs || 0).toLocaleString('id-ID')}`;

  const efek = sim.positions.reduce((acc, p) => acc + (p.kurs_effect || 0), 0);
  kursEffectEl.textContent = (efek >= 0 ? '+' : '') + formatRupiah(efek);
  perCapitaEl.textContent = formatRupiah(sim.per_capita);

  const surplus = sim.comparisons.surplus_vs_ump;
  surplusEl.textContent = (surplus >= 0 ? '+' : '') + formatRupiah(surplus);
  surplusEl.className = `font-bold ${surplus >= 0 ? 'text-emerald-200' : 'text-rose-200'}`;
}

// ---- Rincian pengeluaran minimal per skenario ----
let ecoScenarioDetailCache = null;

const ECO_SCENARIO_STYLE = {
  hemat: { accent: 'border-emerald-200', head: 'bg-emerald-50 text-emerald-800', chip: 'bg-emerald-100 text-emerald-700', bar: '#10b981' },
  normal: { accent: 'border-sky-200', head: 'bg-sky-50 text-sky-800', chip: 'bg-sky-100 text-sky-700', bar: '#0ea5e9' },
  pesimis: { accent: 'border-rose-200', head: 'bg-rose-50 text-rose-800', chip: 'bg-rose-100 text-rose-700', bar: '#f43f5e' },
};

function ecoScenarioDiffChip(s) {
  if (Math.abs(s.diff_vs_normal) < 1) {
    return '<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-500">acuan</span>';
  }
  const naik = s.diff_vs_normal > 0;
  const cls = naik ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700';
  const sign = naik ? '+' : '';
  const pct = Math.abs(s.diff_vs_normal_pct) >= 0.1 ? ` (${sign}${s.diff_vs_normal_pct}%)` : '';
  return `<span class="text-[10px] font-bold px-2 py-0.5 rounded-full ${cls}">${sign}${formatRupiah(s.diff_vs_normal)}${pct} vs Normal</span>`;
}

function renderEcoScenarioDetail(detail) {
  ecoScenarioDetailCache = detail;
  const wrap = document.getElementById('ecoScenarioDetail');
  const meta = document.getElementById('ecoScenarioDetailMeta');
  if (!wrap) return;
  if (!detail || !Array.isArray(detail.scenarios)) {
    wrap.innerHTML = '<p class="text-xs text-slate-400">Rincian skenario belum tersedia.</p>';
    return;
  }

  const selected = ecoCurrentScenario();
  if (meta) {
    meta.textContent = `kurs Rp ${Number(detail.kurs).toLocaleString('id-ID')} · ${detail.household} jiwa`;
  }

  wrap.innerHTML = detail.scenarios.map(s => {
    const st = ECO_SCENARIO_STYLE[s.key] || ECO_SCENARIO_STYLE.normal;
    const isSel = s.key === selected;
    const badges = [];
    if (detail.cheapest === s.key) badges.push('<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-600 text-white">paling hemat</span>');
    if (detail.priciest === s.key) badges.push('<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-600 text-white">paling mahal</span>');

    const rows = (s.positions || []).map(p => {
      const share = Math.min(100, Math.max(0, p.share_pct || 0));
      const efek = p.kurs_effect || 0;
      return `
        <div class="py-1.5">
          <div class="flex items-center justify-between gap-2">
            <div class="min-w-0">
              <p class="text-xs font-medium text-slate-700 truncate">${p.label}
                <span class="text-[9px] px-1 py-px rounded align-middle ${p.essential ? 'bg-slate-100 text-slate-500' : 'bg-amber-100 text-amber-700'}">${p.essential ? 'wajib' : 'pilihan'}</span>
              </p>
              <p class="text-[10px] text-slate-400">${(p.share_pct || 0).toFixed(1)}% dari total</p>
            </div>
            <div class="text-right shrink-0">
              <p class="text-xs font-bold text-slate-800">${formatRupiah(p.amount)}</p>
              ${efek ? `<p class="text-[9px] font-semibold ${efek > 0 ? 'text-rose-500' : 'text-emerald-600'}">${efek > 0 ? '+' : ''}${formatRupiah(efek)} kurs</p>` : ''}
            </div>
          </div>
          <div class="h-1 mt-1 bg-slate-100 rounded overflow-hidden">
            <div class="h-1 rounded-full" style="width:${share}%;background:${st.bar}"></div>
          </div>
        </div>`;
    }).join('');

    return `
      <div class="rounded-2xl border ${isSel ? 'ring-2 ring-emerald-500 ' : ''}${st.accent} overflow-hidden bg-white">
        <div class="${st.head} px-4 py-2.5">
          <div class="flex items-center justify-between gap-2">
            <p class="text-sm font-bold">${s.label}${isSel ? '<span class="ml-2 text-[10px] font-extrabold uppercase tracking-wide opacity-80">dipilih</span>' : ''}</p>
            <p class="text-sm font-extrabold">${formatRupiah(s.total)}</p>
          </div>
          <div class="flex items-center gap-1.5 mt-1 flex-wrap">${ecoScenarioDiffChip(s)}${badges.join('')}</div>
        </div>
        <div class="px-4 pt-2 pb-1">
          <p class="text-[10px] text-slate-400 leading-relaxed mb-1">${s.desc || ''}</p>
          ${rows}
          <div class="flex justify-between items-center mt-2 pt-2 border-t border-slate-100 text-[10px] font-semibold">
            <span class="text-slate-500">Wajib ${formatRupiah(s.essential_total)}</span>
            <span class="text-amber-700">Pilihan ${formatRupiah(s.nonessential_total)}</span>
          </div>
        </div>
      </div>`;
  }).join('');
}

function renderEcoCurve(curve) {
  const ctx = document.getElementById('chartEconomyCurve');
  if (!ctx) return;
  if (chartEconomyCurve) chartEconomyCurve.destroy();

  const labels = curve.points.map(p => 'Rp ' + p.kurs.toLocaleString('id-ID'));
  const data = curve.points.map(p => p.total);
  const currentKurs = ecoCurrentKurs();
  const nearestIdx = curve.points.reduce((best, p, i) =>
    Math.abs(p.kurs - currentKurs) < Math.abs(curve.points[best].kurs - currentKurs) ? i : best, 0);

  chartEconomyCurve = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: 'Biaya Bulanan',
        data: data,
        borderColor: '#10b981',
        backgroundColor: 'rgba(16, 185, 129, 0.12)',
        fill: true,
        tension: 0.3,
        borderWidth: 2.5,
        pointRadius: curve.points.map((_, i) => i === nearestIdx ? 6 : 3),
        pointBackgroundColor: curve.points.map((_, i) => i === nearestIdx ? '#065f46' : '#10b981'),
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          ticks: {
            callback: v => v >= 1000000 ? (v / 1000000).toFixed(2) + ' jt' : (v / 1000) + ' rb',
            font: { size: 10 }
          }
        },
        x: { ticks: { font: { size: 9 }, maxRotation: 45 } }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: items => `Kurs ${items[0].label}`,
            label: c => ` Biaya: ${formatRupiah(c.raw)}`
          }
        }
      }
    }
  });
}

function renderEcoComposition(sim) {
  const ctx = document.getElementById('chartEconomyComposition');
  if (!ctx) return;
  if (chartEconomyComposition) chartEconomyComposition.destroy();

  const colors = ['#059669', '#0d9488', '#0891b2', '#2563eb', '#7c3aed', '#c026d3', '#db2777', '#ea580c', '#64748b'];

  chartEconomyComposition = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: sim.positions.map(p => p.label),
      datasets: [{
        data: sim.positions.map(p => p.amount),
        backgroundColor: colors,
        borderWidth: 2,
        borderColor: '#ffffff'
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '58%',
      plugins: {
        legend: { position: 'right', labels: { boxWidth: 10, font: { size: 10 } } },
        tooltip: {
          callbacks: {
            label: c => ` ${c.label}: ${formatRupiah(c.raw)} (${sim.positions[c.dataIndex].share_pct}%)`
          }
        }
      }
    }
  });
}

function renderEcoExchangeImpact(impact) {
  const el = document.getElementById('ecoExchangeImpact');
  if (!el) return;

  const header = `
    <div class="flex items-center justify-between text-[11px] font-bold px-1 pb-1 border-b border-slate-100">
      <span class="text-slate-500">Kurs Rp ${impact.kurs_prev.toLocaleString('id-ID')} ? Rp ${impact.kurs_now.toLocaleString('id-ID')} (${impact.kurs_change_pct >= 0 ? '+' : ''}${impact.kurs_change_pct}%)</span>
      <span class="${impact.monthly_extra >= 0 ? 'text-rose-600' : 'text-emerald-600'}">${impact.monthly_extra >= 0 ? '+' : ''}${formatRupiah(impact.monthly_extra)}/bln</span>
    </div>`;

  const rows = impact.breakdown
    .filter(r => r.diff !== 0)
    .sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff))
    .map(r => `
      <div class="flex items-center justify-between gap-2 text-xs py-1">
        <span class="text-slate-600 truncate">${r.label}</span>
        <span class="shrink-0 font-semibold ${r.diff >= 0 ? 'text-rose-600' : 'text-emerald-600'}">
          ${r.diff >= 0 ? '+' : ''}${formatRupiah(r.diff)}
        </span>
      </div>`).join('');

  el.innerHTML = header + rows;
}

function renderEcoImportedGoods(goods) {
  const el = document.getElementById('ecoImportedGoods');
  const badge = document.getElementById('ecoKursBadge');
  if (!el) return;

  badge.textContent = `Kurs Rp ${goods.kurs.toLocaleString('id-ID')} · ${goods.kurs_delta_pct >= 0 ? '+' : ''}${goods.kurs_delta_pct}%`;
  badge.className = `shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${goods.kurs_delta_pct > 0 ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50 text-emerald-700'}`;

  el.innerHTML = goods.items.map(item => {
    const pull = item.cost_pull_pct;
    const pct = Math.min(Math.abs(pull), 20) / 20 * 100;
    return `
      <div class="rounded-2xl border border-slate-100 p-3 hover:border-emerald-200 transition">
        <div class="flex items-start justify-between gap-2">
          <p class="text-xs font-bold text-slate-800 leading-snug">${item.name}</p>
          <span class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600">${item.category}</span>
        </div>
        <p class="text-[11px] text-slate-400 mt-1">Asal: ${item.origin}</p>
        <div class="flex items-center justify-between text-[11px] mt-2">
          <span class="text-slate-500">Porsi impor</span>
          <span class="font-bold text-slate-700">${Math.round(item.import_share * 100)}%</span>
        </div>
        <div class="h-1.5 bg-slate-100 rounded-full mt-1 overflow-hidden">
          <div class="h-full ${pull > 0 ? 'bg-rose-500' : 'bg-emerald-500'} rounded-full" style="width:${pct}%"></div>
        </div>
        <div class="flex items-center justify-between text-[11px] mt-2">
          <span class="text-slate-500">Dampak kurs</span>
          <span class="font-bold ${pull > 0 ? 'text-rose-600' : 'text-emerald-600'}">${pull >= 0 ? '+' : ''}${pull}%</span>
        </div>
        <p class="text-[11px] text-slate-500 mt-1.5 leading-relaxed">${item.note}</p>
      </div>`;
  }).join('');
}

// ===== PERBANDINGAN PARAMETER MAKRO & DAMPAKNYA =====

const ECO_COMPARE_STYLE = {
  bi_rate: { color: '#6366f1', fill: 'rgba(99, 102, 241, 0.10)' },
  inflasi_jateng: { color: '#f59e0b', fill: 'rgba(245, 158, 11, 0.10)' },
  kurs_usd: { color: '#e11d48', fill: 'rgba(225, 29, 72, 0.10)' },
  cadangan_devisa: { color: '#0ea5e9', fill: 'rgba(14, 165, 233, 0.10)' },
};

// Penanda asal angka: mana yang terverifikasi otomatis, mana yang acuan manual
const ECO_SOURCE_BADGE = {
  live: { text: 'live BI', icon: '✓ ', tone: 'bg-emerald-100 text-emerald-700' },
  acuan: { text: 'acuan', icon: '', tone: 'bg-slate-200 text-slate-600' },
  fallback: { text: 'cadangan', icon: '', tone: 'bg-amber-100 text-amber-700' },
};

function ecoMonthLabel(m) {
  const bulan = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
  const [, mm] = m.split('-');
  return bulan[parseInt(mm, 10) - 1];
}

function renderEcoCompare(data) {
  if (!data || !data.params) return;

  // --- badge skor tekanan
  const badge = document.getElementById('ecoPressureBadge');
  if (badge) {
    const p = data.pressure_score;
    const tone = p >= 12 ? 'bg-rose-100 text-rose-700'
      : p >= 6 ? 'bg-amber-100 text-amber-700'
        : p >= 2 ? 'bg-sky-100 text-sky-700'
          : 'bg-emerald-100 text-emerald-700';
    badge.className = `shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${tone}`;
    badge.textContent = `Tekanan ${p >= 0 ? '+' : ''}${p.toFixed(1)}% · ${data.pressure_label}`;
  }

  // --- legend kartu kecil per parameter
  const legend = document.getElementById('ecoCompareLegend');
  if (legend) {
    legend.innerHTML = data.params.map(p => {
      const naik = p.change_pct >= 0;
      const good = p.direction === 'up' ? !naik : naik;
      const tone = good ? 'text-emerald-600' : 'text-rose-600';
      const st = ECO_COMPARE_STYLE[p.key] || { color: '#64748b' };
      const delta = p.measure === 'pp'
        ? `${naik ? '+' : ''}${p.change_pct.toFixed(2)} pp sejak Jan`
        : `${naik ? '+' : ''}${p.change_pct.toFixed(1)}% sejak Jan`;
      const src = ECO_SOURCE_BADGE[p.source] || ECO_SOURCE_BADGE.fallback;
      return `
        <div class="rounded-xl border border-slate-100 bg-slate-50/60 p-2.5">
          <div class="flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full shrink-0" style="background:${st.color}"></span>
            <p class="text-[11px] font-semibold text-slate-600 truncate">${p.label}</p>
          </div>
          <p class="text-sm font-extrabold text-slate-900 mt-1">${ecoFormatParam(p.last, p.unit)}</p>
          <p class="text-[10px] font-bold ${tone}">${delta}
            ${p.live ? '<span class="ml-1 text-emerald-600">·live</span>' : ''}</p>
          <p class="mt-1">
            <span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded ${src.tone} text-[9px] font-bold"
                  title="${p.source_label || ''}">
              ${src.icon}${src.text}
            </span>
          </p>
        </div>`;
    }).join('');
  }

  // --- catatan sumber historis di bawah legenda
  const note = document.getElementById('ecoCompareNote');
  if (note) {
    const h = data.history || {};
    const bi = h.bi_rate || {};
    const kr = h.kurs_usd || {};
    const fmt = (m) => m && m.points
      ? `${m.points} titik${m.first ? ` (${m.first} → ${m.last})` : ''}`
      : 'belum terbaca';
    note.textContent =
      `BI Rate: ${fmt(bi)} · Kurs JISDOR: ${fmt(kr)}. ` +
      `Keduanya diambil ulang otomatis dari tabel historis Bank Indonesia` +
      (h.stale ? ' — data tersimpan terakhir karena sumber belum bisa dihubungi.' : '.');
  }

  // --- grafik utama: perubahan sejak Januari untuk semua parameter
  const ctx = document.getElementById('chartEcoCompare');
  if (ctx) {
    if (chartEcoCompare) chartEcoCompare.destroy();
    const labels = data.months.map(ecoMonthLabel);
    chartEcoCompare = new Chart(ctx, {
      type: 'line',
      data: {
        labels,
        datasets: data.params.map(p => {
          const st = ECO_COMPARE_STYLE[p.key] || { color: '#64748b', fill: 'rgba(100,116,139,0.1)' };
          return {
            label: p.measure === 'pp' ? `${p.label} (pp)` : p.label,
            data: p.index,
            borderColor: st.color,
            backgroundColor: st.fill,
            borderWidth: 2.5,
            tension: 0.3,
            pointRadius: 2,
            pointHoverRadius: 5,
            fill: false,
          };
        }),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { labels: { boxWidth: 10, boxHeight: 10, font: { size: 10 }, usePointStyle: true } },
          tooltip: {
            callbacks: {
              label: c => {
                const p = data.params[c.datasetIndex];
                const v = c.parsed.y;
                const sign = v >= 0 ? '+' : '';
                const unit = p.measure === 'pp' ? ' pp' : '%';
                return `${p.label}: ${sign}${v.toFixed(2)}${unit} sejak Jan · ${ecoFormatParam(p.series[c.dataIndex], p.unit)}`;
              },
            },
          },
        },
        scales: {
          y: {
            title: { display: true, text: 'Perubahan sejak Jan 2026 (% · inflasi dlm pp)', font: { size: 10 } },
            ticks: {
              font: { size: 10 },
              callback: v => `${v > 0 ? '+' : ''}${v}%`,
            },
            grid: {
              color: ctx2 => (ctx2.tick && ctx2.tick.value === 0
                ? 'rgba(71,85,105,0.55)' : 'rgba(148,163,184,0.15)'),
              lineWidth: ctx2 => (ctx2.tick && ctx2.tick.value === 0 ? 1.5 : 1),
            },
          },
          x: { ticks: { font: { size: 10 } }, grid: { display: false } },
        },
      },
    });
  }

  // --- grafik dampak per parameter
  const ictx = document.getElementById('chartEcoImpact');
  const imp = data.impact;
  if (ictx && imp) {
    if (chartEcoImpact) chartEcoImpact.destroy();
    const rows = imp.rows;
    chartEcoImpact = new Chart(ictx, {
      type: 'bar',
      data: {
        labels: rows.map(r => r.label),
        datasets: [{
          label: 'Tambahan biaya/bulan',
          data: rows.map(r => r.rupiah_per_bulan),
          backgroundColor: rows.map(r => {
            const st = ECO_COMPARE_STYLE[r.key] || {};
            return st.color || '#64748b';
          }),
          borderRadius: 6,
          maxBarThickness: 42,
        }],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: c => `${formatRupiah(c.parsed.x)} (${rows[c.dataIndex].weight_pct}% bobot)`,
            },
          },
        },
        scales: {
          x: {
            ticks: { font: { size: 10 }, callback: v => formatRupiah(v) },
            grid: { color: 'rgba(148,163,184,0.15)' },
          },
          y: { ticks: { font: { size: 10 } }, grid: { display: false } },
        },
      },
    });
  }

  // --- grafik akumulasi beban
  const cctx = document.getElementById('chartEcoImpactCurve');
  if (cctx && imp) {
    if (chartEcoImpactCurve) chartEcoImpactCurve.destroy();
    chartEcoImpactCurve = new Chart(cctx, {
      type: 'bar',
      data: {
        labels: imp.curve.map(c => ecoMonthLabel(c.month)),
        datasets: [
          {
            type: 'bar',
            label: 'Beban ekstra/bulan',
            data: imp.curve.map(c => c.extra_monthly),
            backgroundColor: 'rgba(225, 29, 72, 0.35)',
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            type: 'line',
            label: 'Akumulasi',
            data: imp.curve.map(c => c.extra_cumulative),
            borderColor: '#e11d48',
            backgroundColor: 'transparent',
            borderWidth: 2.5,
            tension: 0.3,
            pointRadius: 0,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { labels: { boxWidth: 10, boxHeight: 10, font: { size: 10 }, usePointStyle: true } },
          tooltip: {
            callbacks: {
              label: c => `${c.dataset.label}: ${formatRupiah(c.parsed.y)}`,
            },
          },
        },
        scales: {
          y: {
            ticks: { font: { size: 10 }, callback: v => formatRupiah(v) },
            grid: { color: 'rgba(148,163,184,0.15)' },
          },
          y1: {
            position: 'right',
            ticks: { font: { size: 10 }, callback: v => formatRupiah(v) },
            grid: { display: false },
          },
          x: { ticks: { font: { size: 10 } }, grid: { display: false } },
        },
      },
    });
  }
}

function ecoFormatParam(value, unit) {
  if (value === null || value === undefined) return '—';
  if (unit === '%') return `${Number(value).toFixed(2)}%`;
  if (unit === 'Rp') return 'Rp ' + Number(value).toLocaleString('id-ID');
  if (unit === 'miliar USD') return `${Number(value).toFixed(1)} mdr`;
  return Number(value).toLocaleString('id-ID');
}

// ---- Anomali harga 13 pangan strategis (Badan Pangan Nasional) ----
const ECO_FOOD_COLORS = {
  tepung_terigu: '#f59e0b',
  kedelai: '#16a34a',
  bawang_putih: '#a16207',
  gula_pasir: '#3b82f6',
  minyak_goreng: '#eab308',
  telur_ayam: '#8b5cf6',
  daging_ayam: '#ec4899',
  beras_premium: '#0d9488',
  beras_medium: '#14b8a6',
  daging_sapi: '#b91c1c',
  cabai_merah: '#ef4444',
  cabai_rawit: '#f97316',
  bawang_merah: '#a855f7',
};

const ECO_GROUP_STYLE = {
  impor: { label: 'Sangat terpapar dolar', chip: 'bg-rose-100 text-rose-700',
           dot: '#e11d48', chart: true },
  campuran: { label: 'Terpapar sebagian', chip: 'bg-amber-100 text-amber-700',
              dot: '#d97706', chart: true },
  domestik: { label: 'Murni domestik', chip: 'bg-emerald-100 text-emerald-700',
              dot: '#059669', chart: true },
};

function ecoMonthName(period) {
  const [y, m] = period.split('-');
  const names = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun',
                 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
  return `${names[Number(m) - 1]} ${y.slice(2)}`;
}

function renderEcoFoodAnomaly(data) {
  const wrap = document.getElementById('ecoFoodAnomaly');
  if (!wrap) return;

  const badge = document.getElementById('ecoBapanasBadge');
  const mode = (data.status || {}).mode;
  if (badge) {
    const map = {
      live: ['Bapanas · live', 'bg-emerald-100 text-emerald-700'],
      cache: ['Bapanas · tersimpan', 'bg-amber-100 text-amber-700'],
      fallback: ['Bapanas · belum terbaca', 'bg-slate-200 text-slate-600'],
    };
    const [txt, cls] = map[mode] || map.fallback;
    badge.textContent = txt;
    badge.className = `shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${cls}`;
  }

  const items = data.items || [];

  // chip ringkasan: berapa naik / turun
  const chips = document.getElementById('ecoFoodGroups');
  if (chips) {
    const parts = Object.entries(data.groups || {}).map(([g, keys]) => {
      const st = ECO_GROUP_STYLE[g] || ECO_GROUP_STYLE.domestik;
      return `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${st.chip}">
        ${st.label} · ${keys.length}</span>`;
    });
    parts.push(`<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-600">
      ${data.rising || 0} naik</span>`);
    parts.push(`<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-600">
      ${data.falling || 0} turun</span>`);
    chips.innerHTML = parts.join('');
  }

  wrap.innerHTML = items.map((it) => {
    const color = ECO_FOOD_COLORS[it.key] || '#64748b';
    const st = ECO_GROUP_STYLE[it.group] || ECO_GROUP_STYLE.domestik;
    if (!it.available) {
      return `<div class="rounded-xl border border-slate-100 bg-slate-50/60 p-2.5">
        <p class="text-[11px] font-semibold text-slate-600">${it.label}</p>
        <p class="text-sm font-extrabold text-slate-400 mt-1">Belum tersedia</p></div>`;
    }
    const statusTone = /Alert/i.test(it.status) ? 'text-rose-600'
      : /Warning/i.test(it.status) ? 'text-amber-600' : 'text-emerald-600';
    const nilai = (Number(it.latest_ifpa) * 100).toFixed(1);
    const chg = Number(it.change_ifpa) * 100;
    const chgTone = Math.abs(chg) < 0.5 ? 'text-slate-400'
      : chg > 0 ? 'text-rose-600' : 'text-emerald-600';
    const chgArrow = Math.abs(chg) < 0.5 ? '•' : chg > 0 ? '▲' : '▼';
    const pull = Number(it.kurs_pull_pct) || 0;
    const resid = Number(it.residual_ifpa) * 100;
    return `
      <div class="rounded-xl border border-slate-100 bg-slate-50/60 p-2.5">
        <div class="flex items-center gap-1.5 min-w-0">
          <span class="w-2 h-2 rounded-full shrink-0" style="background:${color}"></span>
          <p class="text-[11px] font-semibold text-slate-600 truncate">${it.label}</p>
        </div>
        <p class="text-base font-extrabold text-slate-900 mt-1 leading-none">${nilai}
          <span class="text-[9px] font-semibold text-slate-400">IFPA</span></p>
        <p class="text-[10px] font-bold ${chgTone} mt-1">
          ${chgArrow} ${Math.abs(chg).toFixed(1)} <span class="font-normal text-slate-400">sejak ${ecoMonthName(it.first_period)}</span>
        </p>
        <p class="text-[9px] font-bold ${statusTone} mt-0.5">${it.status || ''}</p>
        <p class="text-[9px] text-slate-500 mt-1">
          Kurs +${pull.toFixed(2)}% · lain ${resid > 0 ? '+' : ''}${resid.toFixed(1)}
        </p>
        <span class="inline-block mt-1 px-1.5 py-0.5 rounded text-[8px] font-bold ${st.chip}">
          ${Math.round(it.import_share * 100)}% impor</span>
      </div>`;
  }).join('');

  const note = document.getElementById('ecoFoodNote');
  if (note) {
    note.textContent =
      `IFPA adalah indeks relatif terhadap harga acuan Badan Pangan Nasional, bukan harga rupiah — ` +
      `nilai 100 = pola normal, di atas 100 = lebih mahal dari biasanya. ` +
      `"Kurs" = perubahan kurs (${data.kurs_delta_pct}%) × porsi impor; "lain" = sisa kenaikan ` +
      `yang berasal dari panen, cuaca, atau distribusi. ` +
      `Cabai dan bawang merah hampir selalu membesar karena musim, bukan dolar.`;
  }

  const canvas = document.getElementById('chartEcoFoodAnomaly');
  if (!canvas || typeof Chart === 'undefined') return;

  const withSeries = items.filter(i => i.available && (i.series || []).length);
  if (!withSeries.length) return;

  const periods = Array.from(new Set(
    withSeries.flatMap(i => i.series.map(s => s.period))
  )).sort();
  const labels = periods.map(ecoMonthName);

  const datasets = withSeries.map(i => {
    const byPeriod = Object.fromEntries(i.series.map(s => [s.period, s.ifpa]));
    const st = ECO_GROUP_STYLE[i.group] || ECO_GROUP_STYLE.domestik;
    const c = ECO_FOOD_COLORS[i.key] || st.dot;
    return {
      label: i.label,
      data: periods.map(p => (p in byPeriod ? +(byPeriod[p] * 100).toFixed(1) : null)),
      borderColor: c,
      backgroundColor: c + '1a',
      borderWidth: i.import_share >= 0.8 ? 2.4 : 1.4,
      borderDash: i.import_share < 0.2 ? [4, 3] : [],
      tension: 0.35,
      spanGaps: true,
      pointRadius: 0,
      pointHoverRadius: 5,
      pointHoverBorderWidth: 2,
      fill: false,
    };
  });

  if (chartEcoFoodAnomaly) chartEcoFoodAnomaly.destroy();
  chartEcoFoodAnomaly = new Chart(canvas, {
    type: 'line',
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      layout: { padding: { top: 8, right: 8 } },
      plugins: {
        legend: {
          position: 'bottom',
          labels: { boxWidth: 10, font: { size: 10 }, padding: 10, usePointStyle: true },
        },
        tooltip: {
          callbacks: {
            label: (c) => `${c.dataset.label}: ${c.parsed.y} (${(c.parsed.y / 100).toFixed(2)})`,
          },
        },
      },
      scales: {
        y: {
          title: { display: true, text: 'Indeks IFPA (100 = pola normal)', font: { size: 10 } },
          ticks: { font: { size: 10 } },
        },
        x: { ticks: { font: { size: 9 }, maxRotation: 45, minRotation: 0 } },
      },
    },
  });
}

const ECO_MARKET_COLORS = {
  kedelai_impor: '#b45309',
  tepung_terigu: '#0d9488',
  telur_ayam_ras: '#7c3aed',
  tahu_putih: '#e11d48',
  tempe_bungkus: '#ea580c',
  minyak_goreng_curah: '#0891b2',
  beras_c4_medium: '#65a30d',
};

const ECO_RUPIAH = new Intl.NumberFormat('id-ID', {
  style: 'currency', currency: 'IDR', maximumFractionDigits: 0,
});

function renderEcoMarketPrices(data) {
  const wrap = document.getElementById('ecoMarketPrices');
  if (!wrap) return;

  const badge = document.getElementById('ecoMarketBadge');
  const st = (data.status || {}).status;
  if (badge) {
    const map = {
      live: ['Pasar Semarang · live', 'bg-emerald-100 text-emerald-700'],
      fallback: ['Pasar Semarang · cadangan', 'bg-slate-200 text-slate-600'],
    };
    const [txt, cls] = map[st] || ['Pasar Semarang · memuat', 'bg-slate-100 text-slate-500'];
    badge.textContent = txt;
    badge.className = `shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${cls}`;
  }

  wrap.innerHTML = (data.items || []).map((it) => {
    const color = ECO_MARKET_COLORS[it.key] || '#64748b';
    const up = it.change_pct > 0;
    const flat = Math.abs(it.change_pct) < 0.05;
    const tone = flat ? 'text-slate-500' : up ? 'text-rose-600' : 'text-emerald-600';
    const arrow = flat ? '•' : up ? '▲' : '▼';
    const delta = Math.abs(it.change);
    const markets = [it.bandarjo, it.projo].filter(v => v != null);
    return `
      <div class="rounded-xl border border-slate-100 bg-slate-50/60 p-3">
        <div class="flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full shrink-0" style="background:${color}"></span>
          <p class="text-[11px] font-semibold text-slate-600 truncate">${it.label}</p>
        </div>
        <p class="text-lg font-extrabold text-slate-900 mt-1">${ECO_RUPIAH.format(it.price)}
          <span class="text-[10px] font-semibold text-slate-400">/kg</span></p>
        <p class="text-[10px] font-bold ${tone} mt-0.5">
          ${arrow} ${ECO_RUPIAH.format(delta)} (${up ? '+' : ''}${it.change_pct}%)
          <span class="font-normal text-slate-400">sejak ${it.first_date || '—'}</span>
        </p>
        <p class="text-[10px] text-slate-500 mt-1">
          Kurs menyeret +${it.kurs_pull_pct}% ·
          selisih riil ${it.gap_pct > 0 ? '+' : ''}${it.gap_pct}%
        </p>
        ${markets.length ? `<p class="text-[9px] text-slate-400 mt-0.5">
          Bandarjo ${ECO_RUPIAH.format(it.bandarjo)} · Projo ${ECO_RUPIAH.format(it.projo)}
        </p>` : ''}
      </div>`;
  }).join('');

  const note = document.getElementById('ecoMarketNote');
  if (note) {
    const n = (data.items || []).reduce((a, i) => Math.max(a, i.points || 0), 0);
    note.textContent =
      `Sumber: data.semarangkab.go.id · hingga ${n} titik harga harian per komoditas. ` +
      `Kolom "Hari Ini" adalah rata-rata pasar Bandarjo & Projo. ` +
      `Selisih riil = kenaikan harga aktual − tarikan kurs; ` +
      `nilai positif berarti ada faktor lain di luar kurs (pakan, musim, distribusi).`;
  }

  const canvas = document.getElementById('chartEcoMarketPrices');
  if (!canvas || typeof Chart === 'undefined') return;
  const series = data.series || {};
  const keys = Object.keys(series).filter(k => (series[k].points || []).length);
  if (!keys.length) return;

  const dates = Array.from(new Set(
    keys.flatMap(k => series[k].points.map(p => p.date))
  )).sort();

  const datasets = keys.map(k => {
    const byDate = Object.fromEntries(series[k].points.map(p => [p.date, p.price]));
    return {
      label: series[k].label,
      data: dates.map(d => (d in byDate ? byDate[d] : null)),
      borderColor: ECO_MARKET_COLORS[k],
      backgroundColor: 'transparent',
      borderWidth: 2,
      tension: 0.3,
      spanGaps: true,
      pointRadius: 0,
      pointHoverRadius: 5,
      pointHoverBorderWidth: 2,
    };
  });

  if (chartEcoMarketPrices) chartEcoMarketPrices.destroy();
  chartEcoMarketPrices = new Chart(canvas, {
    type: 'line',
    data: { labels: dates, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      layout: { padding: { top: 8, right: 8 } },
      plugins: {
        legend: {
          position: 'bottom',
          labels: { boxWidth: 10, font: { size: 10 }, padding: 10, usePointStyle: true },
        },
        tooltip: {
          callbacks: {
            label: (c) => `${c.dataset.label}: ${ECO_RUPIAH.format(c.parsed.y)}/kg`,
          },
        },
      },
      scales: {
        y: {
          title: { display: true, text: 'Rupiah per kg', font: { size: 10 } },
          ticks: {
            font: { size: 10 },
            callback: (v) => 'Rp ' + Number(v).toLocaleString('id-ID'),
          },
        },
        x: {
          ticks: { font: { size: 9 }, maxRotation: 45, minRotation: 0, autoSkip: true, maxTicksLimit: 10 },
        },
      },
    },
  });
}

function renderEcoBenchmark(data) {
  const wrap = document.getElementById('ecoBenchmark');
  if (!wrap) return;

  const badge = document.getElementById('ecoBenchmarkBadge');
  const st = (data.status || {}).status;
  if (badge) {
    const map = {
      live: ['Trading Economics · live', 'bg-emerald-100 text-emerald-700'],
      fallback: ['Trading Economics · gagal', 'bg-slate-200 text-slate-600'],
    };
    const [txt, cls] = map[st] || ['Trading Economics · memuat', 'bg-slate-100 text-slate-500'];
    badge.textContent = txt;
    badge.className = `shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${cls}`;
  }

  wrap.innerHTML = (data.items || []).map((it) => {
    if (!it.ok) {
      return `<div class="rounded-xl border border-slate-100 bg-slate-50/60 p-3">
        <p class="text-[11px] font-semibold text-slate-600">${it.label}</p>
        <p class="text-sm font-extrabold text-slate-400 mt-1">Tidak terbaca</p></div>`;
    }
    const val = Number(it.last);
    const shown = it.unit.startsWith('USD')
      ? val.toLocaleString('en-US', { maximumFractionDigits: 2 })
      : val.toLocaleString('en-US', { maximumFractionDigits: 0 });
    const fc = (it.forecast || []).filter(v => typeof v === 'number');
    return `
      <div class="rounded-xl border border-slate-100 bg-slate-50/60 p-3">
        <div class="flex items-center justify-between gap-2">
          <p class="text-[11px] font-semibold text-slate-600 truncate">${it.label}</p>
          <span class="text-[9px] font-bold text-slate-400 shrink-0">${it.exchange}</span>        </div>
        <p class="text-lg font-extrabold text-slate-900 mt-1">${shown}
          <span class="text-[10px] font-semibold text-slate-400">${it.unit}</span></p>
        <p class="text-[10px] text-slate-500 mt-0.5">${it.relevance}</p>
        ${fc.length ? `<p class="text-[10px] font-bold text-slate-600 mt-1.5">
          Ramalan 1T ${fc[0].toLocaleString('en-US', { maximumFractionDigits: 2 })}
          → 2T ${fc[1].toLocaleString('en-US', { maximumFractionDigits: 2 })}
        </p>` : ''}
      </div>`;
  }).join('');

  const note = document.getElementById('ecoBenchmarkNote');
  if (note) {
    note.textContent =
      `Kedelai CBOT dihargai USD/bushel (1 bushel kedelai ≈ 27,2 kg), ` +
      `sedangkan telur kontrak Dalian (DCE) dihargai CNY per 500 kg — ` +
      `keduanya acuan global, bukan harga ritel Indonesia.`;
  }
}


// ====================================================
// CETAK / UNDUH LAPORAN
// ====================================================
function reportMonthsParam() {
  const from = document.getElementById('reportMonthFrom')?.value || currentMonth;
  const to = document.getElementById('reportMonthTo')?.value || currentMonth;
  if (!from || !to) return '';

  const [fy, fm] = from.split('-').map(Number);
  const [ty, tm] = to.split('-').map(Number);
  const start = fy * 12 + (fm - 1);
  const end = ty * 12 + (tm - 1);
  if (end < start) return from; // rentang terbalik -> pakai bulan awal saja

  const months = [];
  for (let i = start; i <= end && months.length < 24; i++) {
    months.push(`${Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}`);
  }
  return months.join(',');
}

function describeRange(param) {
  if (!param) return '';
  const months = param.split(',');
  const names = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun',
                 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
  const fmt = (m) => {
    const [y, mo] = m.split('-');
    return `${names[Number(mo) - 1]} ${y}`;
  };
  if (months.length === 1) return fmt(months[0]);
  return `${fmt(months[0])} - ${fmt(months[months.length - 1])} (${months.length} bln)`;
}

async function refreshReportStats() {
  const box = document.getElementById('reportQuickStats');
  if (!box) return;

  const param = reportMonthsParam();
  if (!param) return;

  try {
    const res = await authFetch(`/api/reports/preview?months=${encodeURIComponent(param)}`);
    if (!res.ok) throw new Error('gagal');
    const data = await res.json();
    const s = data.summary;

    const tiles = [
      { label: 'Pemasukan', value: s.total_income, tone: 'text-emerald-600', sub: `${s.income_count} transaksi` },
      { label: 'Pengeluaran', value: s.total_expense, tone: 'text-rose-600', sub: `${s.expense_count} transaksi` },
      {
        label: 'Saldo Bersih', value: s.balance,
        tone: s.balance >= 0 ? 'text-emerald-600' : 'text-rose-600',
        sub: `tabungan ${s.savings_rate}%`,
      },
      { label: 'Rata-rata/Hari', value: s.daily_average_expense, tone: 'text-slate-700', sub: 'hari aktif belanja' },
    ];

    box.innerHTML = tiles.map(t => `
      <div class="rounded-xl bg-slate-50 border border-slate-100 px-3 py-2">
        <p class="text-[9px] uppercase tracking-wide font-bold text-slate-400">${t.label}</p>
        <p class="text-sm font-extrabold ${t.tone} mt-0.5">${ECO_RUPIAH.format(t.value)}</p>
        <p class="text-[9px] text-slate-400">${t.sub}</p>
      </div>`).join('');
  } catch {
    box.innerHTML = `<p class="col-span-4 text-[11px] text-slate-400">
      Ringkasan belum bisa dimuat. Laporan tetap dapat diunduh.</p>`;
  }
}

function downloadReport(format) {
  const param = reportMonthsParam();
  if (!param) {
    showToast?.('Pilih bulan laporan terlebih dahulu.', 'error');
    return;
  }
  const url = `/api/reports/export?format=${format}&months=${encodeURIComponent(param)}`;
  // Diunduh lewat blob supaya header Authorization tetap ikut terkirim.
  authFetch(url)
    .then(async (res) => {
      if (!res.ok) {
        const msg = await res.text().catch(() => '');
        throw new Error(msg || `HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const disposition = res.headers.get('Content-Disposition') || '';
      const match = /filename="([^"]+)"/.exec(disposition);
      const name = match ? match[1] : `laporan.${format}`;

      const href = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = href;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(href), 4000);
      showToast?.(`Laporan ${format.toUpperCase()} diunduh.`, 'success');
    })
    .catch((err) => {
      showToast?.(`Gagal mengunduh laporan: ${err.message}`, 'error');
    });
}

function printReport() {
  const param = reportMonthsParam();
  if (!param) {
    showToast?.('Pilih bulan laporan terlebih dahulu.', 'error');
    return;
  }
  const url = `/api/reports/export?format=html&inline=true&months=${encodeURIComponent(param)}`;
  authFetch(url)
    .then(async (res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const html = await res.text();
      const win = window.open('', '_blank');
      if (!win) {
        showToast?.('Popup diblokir. Izinkan popup untuk mencetak.', 'error');
        return;
      }
      win.document.open();
      win.document.write(html);
      win.document.close();
      win.focus();
      setTimeout(() => win.print(), 600);
    })
    .catch((err) => showToast?.(`Gagal menyiapkan cetak: ${err.message}`, 'error'));
}

function initReportControls() {
  const from = document.getElementById('reportMonthFrom');
  const to = document.getElementById('reportMonthTo');
  if (!from || !to) return;

  if (!from.value) from.value = currentMonth;
  if (!to.value) to.value = currentMonth;
  from.dataset.prevMonth = from.value;
  to.dataset.prevMonth = to.value;

  const onRangeChange = () => {
    const info = document.getElementById('reportRangeInfo');
    if (info) info.textContent = describeRange(reportMonthsParam());
    from.dataset.prevMonth = from.value;
    to.dataset.prevMonth = to.value;
    refreshReportStats();
  };

  from.addEventListener('change', onRangeChange);
  to.addEventListener('change', onRangeChange);

  document.getElementById('btnReportPrint')?.addEventListener('click', printReport);
  document.getElementById('btnReportXlsx')?.addEventListener('click', () => downloadReport('xlsx'));
  document.getElementById('btnReportCsv')?.addEventListener('click', () => downloadReport('csv'));

  onRangeChange();
}
