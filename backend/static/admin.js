/* ==========================================================================
   Clinic Admin — single-page dashboard (vanilla JS, no dependencies)
   ========================================================================== */
(() => {
  'use strict';

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));

  const SERVICES = [
    'استشارة / فحص عام',
    'زراعة الأسنان',
    'تجميل الأسنان',
    'قلع الأسنان وجراحة الفم',
    'معالجة لبية وترميمية',
    'التيجان والجسور',
    'أسنان الأطفال',
    'متابعة / مراجعة',
  ];
  const STATUS = {
    pending: { label: 'بانتظار التأكيد', cls: 'pending' },
    confirmed: { label: 'مؤكد', cls: 'confirmed' },
    completed: { label: 'مكتمل', cls: 'completed' },
    cancelled: { label: 'ملغي', cls: 'cancelled' },
  };
  const AR_LOCALE = 'ar-SY-u-nu-latn-ca-gregory';
  const PAGE_SIZE = 20;
  const AR_MONTH_NAMES = ['كانون الثاني', 'شباط', 'آذار', 'نيسان', 'أيار', 'حزيران', 'تموز', 'آب', 'أيلول', 'تشرين الأول', 'تشرين الثاني', 'كانون الأول'];
  const AR_MONTH_ORDINALS = ['الأول', 'الثاني', 'الثالث', 'الرابع', 'الخامس', 'السادس', 'السابع', 'الثامن', 'التاسع', 'العاشر', 'الحادي عشر', 'الثاني عشر'];
  const SPLASH_MIN_MS = 320;
  const SPLASH_FADE_MS = 240;
  const bootStartedAt = (window.performance && typeof performance.now === 'function') ? performance.now() : Date.now();
  let splashHidden = false;

  const CASE_TEMPLATES = [
    {
      label: 'تسوس سطحي — حشوة تجميلية',
      title: 'تقرير طبي',
      complaint: 'ألم خفيف عند تناول الحلويات أو المشروبات الباردة في أحد الأسنان الخلفية.',
      diagnosis: 'تسوس سطحي في الطاحن الخلفي دون وصول إلى لب السن.',
      treatment: 'إزالة التسوس وتنظيف التجويف ثم وضع حشوة تجميلية باللون المطابق للسن مع ضبط الإطباق.',
      medications: 'Paracetamol 500mg — قرص عند الحاجة للألم.\nتجنّب الأكل القاسي أو اللزج على السن لمدة 24 ساعة.',
      follow_up: 'مراجعة بعد 6 أشهر أو عند ظهور أي أعراض.',
      notes: '',
    },
    {
      label: 'التهاب لبّي حاد — معالجة لبية',
      title: 'تقرير طبي',
      complaint: 'ألم شديد ونابض في الضرس السفلي الأيمن منذ ثلاثة أيام، يزداد ليلاً وعند تناول المشروبات الباردة.',
      diagnosis: 'التهاب لبّي حاد مع تسوس عميق.',
      treatment: 'معالجة لبية في جلستين تحت تخدير موضعي مع وضع حشوة مؤقتة بين الجلستين.',
      medications: 'Amoxicillin 500mg — كبسولة كل 8 ساعات لمدة 5 أيام.\nIbuprofen 400mg — قرص عند الحاجة للألم بعد الطعام.\nالمضمضة بماء دافئ وملح مرتين يومياً.',
      follow_up: 'مراجعة بعد أسبوع لتركيب التاج الدائم.',
      notes: '',
    },
    {
      label: 'قلع سن — تعليمات ما بعد القلع',
      title: 'تقرير طبي',
      complaint: 'ألم شديد وتورم حول الضرس مع صعوبة في المضغ.',
      diagnosis: 'خراب واسع في الضرس يستدعي القلع.',
      treatment: 'قلع الضرس تحت تخدير موضعي مع تنظيف المنطقة ووضع شاش ضاغط.',
      medications: 'Amoxicillin 500mg — كبسولة كل 8 ساعات لمدة 5 أيام.\nIbuprofen 400mg — قرص عند الحاجة للألم بعد الطعام.\nوضع كمادات باردة من الخارج لمدة 15 دقيقة كل ساعة في اليوم الأول.',
      follow_up: 'مراجعة بعد أسبوع لإزالة الخيوط وفحص مكان القلع.',
      notes: 'تجنّب المضمضة القوية والتدخين والبصق لمدة 24 ساعة.',
    },
    {
      label: 'التهاب لثة — تنظيف الجير',
      title: 'تقرير طبي',
      complaint: 'نزيف بسيط في اللثة عند تنظيف الأسنان وانبعاث رائحة فم كريهة.',
      diagnosis: 'التهاب لثة بسيط بسبب تراكم الجير والكلس.',
      treatment: 'تنظيف الأسنان وإزالة الجير والكلس فوق وتحت اللثة مع تلميع الأسطح.',
      medications: 'مضمضة الكلورهيكسيدين 0.12% — مرتان يومياً لمدة أسبوع.\nاستخدام فرشاة ناعمة ومعجون مخصص للثة.',
      follow_up: 'مراجعة بعد شهر لتقييم التئام اللثة.',
      notes: '',
    },
    {
      label: 'زراعة أسنان — مراجعة أولى',
      title: 'تقرير طبي',
      complaint: 'فقدان أحد الأضراس الخلفية وصعوبة في المضغ على الجهة المصابة.',
      diagnosis: 'فقدان سن خلفي مع عظم كافٍ للزراعة.',
      treatment: 'فحص سريري وصور شعاعية لتقييم العظم، ثم تخطيط موضع الزراعة وشرح خطة العلاج للمريض.',
      medications: 'Amoxicillin 500mg — كبسولة كل 8 ساعات لمدة 5 أيام بعد الزراعة.\nIbuprofen 400mg — عند الحاجة للألم.\nمضمضة الكلورهيكسيدين 0.12% — مرتان يومياً.',
      follow_up: 'مراجعة بعد أسبوع، ثم بعد 3 أشهر لتركيب التاج.',
      notes: '',
    },
    {
      label: 'حساسية أسنان — انكشاف عنق السن',
      title: 'تقرير طبي',
      complaint: 'ألم حاد قصير عند تناول البارد أو الحلو في أحد الأسنان الأمامية.',
      diagnosis: 'حساسية عاجية بسبب انكشاف عنق السن.',
      treatment: 'تطبيق طلاء معالج للحساسية على منطقة انكشاف العاج وتلميع السن.',
      medications: 'معجون أسنان مخصص للحساسية — مرتان يومياً.\nتجنّب المشروبات شديدة البرودة أو الحمضية مؤقتاً.',
      follow_up: 'مراجعة بعد أسبوعين لتقييم استمرار الحساسية.',
      notes: '',
    },
    {
      label: 'كسر سن — ترميم تجميلي',
      title: 'تقرير طبي',
      complaint: 'كسر في الحافة الأمامية للسن العلوي بعد سقوط بسيط دون ألم شديد.',
      diagnosis: 'كسر في تاج السن الأمامي دون انكشاف اللب.',
      treatment: 'تنظيف وتخريش الحافة المكسورة ثم ترميمها بحشوة تجميلية وتلميع السطح.',
      medications: 'Ibuprofen 400mg — عند الحاجة للألم.\nتجنّب قضم الأطعمة القاسية بالسن لمدة أسبوع.',
      follow_up: 'مراجعة بعد أسبوع لفحص الترميم.',
      notes: '',
    },
    {
      label: 'التهاب دواعم السن — علاج غير جراحي',
      title: 'تقرير طبي',
      complaint: 'تخلخل بسيط في الأسنان وتراجع في اللثة مع نزيف عند المضغ.',
      diagnosis: 'التهاب دواعم السن الخفيف إلى المتوسط.',
      treatment: 'تنظيف وتنعيم الجذور تحت اللثة مع تثقيف المريض حول طريقة تفريش الأسنان.',
      medications: 'مضمضة الكلورهيكسيدين 0.12% — مرتان يومياً لمدة أسبوع.\nاستخدام فرشاة ناعمة والخيط السني يومياً.',
      follow_up: 'مراجعة بعد 4 أسابيع لتقييم الاستجابة.',
      notes: '',
    },
  ];

  const state = {
    csrf: '',
    username: '',
    doctorName: 'د. عبدالله عبد الحكيم العوض',
    shareExpiryDays: 14,
    view: 'dashboard',
    apptFilter: 'upcoming',
    patients: [],
    patientsLoaded: false,
    patientOptions: [],
    patientOptionsLoaded: false,
    pages: { appointments: 1, patients: 1, reports: 1, monthlyReports: 1 },
    dashboard: null,
    patientDetail: null,
    share: null,
    confirmAction: null,
    searchTimers: {},
    lightbox: null,
    photoTargetPatient: null,
    enhancing: false,
    monthlyMonth: '',
  };

  /* ------------------------------------------------------------------ utils */
  const esc = (value) => String(value ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

  const nl2br = (value) => esc(value).replace(/\r?\n/g, '<br>');

  function parseDateParts(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
    if (!m) return null;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    return { y, m: mo, d, date: new Date(y, mo - 1, d, 12, 0, 0) };
  }

  function fmtDate(iso, { weekday = false, short = false } = {}) {
    const p = parseDateParts(iso);
    if (!p) return iso || '—';
    const opts = short ? { day: 'numeric', month: 'long' } : { day: 'numeric', month: 'long', year: 'numeric' };
    if (weekday) opts.weekday = 'long';
    try { return new Intl.DateTimeFormat(AR_LOCALE, opts).format(p.date); } catch (e) { return iso; }
  }

  function fmtDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    try {
      return new Intl.DateTimeFormat(AR_LOCALE, { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }).format(d);
    } catch (e) { return iso; }
  }

  function todayClinic() {
    try {
      return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Damascus', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    } catch (e) {
      const d = new Date();
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    }
  }

  function digitsOf(phone) { return String(phone || '').replace(/\D/g, ''); }

  function waNumber(phone) {
    let d = digitsOf(phone);
    if (!d) return '';
    if (d.startsWith('00')) d = d.slice(2);
    if (d.startsWith('0')) d = '963' + d.slice(1);
    return d.length >= 8 ? d : '';
  }

  let toastTimer = 0;
  function toast(message, isError = false) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.toggle('toast--error', isError);
    el.classList.add('is-visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-visible'), 3200);
  }

  async function api(path, { method = 'GET', body = null, handleAuth = true } = {}) {
    const headers = { Accept: 'application/json' };
    const opts = { method, headers, credentials: 'same-origin' };
    if (body !== null) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    if (method !== 'GET' && method !== 'HEAD') headers['X-CSRF-Token'] = state.csrf;
    let response;
    try {
      response = await fetch(path, opts);
    } catch (e) {
      throw new Error('تعذّر الاتصال بالخادم. تحقق من اتصالك بالإنترنت.');
    }
    let data = {};
    try { data = await response.json(); } catch (e) { data = {}; }
    if (response.status === 401 && handleAuth) {
      showLogin(data.error || 'انتهت الجلسة. يرجى تسجيل الدخول مرة أخرى.');
      throw new Error(data.error || 'انتهت الجلسة.');
    }
    if (!response.ok) throw new Error(data.error || 'حدث خطأ غير متوقع. حاول مرة أخرى.');
    return data;
  }

  /* ------------------------------------------------------------------ modals */
  function prefersTouchUI() {
    try { return window.matchMedia('(hover: none) and (pointer: coarse)').matches; } catch (e) { return false; }
  }
  function focusModalField(selector) {
    // On phones/tablets, opening the keyboard automatically while the sheet is opening makes the fields jump.
    if (prefersTouchUI()) return;
    const target = $(selector);
    if (!target) return;
    setTimeout(() => { if (target.isConnected) target.focus({ preventScroll: true }); }, 80);
  }
  function ensureModalFieldVisible(field) {
    const scroller = field && field.closest ? field.closest('.modal.is-open .modal-body') : null;
    if (!scroller) return;
    const r = field.getBoundingClientRect();
    const s = scroller.getBoundingClientRect();
    if (!r.width && !r.height) return;
    const actions = scroller.querySelector('.modal-actions');
    let bottomGuard = 26;
    if (actions) {
      const ar = actions.getBoundingClientRect();
      if (ar.height) bottomGuard = Math.max(26, s.bottom - ar.top + 14);
    }
    bottomGuard = Math.min(bottomGuard, s.height * 0.45);
    const topPad = 14;
    if (r.bottom > s.bottom - bottomGuard) {
      scroller.scrollTop += r.bottom - (s.bottom - bottomGuard);
    } else if (r.top < s.top + topPad) {
      scroller.scrollTop -= (s.top + topPad - r.top);
    }
  }
  function initViewportHeight() {
    const root = document.documentElement;
    const vv = window.visualViewport;
    let raf = 0;
    const apply = () => {
      raf = 0;
      const height = vv ? vv.height : window.innerHeight;
      const top = vv ? vv.offsetTop : 0;
      root.style.setProperty('--vv-height', `${Math.round(height)}px`);
      root.style.setProperty('--vv-top', `${Math.round(top)}px`);
      root.classList.toggle('keyboard-open', Boolean(vv && height < window.innerHeight - 120));
      const active = document.activeElement;
      if (active && active.closest && active.closest('.modal.is-open .modal-body')) {
        window.setTimeout(() => ensureModalFieldVisible(active), 70);
      }
    };
    const schedule = () => { if (!raf) raf = window.requestAnimationFrame(apply); };
    if (vv) {
      vv.addEventListener('resize', schedule);
      vv.addEventListener('scroll', schedule);
    }
    window.addEventListener('resize', schedule);
    window.addEventListener('orientationchange', schedule);
    apply();
    document.addEventListener('focusin', (e) => {
      if (!e.target || !e.target.closest || !e.target.closest('.modal.is-open .modal-body')) return;
      window.setTimeout(() => ensureModalFieldVisible(e.target), 320);
    });
  }
  function syncBodyLock() {
    document.body.classList.toggle('modal-open', $$('.modal.is-open').length > 0);
  }
  function openModal(id) {
    const el = typeof id === 'string' ? $('#' + id) : id;
    if (!el) return;
    el.classList.add('is-open');
    el.setAttribute('aria-hidden', 'false');
    const body = el.querySelector('.modal-body');
    if (body) body.scrollTop = 0;
    syncBodyLock();
  }
  function closeModal(target) {
    const el = typeof target === 'string' ? $('#' + target) : target;
    if (!el) return;
    const active = document.activeElement;
    if (active && active.closest && active.closest('.modal')) active.blur();
    el.classList.remove('is-open');
    el.setAttribute('aria-hidden', 'true');
    syncBodyLock();
  }
  function closeAllModals() {
    const active = document.activeElement;
    if (active && active.closest && active.closest('.modal')) active.blur();
    $$('.modal.is-open').forEach((m) => { m.classList.remove('is-open'); m.setAttribute('aria-hidden', 'true'); });
    syncBodyLock();
  }
  function confirmDialog(message, onConfirm) {
    $('#confirmText').textContent = message;
    state.confirmAction = onConfirm;
    openModal('confirmModal');
  }

  /* ------------------------------------------------------------------ auth */
  function hideSplash() {
    if (splashHidden) return;
    splashHidden = true;
    const splash = $('#splashScreen');
    if (!splash) return;
    const now = (window.performance && typeof performance.now === 'function') ? performance.now() : Date.now();
    const wait = Math.max(0, SPLASH_MIN_MS - (now - bootStartedAt));
    setTimeout(() => {
      splash.classList.add('is-hiding');
      splash.setAttribute('aria-hidden', 'true');
      setTimeout(() => { splash.hidden = true; }, SPLASH_FADE_MS);
    }, wait);
  }

  function showLogin(message = '') {
    closeAllModals();
    stopAlertPolling();
    hideSplash();
    $('#appView').hidden = true;
    $('#loginView').hidden = false;
    const err = $('#loginError');
    err.hidden = !message;
    err.textContent = message || '';
    $('#loginPassword').value = '';
    setTimeout(() => $('#loginUsername').focus({ preventScroll: true }), 80);
  }

  function enterApp() {
    hideSplash();
    $('#loginView').hidden = true;
    $('#appView').hidden = false;
    $('#dashGreeting').textContent = 'أهلاً بك دكتور';
    switchView('dashboard', { focus: false });
    startAlertCenter();
  }

  async function checkSession() {
    try {
      const res = await fetch('/api/admin/me', { headers: { Accept: 'application/json' }, credentials: 'same-origin' });
      if (!res.ok) { showLogin(); return; }
      const data = await res.json();
      if (!data.authenticated) { showLogin(); return; }
      state.csrf = data.csrf;
      state.username = data.username || '';
      state.doctorName = data.doctor_name || state.doctorName;
      state.shareExpiryDays = data.share_expiry_days || 14;
      enterApp();
    } catch (e) {
      showLogin('تعذّر الاتصال بالخادم. حاول تحديث الصفحة.');
    }
  }

  function initTouchFeedback() {
    if (!window.PointerEvent) return;
    let pressed = null;
    const clear = () => {
      if (!pressed) return;
      pressed.classList.remove('is-pressed');
      pressed = null;
    };
    document.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'mouse' || e.button > 0 || !e.target || !e.target.closest) return;
      const el = e.target.closest('button, a, summary, [role="button"]');
      if (!el || el.disabled) return;
      clear();
      pressed = el;
      el.classList.add('is-pressed');
    }, { passive: true });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach((evt) => document.addEventListener(evt, clear, { passive: true }));
    window.addEventListener('blur', clear);
    window.addEventListener('scroll', clear, { passive: true, capture: true });
  }

  async function init() {
    bindStaticEvents();
    initTouchFeedback();
    initViewportHeight();
    fillCaseTemplateOptions();
    registerServiceWorker();
    updateIosInstallBanner();
    $('#loginUsername').value = '';
    await checkSession();
  }

  function registerServiceWorker() {
    if (!('serviceWorker' in navigator)) return;
    try {
      navigator.serviceWorker.register('/admin/sw.js', { scope: '/admin' }).catch(() => {});
    } catch (e) { /* PWA offline shell is optional */ }
  }

  function fillCaseTemplateOptions() {
    const sel = $('#repCaseTemplate');
    if (!sel || sel.options.length > 1) return;
    CASE_TEMPLATES.forEach((tpl, idx) => {
      const opt = document.createElement('option');
      opt.value = String(idx);
      opt.textContent = tpl.label;
      sel.append(opt);
    });
  }

  function bindStaticEvents() {
    $('#loginForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const err = $('#loginError'); err.hidden = true;
      const username = $('#loginUsername').value.trim();
      const password = $('#loginPassword').value;
      if (!username || !password) { err.textContent = 'يرجى إدخال اسم المستخدم وكلمة المرور.'; err.hidden = false; return; }
      const btn = $('#loginBtn'); btn.disabled = true; btn.textContent = 'جارٍ الدخول...';
      try {
        const data = await api('/api/admin/login', { method: 'POST', body: { username, password }, handleAuth: false });
        state.csrf = data.csrf; state.username = data.username; state.doctorName = data.doctor_name || state.doctorName;
        state.patientsLoaded = false;
        state.patientOptionsLoaded = false;
        state.patients = [];
        state.patientOptions = [];
        state.pages = { appointments: 1, patients: 1, reports: 1, monthlyReports: 1 };
        enterApp();
      } catch (error) {
        err.textContent = error.message; err.hidden = false;
        $('#loginPassword').value = '';
        $('#loginPassword').focus();
      } finally {
        btn.disabled = false; btn.textContent = 'تسجيل الدخول';
      }
    });

    $('#btnLogout').addEventListener('click', async () => {
      try { await api('/api/admin/logout', { method: 'POST' }); } catch (e) { /* ignore */ }
      state.csrf = ''; state.patients = []; state.patientsLoaded = false;
      state.patientOptions = []; state.patientOptionsLoaded = false;
      state.pages = { appointments: 1, patients: 1, reports: 1, monthlyReports: 1 };
      showLogin();
    });

    $('#btnChangePassword').addEventListener('click', () => {
      $('#passwordForm').reset();
      openModal('passwordModal');
      focusModalField('#pwdCurrent');
    });

    $('#passwordForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const current = $('#pwdCurrent').value;
      const next = $('#pwdNew').value;
      const confirm = $('#pwdConfirm').value;
      if (!current) { toast('أدخل كلمة المرور الحالية.', true); return; }
      if (next.length < 8) { toast('كلمة المرور الجديدة يجب أن تكون 8 أحرف على الأقل.', true); return; }
      if (next !== confirm) { toast('تأكيد كلمة المرور غير مطابق.', true); return; }
      const btn = $('#pwdSaveBtn'); btn.disabled = true; btn.textContent = 'جارٍ الحفظ...';
      try {
        const data = await api('/api/admin/change-password', { method: 'POST', body: { current_password: current, new_password: next } });
        if (data.csrf) state.csrf = data.csrf;
        closeModal('passwordModal');
        toast(data.message || 'تم تغيير كلمة المرور بنجاح.');
      } catch (error) { toast(error.message, true); }
      finally { btn.disabled = false; btn.textContent = 'تغيير كلمة المرور'; }
    });

    // Global click delegation
    document.addEventListener('click', (e) => {
      const closer = e.target.closest('[data-close-modal]');
      if (closer) { closeModal(closer.closest('.modal')); return; }
      if (e.target.classList && e.target.classList.contains('modal') && e.target.id !== 'confirmModal') {
        closeModal(e.target); return;
      }
      const nav = e.target.closest('[data-nav-view]');
      if (nav) { e.preventDefault(); switchView(nav.dataset.navView); return; }
      const chip = e.target.closest('[data-appt-filter]');
      if (chip) { setApptFilter(chip.dataset.apptFilter); return; }
      const actionEl = e.target.closest('[data-action]');
      if (actionEl) handleAction(actionEl);
    });

    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      const open = $$('.modal.is-open');
      if (open.length) { const top = open[open.length - 1]; if (top.id === 'confirmModal') cancelConfirm(); else closeModal(top); }
    });

    $('#confirmYes').addEventListener('click', async () => {
      const fn = state.confirmAction; state.confirmAction = null;
      closeModal('confirmModal');
      if (typeof fn === 'function') await fn();
    });
    $('#confirmNo').addEventListener('click', cancelConfirm);

    // filters / search
    $('#apptSearch').addEventListener('input', () => debounce('appt', () => { state.pages.appointments = 1; loadAppointments(); }, 320));
    $('#patientSearch').addEventListener('input', () => debounce('patient', () => { state.pages.patients = 1; loadPatients(); }, 320));
    $('#reportSearch').addEventListener('input', () => debounce('report', () => { state.pages.reports = 1; loadReports(); }, 320));
    $('#btnRefreshDashboard').addEventListener('click', () => loadDashboard());
    $('#btnAlerts').addEventListener('click', () => {
      alerts.unread = 0;
      renderAlertsBadge();
      state.apptFilter = 'pending';
      state.pages.appointments = 1;
      $$('#apptFilters .chip').forEach((c) => c.classList.toggle('is-active', c.dataset.apptFilter === 'pending'));
      switchView('appointments');
    });
    $('#pushEnableBtn').addEventListener('click', enablePushNotifications);
    $('#pushTestBtn').addEventListener('click', sendTestPush);
    $('#pushDisableBtn').addEventListener('click', disablePushNotifications);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) pollAlerts(); });

    $('#apptPatientSelect').addEventListener('change', onApptPatientChange);
    $('#repPatientSelect').addEventListener('change', () => fillReportAppointments($('#repPatientSelect').value, ''));
    $('#repCaseTemplate').addEventListener('change', onCaseTemplateChange);
    $('#btnAiEnhance').addEventListener('click', enhanceReportWithAI);
    $('#photoCameraInput').addEventListener('change', onPhotoInputChange);
    $('#photoGalleryInput').addEventListener('change', onPhotoInputChange);
    $('#btnMonthPrev').addEventListener('click', () => shiftMonth(-1));
    $('#btnMonthNext').addEventListener('click', () => shiftMonth(1));
    $('#btnMonthToday').addEventListener('click', () => {
      state.monthlyMonth = todayClinic().slice(0, 7);
      state.pages.monthlyReports = 1;
      $('#monthlyReportSearch').value = '';
      loadMonthlyReports().catch((error) => toast(error.message, true));
    });
    $('#monthlyMonthPicker').addEventListener('change', (e) => {
      if (!e.target.value) return;
      state.monthlyMonth = e.target.value;
      state.pages.monthlyReports = 1;
      $('#monthlyReportSearch').value = '';
      loadMonthlyReports().catch((error) => toast(error.message, true));
    });
    $('#monthlyReportSearch').addEventListener('input', () => debounce('monthlyReport', () => {
      state.pages.monthlyReports = 1;
      loadMonthlyReports().catch((error) => toast(error.message, true));
    }, 320));
    $('#apptTime').addEventListener('change', (e) => {
      const custom = $('#apptTimeCustom');
      const isCustom = e.target.value === '__custom__';
      custom.hidden = !isCustom;
      custom.required = isCustom;
      if (!isCustom) custom.value = '';
      else if (!prefersTouchUI()) setTimeout(() => custom.focus({ preventScroll: true }), 40);
    });

    // forms
    $('#appointmentForm').addEventListener('submit', submitAppointment);
    $('#patientForm').addEventListener('submit', submitPatient);
    $('#reportForm').addEventListener('submit', submitReport);
  }

  function cancelConfirm() { state.confirmAction = null; closeModal('confirmModal'); }

  function debounce(key, fn, wait) {
    clearTimeout(state.searchTimers[key]);
    state.searchTimers[key] = setTimeout(fn, wait);
  }

  /* ------------------------------------------------------------------ navigation */
  const VIEW_LOADERS = {
    dashboard: () => loadDashboard(),
    appointments: () => loadAppointments(),
    patients: () => loadPatients(),
    reports: () => loadReports(),
    monthly: () => loadMonthlyReports(),
  };

  async function switchView(view, { focus = true } = {}) {
    if (!VIEW_LOADERS[view]) view = 'dashboard';
    state.view = view;
    $$('.view').forEach((v) => { v.hidden = v.dataset.view !== view; });
    $$('.sidenav-link, .bottom-link').forEach((btn) => btn.classList.toggle('is-active', btn.dataset.navView === view));
    closeAllModals();
    if (focus) window.scrollTo({ top: 0, behavior: 'smooth' });
    try {
      await VIEW_LOADERS[view]();
    } catch (error) {
      if (error.message && !/الجلسة/.test(error.message)) toast(error.message, true);
    }
  }

  async function refreshCurrentView() {
    try { await VIEW_LOADERS[state.view](); } catch (e) { /* toast handled elsewhere */ }
  }

  /* ------------------------------------------------------------------ dashboard */
  async function loadDashboard() {
    const data = await api('/api/admin/dashboard');
    state.dashboard = data;
    const s = data.stats || {};
    $('#statToday').textContent = s.today_total ?? 0;
    $('#statPending').textContent = s.pending ?? 0;
    $('#statPatients').textContent = s.patients ?? 0;
    $('#statReports').textContent = s.reports_month ?? 0;
    $('#dashDate').textContent = `${fmtDate(data.today, { weekday: true })} — نظرة سريعة على اليوم`;
    renderApptList($('#todayList'), data.today_appointments || [], {
      emptyTitle: 'لا توجد مواعيد اليوم',
      emptyText: 'يمكنك إضافة موعد جديد أو مراجعة المواعيد القادمة.',
    });
    renderApptList($('#upcomingList'), data.upcoming || [], {
      emptyTitle: 'لا توجد مواعيد قادمة',
      emptyText: 'ستظهر هنا المواعيد القادمة بانتظار التأكيد أو المؤكدة.',
    });
    renderRecentPatients($('#recentPatients'), data.recent_patients || []);
    await loadTelegramPanel().catch(() => {});
    await loadPushPanel().catch(() => {});
    await loadWhatsAppPanel().catch(() => {});
  }

  /* ------------------------------------------------------------------ alerts + web push */
  const alerts = { lastId: null, timer: 0, polling: false, unread: 0 };
  const pushState = { subscribed: false, permission: ('Notification' in window) ? Notification.permission : 'unsupported', publicKey: '' };

  function renderAlertsBadge() {
    const badge = $('#alertsBadge');
    if (!badge) return;
    badge.hidden = alerts.unread <= 0;
    badge.textContent = alerts.unread > 9 ? '9+' : String(alerts.unread);
  }

  function stopAlertPolling() {
    clearTimeout(alerts.timer);
    alerts.timer = 0;
    alerts.polling = false;
    alerts.lastId = null;
    alerts.unread = 0;
    renderAlertsBadge();
  }

  function startAlertCenter() {
    stopAlertPolling();
    pollAlerts();
  }

  function scheduleAlertPoll(ms = 15000) {
    clearTimeout(alerts.timer);
    alerts.timer = setTimeout(() => { pollAlerts(); }, ms);
  }

  async function pollAlerts() {
    clearTimeout(alerts.timer);
    alerts.timer = 0;
    if (!state.csrf || $('#appView').hidden || document.hidden || alerts.polling) return;
    alerts.polling = true;
    try {
      if (alerts.lastId === null) {
        const base = await api('/api/admin/notifications', { handleAuth: false });
        alerts.lastId = Number(base.latest_id || 0);
      } else {
        const data = await api(`/api/admin/notifications?after=${encodeURIComponent(alerts.lastId)}`, { handleAuth: false });
        const fresh = Array.isArray(data.bookings) ? data.bookings : [];
        const latest = Number(data.latest_id || 0);
        if (fresh.length) {
          alerts.unread += fresh.length;
          renderAlertsBadge();
          const last = fresh[fresh.length - 1];
          if (fresh.length === 1) toast(`🦷 حجز جديد: ${last.patient_name} — ${last.service}`);
          else toast(`🦷 ${fresh.length} حجوزات جديدة — آخرها: ${last.patient_name}`);
          if (!pushState.subscribed) showLocalBookingNotification(last);
          if (state.view === 'dashboard') await loadDashboard();
          else if (state.view === 'appointments') await loadAppointments();
        }
        if (latest > alerts.lastId) alerts.lastId = latest;
      }
    } catch (error) {
      /* تجاهل أخطاء الشبكة المؤقتة — تُعاد المحاولة تلقائياً */
    }
    alerts.polling = false;
    if (state.csrf && !$('#appView').hidden) scheduleAlertPoll();
  }

  function ltrIso(value) {
    const text = String(value || '').trim();
    return text ? `\u2066${text}\u2069` : '';
  }

  function formatSlotTime(value) {
    const text = String(value || '').trim();
    const parts = text.split(' — ');
    if (parts.length === 2) return `${parts[0].trim()} (${ltrIso(parts[1])})`;
    return ltrIso(text);
  }

  function showLocalBookingNotification(booking) {
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    const title = `🦷 حجز موعد جديد — ${booking.patient_name}`;
    const options = {
      body: `${booking.service} — ${ltrIso(booking.date)}\n${formatSlotTime(booking.time)}\n${ltrIso(booking.phone)}`.trim(),
      icon: '/admin-assets/icon-192.png',
      badge: '/admin-assets/icon-192.png',
      lang: 'ar', dir: 'rtl',
      tag: `booking-${booking.id}`,
      data: { url: '/admin', bookingId: booking.id },
    };
    try {
      if (navigator.serviceWorker && navigator.serviceWorker.controller) {
        swReady().then((reg) => reg.showNotification(title, options)).catch(() => {});
      } else {
        const n = new Notification(title, options);
        n.onclick = () => { window.focus(); n.close(); };
      }
    } catch (error) { /* ignore */ }
  }

  function isIosDevice() {
    return /iphone|ipad|ipod/i.test(navigator.userAgent || '') || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  }

  function isStandaloneApp() {
    return window.navigator.standalone === true || (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches);
  }

  function updateIosInstallBanner() {
    const banner = $('#iosInstallBanner');
    if (!banner) return;
    banner.hidden = !(isIosDevice() && !isStandaloneApp());
  }

  function pushSupportedHere() {
    return ('serviceWorker' in navigator) && ('PushManager' in window) && ('Notification' in window) && (!isIosDevice() || isStandaloneApp());
  }

  function swReady(timeoutMs = 5000) {
    if (!('serviceWorker' in navigator)) return Promise.reject(new Error('serviceWorker unavailable'));
    return Promise.race([
      navigator.serviceWorker.ready,
      new Promise((_, reject) => setTimeout(() => reject(new Error('serviceWorker timeout')), timeoutMs)),
    ]);
  }

  function urlBase64ToUint8Array(base64String) {
    const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const raw = atob(base64);
    const output = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) output[i] = raw.charCodeAt(i);
    return output;
  }

  async function loadPushPanel() {
    const badge = $('#pushStatusBadge');
    const hint = $('#pushStatusHint');
    const enableBtn = $('#pushEnableBtn');
    const testBtn = $('#pushTestBtn');
    const disableBtn = $('#pushDisableBtn');
    if (!badge || !hint || !enableBtn || !testBtn || !disableBtn) return;
    let server = { public_key: '', subscriptions: 0 };
    try { server = await api('/api/admin/push/key'); } catch (error) { /* ignore */ }
    pushState.publicKey = server.public_key || '';
    pushState.permission = ('Notification' in window) ? Notification.permission : 'unsupported';
    let sub = null;
    if (pushSupportedHere()) {
      try {
        const reg = await swReady();
        sub = await reg.pushManager.getSubscription();
      } catch (error) { sub = null; }
    }
    pushState.subscribed = Boolean(sub);
    enableBtn.hidden = true; testBtn.hidden = true; disableBtn.hidden = true;
    const devices = Number(server.subscriptions || 0);
    const devicesTxt = devices ? ` الأجهزة المفعّلة: ${devices}.` : '';
    if (!('Notification' in window) || !('serviceWorker' in navigator)) {
      badge.className = 'badge badge--unshared'; badge.textContent = 'غير مدعوم';
      hint.textContent = 'هذا المتصفح لا يدعم الإشعارات. استخدم Safari على iPhone مع «إضافة إلى الشاشة الرئيسية» أو Chrome على Android.';
      return;
    }
    if (isIosDevice() && !isStandaloneApp()) {
      badge.className = 'badge badge--unshared'; badge.textContent = 'ثبّت التطبيق أولاً';
      hint.textContent = 'على iPhone: افتح لوحة الإدارة في Safari ← زر المشاركة ← «إضافة إلى الشاشة الرئيسية»، ثم افتح التطبيق من الشاشة الرئيسية واضغط «تفعيل الإشعارات». (يتطلب iOS 16.4 أو أحدث)';
      return;
    }
    if (!pushSupportedHere()) {
      badge.className = 'badge badge--unshared'; badge.textContent = 'غير مدعوم';
      hint.textContent = 'متصفحك لا يدعم إشعارات الويب. استخدم التطبيق المثبّت على الشاشة الرئيسية (iPhone) أو Chrome (Android/كمبيوتر).';
      return;
    }
    if (pushState.permission === 'denied') {
      badge.className = 'badge badge--unshared'; badge.textContent = 'الإشعارات مرفوضة';
      hint.textContent = 'إشعارات هذا الموقع محظورة في إعدادات المتصفح أو الجهاز. اسمح بها من الإعدادات ثم أعد تحميل الصفحة.';
      return;
    }
    if (pushState.permission === 'granted' && sub) {
      badge.className = 'badge badge--shared'; badge.textContent = 'مفعّل على هذا الجهاز';
      hint.textContent = `ستصلك إشعارات الحجوزات الجديدة على هذا الجهاز حتى عندما يكون التطبيق مغلقاً.${devicesTxt}`;
      testBtn.hidden = false; disableBtn.hidden = false;
      return;
    }
    badge.className = 'badge badge--unshared'; badge.textContent = 'غير مفعّل';
    hint.textContent = `اضغط «تفعيل الإشعارات» للسماح لهذا الجهاز باستقبال إشعارات الحجوزات الجديدة.${devicesTxt}`;
    enableBtn.hidden = false;
  }

  async function enablePushNotifications() {
    const btn = $('#pushEnableBtn');
    if (btn) btn.disabled = true;
    try {
      if (!('Notification' in window)) throw new Error('هذا المتصفح لا يدعم الإشعارات.');
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        toast('لم يتم السماح بالإشعارات. يمكنك السماح بها من إعدادات المتصفح.', true);
        return;
      }
      const reg = await swReady();
      if (!pushState.publicKey) {
        const data = await api('/api/admin/push/key');
        pushState.publicKey = data.public_key || '';
      }
      if (!pushState.publicKey) throw new Error('مفتاح الإشعارات غير متوفر على الخادم.');
      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await Promise.race([
          reg.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: urlBase64ToUint8Array(pushState.publicKey),
          }),
          new Promise((_, reject) => setTimeout(
            () => reject(new Error('انتهت مهلة تفعيل الإشعارات. تحقق من الاتصال بالإنترنت وحاول مرة أخرى.')),
            15000,
          )),
        ]);
      }
      const json = sub.toJSON();
      await api('/api/admin/push/subscribe', { method: 'POST', body: { endpoint: json.endpoint, keys: json.keys } });
      toast('تم تفعيل الإشعارات على هذا الجهاز.');
    } catch (error) {
      toast((error && error.message) || 'تعذّر تفعيل الإشعارات.', true);
    } finally {
      if (btn) btn.disabled = false;
      await loadPushPanel().catch(() => {});
    }
  }

  async function disablePushNotifications() {
    try {
      const reg = await swReady();
      const sub = await reg.pushManager.getSubscription();
      if (sub) {
        const endpoint = sub.endpoint;
        try { await api('/api/admin/push/unsubscribe', { method: 'POST', body: { endpoint } }); } catch (error) { /* ignore */ }
        await sub.unsubscribe();
      }
      toast('تم إلغاء تفعيل الإشعارات على هذا الجهاز.');
    } catch (error) {
      toast('تعذّر إلغاء التفعيل. حاول مرة أخرى.', true);
    }
    await loadPushPanel().catch(() => {});
  }

  async function sendTestPush() {
    const btn = $('#pushTestBtn');
    if (btn) btn.disabled = true;
    try {
      const data = await api('/api/admin/push/test', { method: 'POST', body: {} });
      toast(`تم إرسال إشعار تجريبي إلى ${data.sent || 1} جهاز.`);
    } catch (error) {
      toast(error.message, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function loadTelegramPanel() {
    const data = await api('/api/admin/telegram/status');
    const badge = $('#tgStatusBadge');
    const hint = $('#tgStatusHint');
    if (!badge || !hint) return;
    const bot = '@' + (data.bot_username || 'Dentalawad_bot');
    const link = data.bot_link || 'https://t.me/Dentalawad_bot';
    if (data.configured && data.linked) {
      badge.className = 'badge badge--shared';
      badge.textContent = 'مفعّل';
      hint.innerHTML = `تُرسل طلبات الحجز الجديدة من الموقع تلقائياً إلى حساب Telegram المرتبط بالبوت <a href="${esc(link)}" target="_blank" rel="noopener" dir="ltr">${esc(bot)}</a>.`;
    } else if (data.configured) {
      badge.className = 'badge badge--unshared';
      badge.textContent = 'بانتظار الربط';
      hint.innerHTML = `أرسل كلمة <b>/start</b> إلى البوت <a href="${esc(link)}" target="_blank" rel="noopener" dir="ltr">${esc(bot)}</a> من حسابك في Telegram ثم حدّث الصفحة لربط حسابك واستقبال إشعارات الحجوزات.`;
    } else {
      badge.className = 'badge badge--unshared';
      badge.textContent = 'غير مفعّل';
      hint.textContent = `لتفعيل إشعارات الحجوزات عبر Telegram أضف متغير البيئة TELEGRAM_BOT_TOKEN في Coolify (واختيارياً TELEGRAM_ADMIN_CHAT_ID) ثم أعد النشر.`;
    }
  }

  async function loadWhatsAppPanel() {
    const data = await api('/api/admin/whatsapp/messages?limit=8');
    const badge = $('#waStatusBadge');
    const hint = $('#waStatusHint');
    const list = $('#waMessageList');
    if (!badge || !hint || !list) return;
    if (data.configured) {
      badge.className = 'badge badge--shared';
      badge.textContent = 'الرد التلقائي مفعّل';
      hint.textContent = `يرد النظام تلقائياً على رسائل المرضى الواردة عبر واتساب خلال نافذة 24 ساعة (Service Messages — أول 1000 رسالة شهرياً مجانية لكل رقم). رابط الـ Webhook: ${data.webhook_url}`;
    } else {
      badge.className = 'badge badge--unshared';
      badge.textContent = 'غير مفعّل';
      hint.textContent = `لتفعيل الرد التلقائي عبر WhatsApp Cloud API أضف متغيرات البيئة: WHATSAPP_ACCESS_TOKEN و WHATSAPP_PHONE_NUMBER_ID و WHATSAPP_APP_SECRET (و WHATSAPP_VERIFY_TOKEN) ثم أعد النشر. رابط الـ Webhook: ${data.webhook_url}`;
    }
    const messages = data.messages || [];
    list.innerHTML = messages.length ? messages.map(waMessageRow).join('') : emptyBox(
      'لا توجد رسائل واتساب بعد',
      data.configured ? 'ستظهر هنا رسائل المرضى الواردة والردود التلقائية.' : 'بعد ربط الـ Webhook في Meta ستظهر الرسائل الواردة هنا.'
    );
  }

  function waMessageRow(m) {
    const isOut = m.direction === 'out';
    const statusLabels = { sent: 'تم الإرسال', delivered: 'تم التسليم', read: 'تمت القراءة', failed: 'فشل الإرسال', received: 'واردة' };
    const statusText = isOut ? ` · ${statusLabels[m.status] || m.status || ''}` : '';
    const autoText = m.is_auto ? ' · رد تلقائي' : '';
    const name = m.profile_name || (isOut ? 'رد تلقائي' : 'مريض واتساب');
    return `<div class="wa-msg">
      <span class="wa-dir wa-dir--${isOut ? 'out' : 'in'}">${isOut ? 'صادر' : 'وارد'}</span>
      <div class="wa-msg__main">
        <div class="wa-msg__body">${nl2br(m.body || '')}</div>
        <div class="wa-msg__meta">
          <span>${esc(name)}</span>
          <span dir="ltr">${esc(m.display_phone || m.phone || '')}</span>
          <span>${esc(fmtDateTime(m.created_at))}${statusText ? esc(statusText) : ''}${autoText ? esc(autoText) : ''}</span>
        </div>
      </div>
    </div>`;
  }

  function emptyBox(title, text = '') {
    return `<div class="empty"><strong>${esc(title)}</strong>${text ? esc(text) : ''}</div>`;
  }

  function pageNumbers(current, total) {
    if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
    const picked = [...new Set([1, total, current - 1, current, current + 1])]
      .filter((n) => n >= 1 && n <= total)
      .sort((a, b) => a - b);
    const out = [];
    let prev = 0;
    picked.forEach((n) => {
      if (prev && n - prev > 1) out.push('…');
      out.push(n);
      prev = n;
    });
    return out;
  }

  function renderPagination(container, { page, pages, total, perPage, onPage }) {
    if (!container) return;
    const safePages = Math.max(1, Number(pages) || 1);
    const safePage = Math.min(Math.max(1, Number(page) || 1), safePages);
    const safeTotal = Number(total) || 0;
    if (safeTotal <= 0 || safePages <= 1) {
      container.hidden = true;
      container.innerHTML = '';
      return;
    }
    const size = Number(perPage) || PAGE_SIZE;
    const from = (safePage - 1) * size + 1;
    const to = Math.min(safeTotal, safePage * size);
    const nums = pageNumbers(safePage, safePages);
    container.hidden = false;
    container.innerHTML = `
      <div class="pagination__info">عرض ${from}–${to} من ${safeTotal}</div>
      <div class="pagination__controls" role="navigation" aria-label="التنقل بين الصفحات">
        <button type="button" class="page-btn" data-page="${safePage - 1}" ${safePage <= 1 ? 'disabled' : ''}>السابق</button>
        ${nums.map((n) => n === '…'
          ? '<span class="page-ellipsis" aria-hidden="true">…</span>'
          : `<button type="button" class="page-btn${n === safePage ? ' is-active' : ''}" data-page="${n}"${n === safePage ? ' aria-current="page"' : ''}>${n}</button>`).join('')}
        <button type="button" class="page-btn" data-page="${safePage + 1}" ${safePage >= safePages ? 'disabled' : ''}>التالي</button>
      </div>`;
    container.querySelectorAll('button.page-btn[data-page]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const next = Number(btn.dataset.page);
        if (!next || next === safePage || next < 1 || next > safePages) return;
        onPage(next);
      });
    });
  }

  function renderRecentPatients(container, patients) {
    if (!patients.length) { container.innerHTML = emptyBox('لا يوجد مرضى بعد', 'أضف أول مريض للبدء بملفه الطبي.'); return; }
    container.innerHTML = patients.map((p) => `
      <div class="mini-row">
        <div class="r-main"><strong>${esc(p.full_name)}</strong><small>${esc(p.code)} · ${esc(p.phone || '')}</small></div>
        <div class="mini-actions"><button type="button" class="act act--primary" data-action="view-patient" data-patient-id="${p.id}">فتح الملف</button></div>
      </div>`).join('');
  }

  /* ------------------------------------------------------------------ appointments rendering */
  function findAppointment(id) {
    const lists = [];
    if (state.dashboard) lists.push(state.dashboard.today_appointments || [], state.dashboard.upcoming || []);
    if (state.patientDetail) lists.push(state.patientDetail.appointments || []);
    if (state.appointments) lists.push(state.appointments);
    for (const list of lists) {
      const found = (list || []).find((a) => Number(a.id) === Number(id));
      if (found) return found;
    }
    return null;
  }

  function apptActions(a) {
    const id = a.id;
    const buttons = [];
    if (a.status === 'pending') buttons.push(`<button type="button" class="act act--primary" data-action="appt-status" data-id="${id}" data-status="confirmed">تأكيد الموعد</button>`);
    if (a.status === 'pending' || a.status === 'confirmed') buttons.push(`<button type="button" class="act" data-action="appt-status" data-id="${id}" data-status="completed">إكمال</button>`);
    if (a.status !== 'cancelled' && a.status !== 'completed') buttons.push(`<button type="button" class="act act--danger" data-action="appt-status" data-id="${id}" data-status="cancelled">إلغاء</button>`);
    buttons.push(`<button type="button" class="act" data-action="edit-appointment" data-id="${id}">تعديل</button>`);
    if (a.patient_id) {
      buttons.push(`<button type="button" class="act act--gold" data-action="report-from-appointment" data-id="${id}">تقرير طبي</button>`);
      buttons.push(`<button type="button" class="act" data-action="view-patient" data-patient-id="${a.patient_id}">ملف المريض</button>`);
    }
    buttons.push(`<button type="button" class="act act--danger" data-action="delete-appointment" data-id="${id}">حذف</button>`);
    return buttons.join('');
  }

  function apptCard(a) {
    const parts = parseDateParts(a.date);
    const day = parts ? String(parts.d).padStart(2, '0') : '—';
    const month = parts ? new Intl.DateTimeFormat(AR_LOCALE, { month: 'long' }).format(parts.date) : '';
    const st = STATUS[a.status] || { label: a.status || '—', cls: 'pending' };
    const phoneHref = `tel:${String(a.display_phone || a.phone || '').replace(/[^\d+]/g, '')}`;
    const sourceTag = a.source === 'website' ? '<span>عبر الموقع</span>' : '';
    return `
      <article class="appt-card" data-appt-id="${a.id}">
        <div class="appt-date" aria-hidden="true"><span class="day">${day}</span><span class="month">${esc(month)}</span></div>
        <div class="appt-main">
          <div class="appt-top">
            <div class="appt-name">${esc(a.display_name || a.patient_name)}</div>
            <span class="badge badge--${st.cls}">${esc(st.label)}</span>
          </div>
          <div class="appt-meta">
            <span>${esc(a.service)}</span>
            <span>${esc(fmtDate(a.date, { weekday: false }))}</span>
            <span>الوقت: ${esc(a.time)}</span>
            ${a.patient_code ? `<span>${esc(a.patient_code)}</span>` : ''}
            ${a.display_phone || a.phone ? `<span><svg class="icon"><use href="#i-phone"/></svg><a href="${esc(phoneHref)}" dir="ltr">${esc(a.display_phone || a.phone)}</a></span>` : ''}
            ${sourceTag}
          </div>
          ${a.notes ? `<div class="appt-notes">${nl2br(a.notes)}</div>` : ''}
          <div class="card-actions">${apptActions(a)}</div>
        </div>
      </article>`;
  }

  function renderApptList(container, list, { emptyTitle, emptyText } = {}) {
    if (!list || !list.length) { container.innerHTML = emptyBox(emptyTitle || 'لا توجد مواعيد', emptyText || ''); return; }
    container.innerHTML = list.map(apptCard).join('');
  }

  const APPT_FILTER_LABELS = {
    today: 'اليوم', upcoming: 'القادمة', pending: 'بانتظار التأكيد', confirmed: 'مؤكد',
    completed: 'مكتمل', cancelled: 'ملغي', all: 'الكل',
  };

  function setApptFilter(filter) {
    state.apptFilter = filter;
    state.pages.appointments = 1;
    $$('#apptFilters .chip').forEach((c) => c.classList.toggle('is-active', c.dataset.apptFilter === filter));
    loadAppointments().catch((e) => toast(e.message, true));
  }

  async function loadAppointments(page) {
    if (page) state.pages.appointments = page;
    const q = $('#apptSearch').value.trim();
    const params = new URLSearchParams({
      filter: state.apptFilter,
      page: String(state.pages.appointments || 1),
      per_page: String(PAGE_SIZE),
    });
    if (q) params.set('q', q);
    const data = await api('/api/admin/appointments?' + params.toString());
    state.appointments = data.appointments || [];
    state.pages.appointments = data.page || 1;
    const total = data.total ?? state.appointments.length;
    $('#apptCount').textContent = `${total} موعد — ${APPT_FILTER_LABELS[state.apptFilter] || ''}${q ? ` — نتائج البحث عن «${q}»` : ''}`;
    renderApptList($('#apptList'), state.appointments, {
      emptyTitle: q ? 'لا توجد نتائج مطابقة' : 'لا توجد مواعيد في هذه القائمة',
      emptyText: q ? 'جرّب البحث باسم آخر أو رقم هاتف مختلف.' : 'يمكنك إضافة موعد جديد في أي وقت.',
    });
    renderPagination($('#apptPagination'), {
      page: data.page || 1,
      pages: data.pages || 1,
      total,
      perPage: data.per_page || PAGE_SIZE,
      onPage: (next) => loadAppointments(next).catch((error) => toast(error.message, true)),
    });
  }

  async function changeAppointmentStatus(id, status) {
    try {
      await api(`/api/admin/appointments/${id}`, { method: 'PATCH', body: { status } });
      toast(status === 'confirmed' ? 'تم تأكيد الموعد.' : status === 'completed' ? 'تم وضع الموعد كمكتمل.' : 'تم تحديث حالة الموعد.');
      await afterDataChange();
    } catch (error) { toast(error.message, true); }
  }

  async function afterDataChange() {
    if (state.view === 'dashboard') await loadDashboard(); else await refreshCurrentView();
    if (state.patientDetail && $('#patientDetailModal').classList.contains('is-open')) {
      try { await openPatientDetail(state.patientDetail.patient.id, { keepOpen: true }); } catch (e) { /* ignore */ }
    }
  }

  /* ------------------------------------------------------------------ appointment modal */
  async function ensurePatients(force = false) {
    if (state.patientOptionsLoaded && !force) return state.patientOptions;
    let all = [];
    let page = 1;
    let pages = 1;
    do {
      const data = await api(`/api/admin/patients?per_page=100&page=${page}`);
      all = all.concat(data.patients || []);
      pages = Number(data.pages || 1);
      page += 1;
    } while (page <= pages && page <= 100);
    state.patientOptions = all;
    state.patientOptionsLoaded = true;
    return state.patientOptions;
  }

  function serviceOptions(selected) {
    const list = [...new Set([...SERVICES, selected].filter(Boolean))];
    return list.map((s) => `<option value="${esc(s)}"${s === selected ? ' selected' : ''}>${esc(s)}</option>`).join('');
  }

  function patientOptions(selectedId, includeNew = true) {
    const patients = state.patientOptions || [];
    let html = includeNew ? '<option value="">— مريض جديد —</option>' : '<option value="">— اختر المريض —</option>';
    html += patients.map((p) => {
      const sel = Number(selectedId) === Number(p.id) ? ' selected' : '';
      return `<option value="${p.id}"${sel}>${esc(p.full_name)} — ${esc(p.code)} — ${esc(p.phone || '')}</option>`;
    }).join('');
    return html;
  }

  function onApptPatientChange() {
    const selected = $('#apptPatientSelect').value;
    const newFields = $('#apptNewPatientFields');
    const hint = $('#apptPatientHint');
    newFields.hidden = Boolean(selected);
    if (selected) {
      const p = (state.patientOptions || []).find((x) => String(x.id) === String(selected));
      hint.hidden = !p;
      hint.textContent = p ? `سيتم إضافة الموعد إلى ملف ${p.full_name} (${p.code}).` : '';
    } else {
      hint.hidden = true;
    }
  }

  function setAppointmentTimeValue(value) {
    const select = $('#apptTime');
    const custom = $('#apptTimeCustom');
    if (!select || !custom) return;
    const val = String(value || '');
    const hasOption = val && Array.from(select.options).some((opt) => opt.value === val && opt.value !== '__custom__');
    if (val && !hasOption) {
      select.value = '__custom__';
      custom.value = val;
      custom.hidden = false;
      custom.required = true;
    } else {
      select.value = hasOption ? val : '';
      custom.value = '';
      custom.hidden = true;
      custom.required = false;
    }
  }

  async function openAppointmentModal({ appointment = null, patientId = null, name = '', phone = '' } = {}) {
    await ensurePatients(true).catch(() => {});
    const form = $('#appointmentForm'); form.reset();
    const isEdit = Boolean(appointment);
    $('#apptId').value = isEdit ? appointment.id : '';
    $('#apptModalTitle').textContent = isEdit ? `تعديل موعد — ${appointment.display_name || appointment.patient_name}` : 'موعد جديد';
    $('#apptPatientSection').hidden = isEdit;
    $('#apptService').innerHTML = serviceOptions(isEdit ? appointment.service : (SERVICES[0]));
    $('#apptStatus').value = isEdit ? appointment.status : 'confirmed';
    $('#apptDate').value = isEdit ? appointment.date : todayClinic();
    setAppointmentTimeValue(isEdit ? appointment.time : '');
    $('#apptNotes').value = isEdit ? (appointment.notes || '') : '';
    if (!isEdit) {
      $('#apptPatientSelect').innerHTML = patientOptions(patientId || '');
      if (patientId && !(state.patientOptions || []).some((p) => Number(p.id) === Number(patientId))) {
        const opt = document.createElement('option');
        opt.value = String(patientId); opt.textContent = `مريض #${patientId}`; opt.selected = true;
        $('#apptPatientSelect').append(opt);
      }
      $('#apptPatientName').value = name || '';
      $('#apptPhone').value = phone || '';
      onApptPatientChange();
    }
    $('#apptSaveBtn').textContent = isEdit ? 'حفظ التعديلات' : 'حفظ الموعد';
    openModal('appointmentModal');
    focusModalField(isEdit ? '#apptService' : ($('#apptPatientSelect').value ? '#apptService' : '#apptPatientName'));
  }

  async function submitAppointment(e) {
    e.preventDefault();
    const id = $('#apptId').value;
    const isEdit = Boolean(id);
    const btn = $('#apptSaveBtn');
    const timeChoice = $('#apptTime').value;
    const customTime = $('#apptTimeCustom').value.trim();
    const body = {
      service: $('#apptService').value,
      date: $('#apptDate').value,
      time: timeChoice === '__custom__' ? customTime : timeChoice,
      status: $('#apptStatus').value,
      notes: $('#apptNotes').value.trim(),
    };
    if (!body.date) { toast('يرجى اختيار تاريخ الموعد.', true); return; }
    if (timeChoice === '__custom__' && !customTime) { toast('يرجى كتابة وقت الموعد.', true); $('#apptTimeCustom').focus(); return; }
    if (!body.time) { toast('يرجى تحديد وقت الموعد.', true); return; }
    if (!isEdit) {
      const pid = $('#apptPatientSelect').value;
      if (pid) body.patient_id = Number(pid);
      else {
        body.patient_name = $('#apptPatientName').value.trim();
        body.phone = $('#apptPhone').value.trim();
        if (body.patient_name.length < 2) { toast('يرجى إدخال اسم المريض.', true); return; }
        if (!body.phone) { toast('يرجى إدخال رقم هاتف المريض.', true); return; }
      }
    }
    btn.disabled = true; const oldText = btn.textContent; btn.textContent = 'جارٍ الحفظ...';
    try {
      if (isEdit) await api(`/api/admin/appointments/${id}`, { method: 'PATCH', body });
      else {
        const data = await api('/api/admin/appointments', { method: 'POST', body });
        if (data.appointment) state.lastAppointment = data.appointment;
      }
      closeModal('appointmentModal');
      state.patientsLoaded = false;
      state.patientOptionsLoaded = false;
      if (!isEdit) state.pages.appointments = 1;
      toast(isEdit ? 'تم حفظ تعديلات الموعد.' : 'تمت إضافة الموعد بنجاح.');
      await afterDataChange();
      if (state.view === 'patients' && !isEdit) { /* keep patients view */ }
    } catch (error) { toast(error.message, true); }
    finally { btn.disabled = false; btn.textContent = oldText; }
  }

  /* ------------------------------------------------------------------ patients */
  function patientCard(p) {
    const initial = (p.full_name || '؟').trim().charAt(0);
    const phoneHref = `tel:${String(p.phone || '').replace(/[^\d+]/g, '')}`;
    const meta = [
      `<span>${esc(p.code || '')}</span>`,
      p.phone ? `<span><a href="${esc(phoneHref)}" dir="ltr">${esc(p.phone)}</a></span>` : '',
      p.last_visit ? `<span>آخر زيارة: ${esc(fmtDate(p.last_visit))}</span>` : '<span>لا زيارات سابقة</span>',
      `<span>${p.appointments_count || 0} موعد</span>`,
      `<span>${p.reports_count || 0} تقرير</span>`,
    ].filter(Boolean).join('');
    return `
      <article class="patient-card">
        <div class="avatar" aria-hidden="true">${esc(initial)}</div>
        <div class="patient-main">
          <div class="patient-name">${esc(p.full_name)}</div>
          <div class="patient-meta">${meta}</div>
          <div class="card-actions">
            <button type="button" class="act act--primary" data-action="view-patient" data-patient-id="${p.id}">عرض الملف</button>
            <button type="button" class="act act--gold" data-action="report-for-patient" data-patient-id="${p.id}">تقرير جديد</button>
            <button type="button" class="act" data-action="edit-patient" data-id="${p.id}">تعديل البيانات</button>
          </div>
        </div>
      </article>`;
  }

  async function loadPatients(page) {
    if (page) state.pages.patients = page;
    const q = $('#patientSearch').value.trim();
    const params = new URLSearchParams({
      page: String(state.pages.patients || 1),
      per_page: String(PAGE_SIZE),
    });
    if (q) params.set('q', q);
    const data = await api('/api/admin/patients?' + params.toString());
    state.patients = data.patients || [];
    state.pages.patients = data.page || 1;
    const total = data.total ?? state.patients.length;
    $('#patientCount').textContent = `${total} مريض${q ? ` — نتائج البحث عن «${q}»` : ''}`;
    const container = $('#patientList');
    if (!state.patients.length) {
      container.innerHTML = emptyBox(q ? 'لا توجد نتائج مطابقة' : 'لا يوجد مرضى بعد', q ? 'جرّب البحث باسم آخر أو رقم هاتف مختلف.' : 'ابدأ بإضافة أول مريض لإدارة ملفه ومواعيده وتقاريره.');
    } else {
      container.innerHTML = state.patients.map(patientCard).join('');
    }
    renderPagination($('#patientPagination'), {
      page: data.page || 1,
      pages: data.pages || 1,
      total,
      perPage: data.per_page || PAGE_SIZE,
      onPage: (next) => loadPatients(next).catch((error) => toast(error.message, true)),
    });
  }

  async function openPatientModal(patientId = null) {
    const form = $('#patientForm'); form.reset();
    $('#patId').value = '';
    $('#patientModalTitle').textContent = 'مريض جديد';
    if (patientId) {
      try {
        const data = await api(`/api/admin/patients/${patientId}`);
        const p = data.patient;
        $('#patId').value = p.id;
        $('#patientModalTitle').textContent = `تعديل بيانات — ${p.full_name}`;
        $('#patFullName').value = p.full_name || '';
        $('#patPhone').value = p.phone || '';
        $('#patGender').value = p.gender || '';
        $('#patBirthDate').value = p.birth_date || '';
        $('#patAddress').value = p.address || '';
        $('#patAllergies').value = p.allergies || '';
        $('#patMedicalNotes').value = p.medical_notes || '';
        $('#patDentalNotes').value = p.dental_notes || '';
      } catch (error) { toast(error.message, true); return; }
    }
    openModal('patientModal');
    focusModalField('#patFullName');
  }

  async function submitPatient(e) {
    e.preventDefault();
    const id = $('#patId').value;
    const body = {
      full_name: $('#patFullName').value.trim(),
      phone: $('#patPhone').value.trim(),
      gender: $('#patGender').value,
      birth_date: $('#patBirthDate').value,
      address: $('#patAddress').value.trim(),
      allergies: $('#patAllergies').value.trim(),
      medical_notes: $('#patMedicalNotes').value.trim(),
      dental_notes: $('#patDentalNotes').value.trim(),
    };
    if (body.full_name.length < 2) { toast('يرجى إدخال اسم المريض الكامل.', true); return; }
    if (!body.phone) { toast('يرجى إدخال رقم هاتف المريض.', true); return; }
    const btn = $('#patSaveBtn'); btn.disabled = true; const old = btn.textContent; btn.textContent = 'جارٍ الحفظ...';
    try {
      let data;
      if (id) data = await api(`/api/admin/patients/${id}`, { method: 'PATCH', body });
      else data = await api('/api/admin/patients', { method: 'POST', body });
      closeModal('patientModal');
      state.patientsLoaded = false;
      state.patientOptionsLoaded = false;
      if (!id) state.pages.patients = 1;
      toast(id ? 'تم حفظ بيانات المريض.' : 'تمت إضافة المريض بنجاح.');
      await afterDataChange();
      if (state.patientDetail && $('#patientDetailModal').classList.contains('is-open') && data.patient) {
        state.patientDetail.patient = { ...state.patientDetail.patient, ...data.patient };
        openPatientDetail(data.patient.id, { keepOpen: true }).catch(() => {});
      }
    } catch (error) { toast(error.message, true); }
    finally { btn.disabled = false; btn.textContent = old; }
  }

  async function openPatientDetail(patientId, { keepOpen = false } = {}) {
    const data = await api(`/api/admin/patients/${patientId}`);
    state.patientDetail = data;
    const p = data.patient;
    $('#detailTitle').textContent = `ملف المريض — ${p.full_name}`;
    const info = [
      ['رقم الملف', p.code || '—', false],
      ['رقم الهاتف', p.phone || '—', true],
      ['الجنس', p.gender === 'male' ? 'ذكر' : p.gender === 'female' ? 'أنثى' : '—', false],
      ['تاريخ الميلاد', p.birth_date ? fmtDate(p.birth_date) : '—', false],
      ['العنوان', p.address || '—', false],
      ['مسجل منذ', fmtDate((p.created_at || '').slice(0, 10)), false],
    ].map(([label, value, ltr]) => `<div class="info-item"><small>${esc(label)}</small><strong class="${ltr ? 'ltr' : ''}">${esc(value)}</strong></div>`).join('');

    const alerts = [];
    if (p.allergies) alerts.push(`<div class="medical-alert"><strong>تنبيه — الحساسية:</strong> ${esc(p.allergies)}</div>`);
    if (p.medical_notes) alerts.push(`<div class="medical-note"><strong>أمراض مزمنة / أدوية:</strong> ${nl2br(p.medical_notes)}</div>`);
    if (p.dental_notes) alerts.push(`<div class="medical-note"><strong>ملاحظات سنّية:</strong> ${nl2br(p.dental_notes)}</div>`);

    const appts = data.appointments || [];
    const apptHtml = appts.length ? appts.map((a) => {
      const st = STATUS[a.status] || { label: a.status, cls: 'pending' };
      return `<div class="mini-row">
        <div class="r-main"><strong>${esc(fmtDate(a.date))} — ${esc(a.time)}</strong><small>${esc(a.service)} · <span class="badge badge--${st.cls}">${esc(st.label)}</span></small></div>
        <div class="mini-actions">
          <button type="button" class="act" data-action="edit-appointment" data-id="${a.id}">تعديل</button>
          <button type="button" class="act act--gold" data-action="report-from-appointment" data-id="${a.id}">تقرير</button>
        </div>
      </div>`;
    }).join('') : emptyBox('لا توجد مواعيد لهذا المريض');

    const reports = data.reports || [];
    const repHtml = reports.length ? reports.map((r) => `
      <div class="mini-row">
        <div class="r-main"><strong>${esc(r.title || 'تقرير طبي')}</strong><small>${esc(fmtDate(r.visit_date))} ${r.share_active ? '· <span class="badge badge--shared">رابط مشاركة نشط</span>' : ''}</small></div>
        <div class="mini-actions">
          <button type="button" class="act" data-action="open-pdf" data-id="${r.id}">PDF</button>
          <button type="button" class="act act--primary" data-action="share-report" data-id="${r.id}">مشاركة</button>
          <button type="button" class="act" data-action="edit-report" data-id="${r.id}">تعديل</button>
        </div>
      </div>`).join('') : emptyBox('لا توجد تقارير لهذا المريض');

    const images = data.images || [];
    const photosHtml = images.length ? images.map((img) => `
      <button type="button" class="photo-thumb" data-action="view-image" data-id="${img.id}" data-patient-id="${p.id}" title="عرض الصورة">
        <img src="/api/admin/patients/${p.id}/images/${img.id}" alt="صورة المريض ${esc(img.original_name || '')}" loading="lazy" decoding="async">
      </button>`).join('') : '';

    $('#detailBody').innerHTML = `
      <div class="detail-head">
        <div class="avatar" aria-hidden="true">${esc((p.full_name || '؟').trim().charAt(0))}</div>
        <div>
          <h3>${esc(p.full_name)}</h3>
          <div class="meta">${esc(p.code || '')} ${p.phone ? '· ' + esc(p.phone) : ''}</div>
        </div>
      </div>
      <div class="detail-actions">
        <button type="button" class="act act--primary" data-action="edit-patient" data-id="${p.id}">تعديل البيانات</button>
        <button type="button" class="act act--gold" data-action="report-for-patient" data-patient-id="${p.id}">تقرير طبي جديد</button>
        <button type="button" class="act" data-action="new-appointment" data-patient-id="${p.id}">حجز موعد</button>
        ${p.phone ? `<a class="act" href="https://wa.me/${esc(waNumber(p.phone))}" target="_blank" rel="noopener">واتساب</a>` : ''}
        <button type="button" class="act act--danger" data-action="delete-patient" data-id="${p.id}">حذف الملف</button>
      </div>
      <div class="info-grid">${info}</div>
      ${alerts.join('')}
      <div class="detail-section">
        <h4>الصور والتصوير (${images.length})</h4>
        <div class="photo-actions">
          <button type="button" class="btn btn-soft btn-sm" data-action="capture-photo" data-patient-id="${p.id}"><svg class="icon"><use href="#i-camera"/></svg> تصوير بالكاميرا</button>
          <button type="button" class="btn btn-ghost btn-sm" data-action="upload-photo" data-patient-id="${p.id}"><svg class="icon"><use href="#i-image"/></svg> رفع من المعرض / الملفات</button>
        </div>
        ${images.length ? `<div class="photo-grid">${photosHtml}</div>` : '<div class="photo-empty">لا توجد صور محفوظة لهذا المريض. يمكنك التقاط صورة بالكاميرا أو رفع صور الأشعة والصور السريرية من المعرض.</div>'}
      </div>
      <div class="detail-section"><h4>المواعيد (${appts.length})</h4>${apptHtml}</div>
      <div class="detail-section"><h4>التقارير الطبية (${reports.length})</h4>${repHtml}</div>`;
    if (!keepOpen) openModal('patientDetailModal');
  }

  /* ------------------------------------------------------------------ patient photos */
  async function compressImageForUpload(file) {
    if (!file || !file.type || !file.type.startsWith('image/')) return file;
    return new Promise((resolve) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        try {
          const maxDim = 1600;
          const srcW = img.naturalWidth || 1;
          const srcH = img.naturalHeight || 1;
          const scale = Math.min(1, maxDim / Math.max(srcW, srcH));
          const w = Math.max(1, Math.round(srcW * scale));
          const h = Math.max(1, Math.round(srcH * scale));
          const canvas = document.createElement('canvas');
          canvas.width = w; canvas.height = h;
          const ctx = canvas.getContext('2d');
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, w, h);
          ctx.drawImage(img, 0, 0, w, h);
          canvas.toBlob((blob) => {
            URL.revokeObjectURL(url);
            if (blob && blob.size > 0) {
              const base = (file.name || 'photo').replace(/\.[^.]+$/, '') || 'photo';
              resolve(new File([blob], `${base}.jpg`, { type: 'image/jpeg' }));
            } else {
              resolve(file);
            }
          }, 'image/jpeg', 0.84);
        } catch (e) {
          URL.revokeObjectURL(url);
          resolve(file);
        }
      };
      img.onerror = () => { URL.revokeObjectURL(url); resolve(file); };
      img.src = url;
    });
  }

  function openPhotoPicker(patientId, mode) {
    state.photoTargetPatient = Number(patientId);
    const input = mode === 'camera' ? $('#photoCameraInput') : $('#photoGalleryInput');
    if (!input) return;
    input.value = '';
    input.click();
  }

  async function onPhotoInputChange(e) {
    const input = e.currentTarget;
    const files = Array.from(input.files || []);
    input.value = '';
    if (!files.length) return;
    const patientId = state.photoTargetPatient
      || (state.patientDetail && state.patientDetail.patient && state.patientDetail.patient.id);
    if (!patientId) { toast('افتح ملف المريض أولاً.', true); return; }
    await uploadPatientImages(patientId, files);
  }

  async function uploadPatientImages(patientId, files) {
    const pid = Number(patientId);
    if (!pid || !files || !files.length) return;
    let done = 0;
    let failed = 0;
    let lastError = '';
    toast(files.length > 1 ? `جارٍ رفع الصور... (0/${files.length})` : 'جارٍ رفع الصورة...');
    for (const original of files) {
      try {
        const prepared = await compressImageForUpload(original);
        const fd = new FormData();
        fd.append('file', prepared, prepared.name || 'photo.jpg');
        let res;
        try {
          res = await fetch(`/api/admin/patients/${pid}/images`, {
            method: 'POST',
            headers: { Accept: 'application/json', 'X-CSRF-Token': state.csrf },
            credentials: 'same-origin',
            body: fd,
          });
        } catch (netErr) {
          throw new Error('تعذّر الاتصال بالخادم أثناء رفع الصورة.');
        }
        let data = {};
        try { data = await res.json(); } catch (e) { data = {}; }
        if (res.status === 401) {
          showLogin(data.error || 'انتهت الجلسة. يرجى تسجيل الدخول مرة أخرى.');
          return;
        }
        if (!res.ok) throw new Error(data.error || 'تعذّر رفع الصورة.');
        done += 1;
        if (files.length > 1) toast(`جارٍ رفع الصور... (${done}/${files.length})`);
      } catch (error) {
        failed += 1;
        lastError = error.message || 'تعذّر رفع الصورة.';
      }
    }
    if (done && failed) toast(`تم رفع ${done} صورة، وتعذّر رفع ${failed}. ${lastError}`, true);
    else if (done) toast(done > 1 ? `تم رفع ${done} صور بنجاح.` : 'تم رفع الصورة بنجاح.');
    else if (failed) toast(lastError || 'تعذّر رفع الصورة.', true);
    if (done && state.patientDetail && Number(state.patientDetail.patient.id) === pid) {
      try { await openPatientDetail(pid, { keepOpen: true }); } catch (e) { /* ignore */ }
    }
  }

  function openPatientImage(patientId, imageId) {
    const data = state.patientDetail;
    if (!data || Number(data.patient.id) !== Number(patientId)) return;
    const img = (data.images || []).find((x) => Number(x.id) === Number(imageId));
    if (!img) return;
    state.lightbox = { patientId: Number(patientId), image: img };
    $('#imageModalTitle').textContent = `صورة المريض — ${data.patient.full_name}`;
    const imgEl = $('#imageModalImg');
    imgEl.src = `/api/admin/patients/${patientId}/images/${imageId}`;
    imgEl.alt = `صورة ${data.patient.full_name}`;
    const sizeText = img.size ? `${Math.max(1, Math.round(img.size / 1024))} كيلوبايت` : '';
    $('#imageModalMeta').textContent = [fmtDateTime(img.created_at), img.original_name || '', sizeText].filter(Boolean).join(' · ');
    const delBtn = $('#imageDeleteBtn');
    delBtn.dataset.id = String(imageId);
    delBtn.dataset.patientId = String(patientId);
    openModal('imageModal');
  }

  function deletePatientImage(patientId, imageId) {
    confirmDialog('هل تريد حذف هذه الصورة نهائياً؟ لا يمكن التراجع عن هذا الإجراء.', async () => {
      try {
        await api(`/api/admin/patients/${patientId}/images/${imageId}`, { method: 'DELETE' });
        closeModal('imageModal');
        state.lightbox = null;
        toast('تم حذف الصورة.');
        if (state.patientDetail && Number(state.patientDetail.patient.id) === Number(patientId)) {
          await openPatientDetail(patientId, { keepOpen: true });
        }
      } catch (error) { toast(error.message, true); }
    });
  }

  /* ------------------------------------------------------------------ reports */
  function reportCard(r) {
    const shared = Boolean(r.share_active);
    return `
      <article class="report-card">
        <div class="report-main">
          <div class="report-title">
            <span>${esc(r.title || 'تقرير طبي')}</span>
            <span class="badge badge--${shared ? 'shared' : 'unshared'}">${shared ? 'رابط المشاركة نشط' : 'لم تتم المشاركة'}</span>
          </div>
          <div class="report-meta">
            <span>${esc(r.full_name)}</span>
            ${r.patient_code ? `<span>${esc(r.patient_code)}</span>` : ''}
            <span>تاريخ الزيارة: ${esc(fmtDate(r.visit_date))}</span>
          </div>
          <div class="card-actions">
            <button type="button" class="act act--primary" data-action="open-pdf" data-id="${r.id}">عرض PDF</button>
            <button type="button" class="act act--gold" data-action="share-report" data-id="${r.id}">مشاركة</button>
            <button type="button" class="act" data-action="edit-report" data-id="${r.id}">تعديل</button>
            <button type="button" class="act act--danger" data-action="delete-report" data-id="${r.id}">حذف</button>
          </div>
        </div>
      </article>`;
  }

  async function loadReports(page) {
    if (page) state.pages.reports = page;
    const q = $('#reportSearch').value.trim();
    const params = new URLSearchParams({
      page: String(state.pages.reports || 1),
      per_page: String(PAGE_SIZE),
    });
    if (q) params.set('q', q);
    const data = await api('/api/admin/reports?' + params.toString());
    const reports = data.reports || [];
    state.pages.reports = data.page || 1;
    const total = data.total ?? reports.length;
    $('#reportCount').textContent = `${total} تقرير${q ? ` — نتائج البحث عن «${q}»` : ''}`;
    const container = $('#reportList');
    container.innerHTML = reports.length ? reports.map(reportCard).join('') : emptyBox(
      q ? 'لا توجد نتائج مطابقة' : 'لا توجد تقارير بعد',
      q ? 'جرّب البحث باسم مريض آخر أو تاريخ مختلف.' : 'أنشئ تقريراً طبياً واحفظه بصيغة PDF لمشاركته مع المريض.'
    );
    renderPagination($('#reportPagination'), {
      page: data.page || 1,
      pages: data.pages || 1,
      total,
      perPage: data.per_page || PAGE_SIZE,
      onPage: (next) => loadReports(next).catch((error) => toast(error.message, true)),
    });
  }

  /* ------------------------------------------------------------------ monthly reports */
  function fmtMonth(ym) {
    const m = /^(\d{4})-(\d{2})$/.exec(String(ym || ''));
    if (!m) return ym || '';
    try {
      return new Intl.DateTimeFormat(AR_LOCALE, { month: 'long', year: 'numeric' }).format(new Date(Number(m[1]), Number(m[2]) - 1, 1, 12, 0, 0));
    } catch (e) { return ym; }
  }

  function monthLabel(ym) {
    const m = /^(\d{4})-(\d{2})$/.exec(String(ym || ''));
    if (!m) return ym || '';
    const idx = Number(m[2]) - 1;
    if (idx < 0 || idx > 11) return ym;
    return `الشهر ${AR_MONTH_ORDINALS[idx]} — ${AR_MONTH_NAMES[idx]} ${m[1]}`;
  }

  function fmtMonthOrdinal(ym) {
    const m = /^(\d{4})-(\d{2})$/.exec(String(ym || ''));
    if (!m) return ym || '';
    const idx = Number(m[2]) - 1;
    if (idx < 0 || idx > 11) return ym;
    return `الشهر ${AR_MONTH_ORDINALS[idx]} (${AR_MONTH_NAMES[idx]} ${m[1]})`;
  }

  function populateMonthPicker(selected) {
    const picker = $('#monthlyMonthPicker');
    if (!picker) return;
    const current = todayClinic().slice(0, 7);
    const [cy, cm] = current.split('-').map(Number);
    const keys = [];
    for (let m = cm; m >= 1; m -= 1) keys.push(`${cy}-${String(m).padStart(2, '0')}`);
    for (let m = 12; m >= 1; m -= 1) keys.push(`${cy - 1}-${String(m).padStart(2, '0')}`);
    const value = selected || current;
    if (!keys.includes(value)) keys.push(value);
    picker.innerHTML = keys.map((ym) => `<option value="${ym}">${esc(monthLabel(ym))}</option>`).join('');
    picker.value = value;
  }

  function shiftMonth(delta) {
    const base = state.monthlyMonth || todayClinic().slice(0, 7);
    const parts = base.split('-').map(Number);
    const d = new Date(parts[0], parts[1] - 1 + delta, 1, 12, 0, 0);
    const next = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
    if (next > todayClinic().slice(0, 7)) return;
    state.monthlyMonth = next;
    state.pages.monthlyReports = 1;
    $('#monthlyReportSearch').value = '';
    loadMonthlyReports().catch((error) => toast(error.message, true));
  }

  async function loadMonthlyReports(page) {
    if (page) state.pages.monthlyReports = page;
    const current = todayClinic().slice(0, 7);
    if (!state.monthlyMonth) state.monthlyMonth = current;
    const q = $('#monthlyReportSearch').value.trim();
    const params = new URLSearchParams({
      month: state.monthlyMonth,
      page: String(state.pages.monthlyReports || 1),
      per_page: String(PAGE_SIZE),
    });
    if (q) params.set('q', q);
    const data = await api('/api/admin/monthly-reports?' + params.toString());
    state.monthlyMonth = data.month || state.monthlyMonth;
    state.pages.monthlyReports = data.reports_page || 1;
    const stats = data.stats || {};
    populateMonthPicker(state.monthlyMonth);
    $('#btnMonthNext').disabled = state.monthlyMonth >= current;
    $('#btnMonthToday').disabled = state.monthlyMonth === current;
    $('#monthlySubtitle').textContent = `ملخص ${fmtMonthOrdinal(state.monthlyMonth)} — المواعيد والتقارير الطبية والمرضى الجدد`;
    $('#mStatReports').textContent = stats.reports ?? 0;
    $('#mStatAppts').textContent = stats.appointments ?? 0;
    $('#mStatCompleted').textContent = stats.completed ?? 0;
    $('#mStatNewPatients').textContent = stats.new_patients ?? 0;

    const summaryRows = [
      ['مؤكد', stats.confirmed || 0, 'confirmed'],
      ['بانتظار التأكيد', stats.pending || 0, 'pending'],
      ['مكتمل', stats.completed || 0, 'completed'],
      ['ملغي', stats.cancelled || 0, 'cancelled'],
    ];
    $('#monthlySummary').innerHTML = summaryRows.map(([label, count, cls]) => `
      <div class="mini-row">
        <div class="r-main"><strong>${esc(label)}</strong></div>
        <span class="badge badge--${cls}">${Number(count)}</span>
      </div>`).join('');

    const services = data.services || [];
    $('#monthlyServices').innerHTML = services.length ? services.map((s) => `
      <div class="mini-row">
        <div class="r-main"><strong>${esc(s.service || '—')}</strong></div>
        <span class="badge badge--shared">${Number(s.count || 0)} موعد</span>
      </div>`).join('') : emptyBox('لا توجد مواعيد مسجلة', 'لم تُسجَّل مواعيد ضمن الشهر المختار.');

    const reports = data.reports || [];
    const reportsTotal = data.reports_total ?? reports.length;
    $('#monthlyReportCount').textContent = reportsTotal ? `${reportsTotal} ${q ? 'نتيجة' : 'تقرير'}` : (q ? 'لا نتائج' : '');
    $('#monthlyReportList').innerHTML = reports.length ? reports.map(reportCard).join('') : emptyBox(
      q ? 'لا توجد نتائج مطابقة' : 'لا توجد تقارير طبية في هذا الشهر',
      q ? 'جرّب البحث باسم مريض آخر أو رقم هاتف أو تشخيص مختلف.' : 'ستظهر هنا التقارير التي يكون تاريخ زيارتها ضمن الشهر المختار. جرّب شهراً آخر أو أنشئ تقريراً جديداً.'
    );
    renderPagination($('#monthlyReportPagination'), {
      page: data.reports_page || 1,
      pages: data.reports_pages || 1,
      total: reportsTotal,
      perPage: data.reports_per_page || PAGE_SIZE,
      onPage: (next) => loadMonthlyReports(next).catch((error) => toast(error.message, true)),
    });
  }

  async function fillReportAppointments(patientId, selectedId = '') {
    const sel = $('#repAppointmentSelect');
    sel.innerHTML = '<option value="">— بدون موعد محدد —</option>';
    if (!patientId) return;
    try {
      const data = await api(`/api/admin/patients/${patientId}`);
      (data.appointments || []).forEach((a) => {
        const opt = document.createElement('option');
        opt.value = String(a.id);
        opt.textContent = `${fmtDate(a.date)} — ${a.service} (${STATUS[a.status]?.label || a.status})`;
        if (String(a.id) === String(selectedId)) opt.selected = true;
        sel.append(opt);
      });
    } catch (e) { /* keep empty */ }
  }

  async function openReportModal({ reportId = null, patientId = null, appointmentId = null } = {}) {
    await ensurePatients(true).catch(() => {});
    fillCaseTemplateOptions();
    const form = $('#reportForm'); form.reset();
    $('#repCaseTemplate').value = '';
    const isEdit = Boolean(reportId);
    $('#repId').value = '';
    $('#reportModalTitle').textContent = isEdit ? 'تعديل التقرير الطبي' : 'تقرير طبي جديد';
    $('#repSaveBtn').textContent = isEdit ? 'حفظ التعديلات' : 'حفظ التقرير وإنشاء PDF';
    $('#repPatientSelect').innerHTML = patientOptions(null, false);
    $('#repPatientSelect').disabled = isEdit;
    $('#repAppointmentSelect').disabled = isEdit;
    $('#repTitle').value = 'تقرير طبي';
    $('#repVisitDate').value = todayClinic();
    if (isEdit) {
      try {
        const data = await api(`/api/admin/reports/${reportId}`);
        const r = data.report;
        $('#repId').value = r.id;
        $('#repPatientSelect').innerHTML = patientOptions(r.patient_id, false);
        if (!(state.patientOptions || []).some((p) => Number(p.id) === Number(r.patient_id))) {
          const o = document.createElement('option'); o.value = String(r.patient_id); o.textContent = r.full_name || `مريض #${r.patient_id}`; $('#repPatientSelect').append(o);
        }
        $('#repPatientSelect').value = String(r.patient_id);
        $('#repAppointmentSelect').innerHTML = '<option value="">— بدون موعد محدد —</option>';
        if (r.appointment_id) {
          const o = document.createElement('option'); o.value = String(r.appointment_id); o.textContent = `موعد #${r.appointment_id}`; o.selected = true; $('#repAppointmentSelect').append(o);
        }
        $('#repTitle').value = r.title || 'تقرير طبي';
        $('#repVisitDate').value = r.visit_date || todayClinic();
        $('#repComplaint').value = r.complaint || '';
        $('#repDiagnosis').value = r.diagnosis || '';
        $('#repTreatment').value = r.treatment || '';
        $('#repMedications').value = r.medications || '';
        $('#repFollowUp').value = r.follow_up || '';
        $('#repNotes').value = r.notes || '';
      } catch (error) { toast(error.message, true); return; }
    } else if (patientId) {
      $('#repPatientSelect').value = String(patientId);
      await fillReportAppointments(patientId, appointmentId || '');
    }
    openModal('reportModal');
    focusModalField(isEdit ? '#repTitle' : '#repPatientSelect');
  }

  function onCaseTemplateChange() {
    const sel = $('#repCaseTemplate');
    const idx = sel.value;
    if (idx === '') return;
    const tpl = CASE_TEMPLATES[Number(idx)];
    sel.value = '';
    if (!tpl) return;
    const fieldIds = ['repComplaint', 'repDiagnosis', 'repTreatment', 'repMedications', 'repFollowUp', 'repNotes'];
    const hasContent = fieldIds.some((id) => $('#' + id).value.trim());
    const apply = () => {
      $('#repTitle').value = tpl.title || 'تقرير طبي';
      $('#repComplaint').value = tpl.complaint || '';
      $('#repDiagnosis').value = tpl.diagnosis || '';
      $('#repTreatment').value = tpl.treatment || '';
      $('#repMedications').value = tpl.medications || '';
      $('#repFollowUp').value = tpl.follow_up || '';
      $('#repNotes').value = tpl.notes || '';
      toast('تمت تعبئة التقرير تلقائياً من الحالة المختارة. يمكنك تعديل النص قبل الحفظ.');
    };
    if (hasContent) confirmDialog('سيتم استبدال محتوى التقرير الحالي ببيانات الحالة المختارة. هل تريد المتابعة؟', apply);
    else apply();
  }

  function collectReportClinicalFields() {
    return {
      complaint: $('#repComplaint').value.trim(),
      diagnosis: $('#repDiagnosis').value.trim(),
      treatment: $('#repTreatment').value.trim(),
      medications: $('#repMedications').value.trim(),
      follow_up: $('#repFollowUp').value.trim(),
      notes: $('#repNotes').value.trim(),
    };
  }

  async function enhanceReportWithAI() {
    if (state.enhancing) return;
    const fields = collectReportClinicalFields();
    if (!Object.values(fields).some((v) => v)) {
      toast('اكتب الشكوى أو التشخيص أو العلاج أولاً، ثم اضغط «تحسين التقرير».', true);
      return;
    }
    const btn = $('#btnAiEnhance');
    const oldHtml = btn.innerHTML;
    state.enhancing = true;
    btn.disabled = true;
    btn.textContent = 'جارٍ التحسين...';
    try {
      const data = await api('/api/admin/ai/enhance', { method: 'POST', body: { fields } });
      const out = data.fields || {};
      const map = {
        complaint: '#repComplaint',
        diagnosis: '#repDiagnosis',
        treatment: '#repTreatment',
        medications: '#repMedications',
        follow_up: '#repFollowUp',
        notes: '#repNotes',
      };
      Object.entries(map).forEach(([key, sel]) => {
        if (typeof out[key] === 'string') $(sel).value = out[key];
      });
      toast('تم تحسين نص التقرير وتصحيح الأخطاء الإملائية. راجع التعديلات قبل الحفظ.');
    } catch (error) {
      toast(error.message, true);
    } finally {
      state.enhancing = false;
      btn.disabled = false;
      btn.innerHTML = oldHtml;
    }
  }

  async function submitReport(e) {
    e.preventDefault();
    const id = $('#repId').value;
    const isEdit = Boolean(id);
    const body = {
      patient_id: Number($('#repPatientSelect').value) || null,
      appointment_id: Number($('#repAppointmentSelect').value) || null,
      title: $('#repTitle').value.trim() || 'تقرير طبي',
      visit_date: $('#repVisitDate').value,
      complaint: $('#repComplaint').value.trim(),
      diagnosis: $('#repDiagnosis').value.trim(),
      treatment: $('#repTreatment').value.trim(),
      medications: $('#repMedications').value.trim(),
      follow_up: $('#repFollowUp').value.trim(),
      notes: $('#repNotes').value.trim(),
    };
    if (!body.patient_id) { toast('يرجى اختيار المريض.', true); return; }
    if (!body.visit_date) { toast('يرجى تحديد تاريخ الزيارة.', true); return; }
    if (!body.complaint && !body.diagnosis && !body.treatment && !body.medications && !body.follow_up && !body.notes) {
      toast('يرجى تعبئة قسم واحد على الأقل من التقرير.', true); return;
    }
    const btn = $('#repSaveBtn'); btn.disabled = true; const old = btn.textContent; btn.textContent = 'جارٍ الحفظ...';
    try {
      let saved;
      if (isEdit) {
        delete body.patient_id; delete body.appointment_id;
        const data = await api(`/api/admin/reports/${id}`, { method: 'PATCH', body });
        saved = data.report;
      } else {
        const data = await api('/api/admin/reports', { method: 'POST', body });
        saved = data.report;
      }
      closeModal('reportModal');
      toast(isEdit ? 'تم حفظ تعديلات التقرير.' : 'تم حفظ التقرير وإنشاء ملف PDF.');
      // Move to reports view (fresh list) and open sharing options for the saved report
      state.pages.reports = 1;
      state.pages.monthlyReports = 1;
      await switchView('reports', { focus: false });
      if (saved && saved.id) await openShareModal(saved.id);
    } catch (error) { toast(error.message, true); }
    finally { btn.disabled = false; btn.textContent = old; }
  }

  async function openPdf(reportId, download = false) {
    const url = `/api/admin/reports/${reportId}/pdf${download ? '?download=1' : ''}`;
    if (download) {
      const a = document.createElement('a'); a.href = url; a.download = ''; document.body.append(a); a.click(); a.remove();
      return;
    }
    window.open(url, '_blank', 'noopener');
  }

  async function openShareModal(reportId) {
    try {
      const [share, reportData] = await Promise.all([
        api(`/api/admin/reports/${reportId}/share`, { method: 'POST', body: {} }),
        api(`/api/admin/reports/${reportId}`),
      ]);
      state.share = { id: reportId, share: { ...share, id: share.id || reportId }, report: reportData.report };
      renderShareBody();
      openModal('shareModal');
    } catch (error) { toast(error.message, true); }
  }

  function renderShareBody() {
    const { share, report } = state.share || {};
    const body = $('#shareBody');
    if (!share || !report) return;
    const hasLink = Boolean(share.share_url);
    const patientName = report.full_name || 'المريض';
    const phone = report.patient_phone || report.phone || '';
    const wa = waNumber(phone);
    const message = `مرحباً ${patientName}،\nتجدون تقريركم الطبي من عيادة الدكتور عبدالله العوض على الرابط التالي:\n${share.share_url || ''}\n\nمع تحياتنا،\nعيادة الدكتور عبدالله العوض`;
    const waHref = `https://wa.me/${wa}?text=${encodeURIComponent(message)}`;
    $('#shareTitle').textContent = `مشاركة التقرير — ${patientName}`;
    body.innerHTML = `
      <div class="share-summary">
        <strong>${esc(report.title || 'تقرير طبي')}</strong>
        <span>${esc(patientName)}${report.code ? ' · ' + esc(report.code) : ''} · تاريخ الزيارة: ${esc(fmtDate(report.visit_date))}</span>
      </div>
      ${hasLink ? `
        <div class="share-link">
          <input type="text" id="shareUrlInput" readonly value="${esc(share.share_url)}" aria-label="رابط مشاركة التقرير">
          <button type="button" class="btn btn-ghost btn-sm" data-action="copy-share"><svg class="icon"><use href="#i-copy"/></svg> نسخ</button>
        </div>
        <p class="field-hint">رابط مؤقت لتحميل ملف PDF مباشرة دون الحاجة لتسجيل دخول. صالح حتى ${esc(fmtDateTime(share.expires_at))}.</p>
      ` : `<div class="empty empty--compact"><strong>رابط المشاركة غير مفعّل</strong>أنشئ رابطاً جديداً لمشاركة التقرير مع المريض.</div>`}
      <div class="share-grid">
        <a class="btn btn-ghost" href="/api/admin/reports/${share.id}/pdf" target="_blank" rel="noopener"><svg class="icon"><use href="#i-file"/></svg> عرض PDF</a>
        <button type="button" class="btn btn-ghost" data-action="download-share-pdf" data-id="${share.id}"><svg class="icon"><use href="#i-download"/></svg> تحميل PDF</button>
        ${hasLink ? `<a class="btn btn-wa" href="${esc(waHref)}" target="_blank" rel="noopener"><svg class="icon icon-fill"><use href="#i-wa"/></svg> مشاركة عبر واتساب</a>` : ''}
        ${hasLink ? `<button type="button" class="btn btn-ghost" data-action="native-share"><svg class="icon"><use href="#i-share"/></svg> مشاركة أخرى</button>` : ''}
        ${hasLink ? `<button type="button" class="btn btn-soft btn--full" data-action="copy-share"><svg class="icon"><use href="#i-copy"/></svg> نسخ رابط المشاركة</button>` : `<button type="button" class="btn btn-primary btn--full" data-action="regenerate-share"><svg class="icon"><use href="#i-share"/></svg> إنشاء رابط مشاركة</button>`}
      </div>
      <div class="share-actions-row">
        <button type="button" class="link-btn" data-action="edit-report" data-id="${share.id}">تعديل التقرير</button>
        <span>
          ${hasLink ? `<button type="button" class="link-btn" data-action="regenerate-share">تجديد الرابط</button> · <button type="button" class="link-btn link-btn--danger" data-action="revoke-share">إلغاء الرابط</button>` : ''}
        </span>
      </div>
      <p class="share-note">على الجوال يمكنك استخدام «مشاركة أخرى» لإرسال ملف PDF نفسه عبر واتساب أو أي تطبيق آخر. على الكمبيوتر يعمل زر واتساب عبر رابط التحميل، أو حمّل الملف وأرفقه في المحادثة.</p>`;
  }

  async function copyShareLink() {
    const url = state.share?.share?.share_url;
    if (!url) { toast('لا يوجد رابط مشاركة.', true); return; }
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(url); toast('تم نسخ رابط المشاركة.'); return; }
      const input = $('#shareUrlInput');
      if (input) { input.focus(); input.select(); document.execCommand('copy'); toast('تم نسخ رابط المشاركة.'); return; }
    } catch (e) { /* fallback below */ }
    toast('انسخ الرابط يدوياً من الحقل.', true);
  }

  async function nativeShare() {
    const share = state.share?.share; const report = state.share?.report;
    if (!share || !report) return;
    const title = `${report.title || 'تقرير طبي'} — ${report.full_name || ''}`;
    try {
      if (navigator.share) {
        try {
          const res = await fetch(`/api/admin/reports/${share.id}/pdf`, { credentials: 'same-origin' });
          if (res.ok) {
            const blob = await res.blob();
            const file = new File([blob], `report-${report.code || 'patient'}-${report.visit_date || ''}.pdf`, { type: 'application/pdf' });
            if (navigator.canShare && navigator.canShare({ files: [file] })) {
              await navigator.share({ files: [file], title, text: `تقرير ${report.full_name || 'المريض'} الطبي — عيادة الدكتور عبدالله العوض` });
              return;
            }
          }
        } catch (err) { if (err && err.name === 'AbortError') return; }
        if (share.share_url) {
          await navigator.share({ title, text: 'تقرير طبي من عيادة الدكتور عبدالله العوض', url: share.share_url });
          return;
        }
      }
      await copyShareLink();
    } catch (err) {
      if (err && err.name === 'AbortError') return;
      await copyShareLink();
    }
  }

  async function regenerateShare() {
    const share = state.share?.share; if (!share) return;
    confirmDialog('سيتم إنشاء رابط جديد وإلغاء عمل الرابط القديم. هل تريد المتابعة؟', async () => {
      try {
        const data = await api(`/api/admin/reports/${share.id}/share`, { method: 'POST', body: { regenerate: true } });
        state.share.share = { ...state.share.share, ...data };
        renderShareBody();
        toast('تم تجديد رابط المشاركة.');
        if (state.view === 'reports') loadReports().catch(() => {});
      } catch (error) { toast(error.message, true); }
    });
  }

  async function revokeShare() {
    const share = state.share?.share; if (!share) return;
    confirmDialog('سيتم إلغاء رابط المشاركة الحالي ولن يستطيع المريض فتح التقرير عبره. هل تريد المتابعة؟', async () => {
      try {
        await api(`/api/admin/reports/${share.id}/revoke-share`, { method: 'POST', body: {} });
        state.share.share = { ...state.share.share, share_url: '', token: '', expires_at: null };
        renderShareBody();
        toast('تم إلغاء رابط المشاركة.');
        if (state.view === 'reports') loadReports().catch(() => {});
      } catch (error) { toast(error.message, true); }
    });
  }

  /* ------------------------------------------------------------------ action dispatcher */
  async function handleAction(el) {
    const action = el.dataset.action;
    const id = el.dataset.id ? Number(el.dataset.id) : null;
    const patientId = el.dataset.patientId ? Number(el.dataset.patientId) : null;
    try {
      switch (action) {
        case 'new-appointment':
          await openAppointmentModal({ patientId });
          break;
        case 'new-patient':
          await openPatientModal(null);
          break;
        case 'new-report':
          await openReportModal({});
          break;
        case 'appt-status': {
          const status = el.dataset.status;
          if (status === 'cancelled') {
            confirmDialog('هل تريد إلغاء هذا الموعد؟', () => changeAppointmentStatus(id, 'cancelled'));
          } else await changeAppointmentStatus(id, status);
          break;
        }
        case 'edit-appointment': {
          const appt = findAppointment(id);
          if (!appt) { toast('لم يتم العثور على الموعد. حدّث الصفحة وحاول مرة أخرى.', true); break; }
          if ($('#patientDetailModal').classList.contains('is-open')) closeModal('patientDetailModal');
          await openAppointmentModal({ appointment: appt });
          break;
        }
        case 'view-patient':
          await openPatientDetail(patientId);
          break;
        case 'capture-photo':
          openPhotoPicker(patientId, 'camera');
          break;
        case 'upload-photo':
          openPhotoPicker(patientId, 'gallery');
          break;
        case 'view-image':
          openPatientImage(patientId, id);
          break;
        case 'delete-image': {
          const lb = state.lightbox;
          const pid = lb ? lb.patientId : patientId;
          const iid = lb ? lb.image.id : id;
          if (pid && iid) deletePatientImage(pid, iid);
          break;
        }
        case 'edit-patient':
          if ($('#patientDetailModal').classList.contains('is-open')) closeModal('patientDetailModal');
          await openPatientModal(id);
          break;
        case 'report-from-appointment': {
          const appt = findAppointment(id);
          if (!appt) { toast('لم يتم العثور على الموعد.', true); break; }
          if ($('#patientDetailModal').classList.contains('is-open')) closeModal('patientDetailModal');
          await openReportModal({ patientId: appt.patient_id, appointmentId: appt.id });
          break;
        }
        case 'report-for-patient':
          if ($('#patientDetailModal').classList.contains('is-open')) closeModal('patientDetailModal');
          await openReportModal({ patientId });
          break;
        case 'edit-report':
          closeModal('shareModal');
          await openReportModal({ reportId: id });
          break;
        case 'share-report':
          await openShareModal(id);
          break;
        case 'open-pdf':
          await openPdf(id, false);
          break;
        case 'download-share-pdf':
          await openPdf(id, true);
          break;
        case 'delete-report':
          confirmDialog('هل تريد حذف هذا التقرير نهائياً؟ لا يمكن التراجع عن هذا الإجراء.', async () => {
            try {
              await api(`/api/admin/reports/${id}`, { method: 'DELETE' });
              toast('تم حذف التقرير.');
              await afterDataChange();
            } catch (error) { toast(error.message, true); }
          });
          break;
        case 'delete-appointment':
          confirmDialog('هل تريد حذف هذا الموعد نهائياً؟ لن يتأثر ملف المريض.', async () => {
            try {
              await api(`/api/admin/appointments/${id}`, { method: 'DELETE' });
              closeModal('patientDetailModal');
              toast('تم حذف الموعد.');
              await afterDataChange();
            } catch (error) { toast(error.message, true); }
          });
          break;
        case 'delete-patient':
          confirmDialog('سيتم حذف ملف المريض وجميع مواعيده وتقاريره نهائياً، وستتوقف روابط مشاركة تقاريره. هل تريد المتابعة؟', async () => {
            try {
              await api(`/api/admin/patients/${id}`, { method: 'DELETE' });
              closeModal('patientDetailModal');
              state.patientsLoaded = false;
              state.patientOptionsLoaded = false;
              toast('تم حذف ملف المريض.');
              await afterDataChange();
            } catch (error) { toast(error.message, true); }
          });
          break;
        case 'copy-share':
          await copyShareLink();
          break;
        case 'native-share':
          await nativeShare();
          break;
        case 'regenerate-share':
          await regenerateShare();
          break;
        case 'revoke-share':
          await revokeShare();
          break;
        default:
          break;
      }
    } catch (error) {
      toast(error.message, true);
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
