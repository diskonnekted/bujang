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
    refreshCurrentTabData();
  });

  const todayStr = `${year}-${month}-${String(now.getDate()).padStart(2, '0')}`;
  document.getElementById('expenseDateInput').value = todayStr;
  document.getElementById('incomeDateInput').value = todayStr;

  // Initialize auth first, then load data
  await initAuth();
  await loadPriceReferencesCache();
  loadAnalytics();

  if (window.lucide) lucide.createIcons();
});

// Tab Switcher
function switchTab(tabId) {
  currentTab = tabId;
  const sections = ['analytics', 'expenses', 'incomes', 'prices', 'budgets', 'android'];
  
  sections.forEach(sec => {
    const el = document.getElementById(`section-${sec}`);
    const tabBtn = document.getElementById(`tab-${sec}`);
    if (sec === tabId) {
      el.classList.remove('hidden');
      el.classList.add('fade-in');
      tabBtn.className = 'tab-btn flex items-center gap-2 px-3 py-1.5 rounded-lg text-emerald-700 bg-emerald-50 font-bold transition';
    } else {
      el.classList.add('hidden');
      el.classList.remove('fade-in');
      tabBtn.className = 'tab-btn flex items-center gap-2 px-3 py-1.5 rounded-lg text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition';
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
    document.getElementById('expenseCategoryInput').value = editItem.category;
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

  const payload = {
    title: document.getElementById('expenseTitleInput').value.trim(),
    category: document.getElementById('expenseCategoryInput').value,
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
// INCOMES (PEMASUKAN & SUMBER SAMPINGAN)
// ====================================================
function onIncomeTypeChanged() {
  const type = document.getElementById('incomeTypeInput').value;
  const catInput = document.getElementById('incomeCategoryInput');
  if (type === 'salary') catInput.value = 'Gaji Utama';
  else if (type === 'side_income') catInput.value = 'Pekerjaan Sampingan';
  else if (type === 'investment') catInput.value = 'Investasi & Pasif';
  else catInput.value = 'Bonus / Lain-lain';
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
    }
  } catch (err) {
    showToast('Gagal menghapus anggaran', 'error');
  }
}

async function submitBudget(event) {
  event.preventDefault();
  const payload = {
    category: document.getElementById('budgetCategoryInput').value,
    monthly_limit: parseFloat(document.getElementById('budgetLimitInput').value),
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
