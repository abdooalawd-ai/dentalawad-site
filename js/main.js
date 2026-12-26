/* ==========================================================================
   عيادة الدكتور عبدالله العوض — التفاعلات + الحجز أونلاين (عربي / English)
   Vanilla JS بدون أي مكتبات خارجية.
   ========================================================================== */
(() => {
  'use strict';

  /* ------------------------------------------------------------------------
     إعدادات العيادة — عدّل هذه القيم عند الحاجة فقط
     ------------------------------------------------------------------------ */
  const CLINIC = {
    name: 'عيادة الدكتور عبدالله العوض',
    phoneDisplay: '+963 932 480 595',
    phoneTel: '+963932480595',
    whatsapp: '963932480595', // بصيغة دولية بدون + أو أصفار (للاستفسارات فقط)
    // اختياري: رابط Webhook لاستقبال نسخة من الطلبات (Google Apps Script / Formspree / Make...)
    // اتركه فارغاً إذا كنت تعتمد على نظام الحجز وإشعارات Telegram.
    webhookUrl: '',
    bookingWindowDays: 60,
    storageKey: 'dr_alawad_bookings_v1',
  };

  /* ------------------------------------------------------------------------
     ترجمة نصوص JavaScript الديناميكية حسب لغة الصفحة (<html lang="ar|en">)
     ------------------------------------------------------------------------ */
  const IS_EN = (document.documentElement.lang || 'ar').toLowerCase().startsWith('en');

  const I18N = IS_EN
    ? {
        dateLocale: 'en-US',
        datePreview: 'Requested date: ',
        errors: {
          service: 'Please choose a service first.',
          dateRequired: 'Please choose a date.',
          datePast: 'The date cannot be in the past.',
          dateMax: (days) => `Bookings can be made up to ${days} days ahead.`,
          slot: 'Please choose a preferred time.',
          name: 'Please enter your full name.',
          phone: 'Enter a valid phone number with its country code.',
          consent: 'Please agree to send your details to the clinic.',
          submit: "Couldn't send your request. Please try again or call us on \u2066+963 932 480 595\u2069.",
        },
        sendingLabel: 'Sending…',
        plainTitle: "Appointment request — Dr. Abdullah Al-Awad's Clinic",
        labels: {
          ref: 'Request ID',
          name: 'Name',
          phone: 'Phone',
          service: 'Service',
          date: 'Requested date',
          slot: 'Preferred time',
          notes: 'Notes',
        },
        copiedBtn: '<svg class="icon" aria-hidden="true"><use href="#i-check"/></svg> Details copied',
        toastCopied: 'Request details copied',
        toastCopyFail: "Couldn't copy automatically. Please select and copy the text manually.",
        copyCoordsLabel: 'Copy coordinates',
        copiedCoordsLabel: 'Coordinates copied',
        toastCoordsCopied: 'Coordinates copied',
        toastCoordsCopyFail: "Couldn't copy automatically. Please copy the coordinates manually.",
      }
    : {
        dateLocale: 'ar-SY-u-nu-latn-ca-gregory',
        datePreview: 'الموعد المطلوب: ',
        errors: {
          service: 'اختر الخدمة أولاً.',
          dateRequired: 'اختر التاريخ.',
          datePast: 'لا يمكن اختيار تاريخ سابق.',
          dateMax: (days) => `الحجز متاح حتى ${days} يوماً من اليوم.`,
          slot: 'اختر الفترة المناسبة.',
          name: 'اكتب اسمك الكامل.',
          phone: 'اكتب رقم هاتف صحيح مع رمز الدولة.',
          consent: 'الموافقة مطلوبة لإرسال طلب الحجز.',
          submit: 'تعذر إرسال طلب الحجز. يرجى المحاولة مرة أخرى أو الاتصال بنا على \u2066+963 932 480 595\u2069.',
        },
        sendingLabel: 'جارٍ الإرسال…',
        plainTitle: 'طلب حجز موعد — عيادة الدكتور عبدالله العوض',
        labels: {
          ref: 'رقم الطلب',
          name: 'الاسم',
          phone: 'الهاتف',
          service: 'الخدمة',
          date: 'التاريخ المطلوب',
          slot: 'الفترة المفضلة',
          notes: 'ملاحظات',
        },
        copiedBtn: '<svg class="icon" aria-hidden="true"><use href="#i-check"/></svg> تم نسخ التفاصيل',
        toastCopied: 'تم نسخ تفاصيل الطلب',
        toastCopyFail: 'لم نتمكن من النسخ التلقائي. حدد النص وانسخه يدوياً.',
        copyCoordsLabel: 'نسخ الإحداثيات',
        copiedCoordsLabel: 'تم نسخ الإحداثيات',
        toastCoordsCopied: 'تم نسخ الإحداثيات',
        toastCoordsCopyFail: 'لم نتمكن من النسخ التلقائي. انسخ الإحداثيات يدوياً.',
      };

  const NAV_LABELS = IS_EN
    ? { open: 'Open menu', close: 'Close menu' }
    : { open: 'فتح القائمة', close: 'إغلاق القائمة' };

  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const scrollBehavior = () => (prefersReducedMotion ? 'auto' : 'smooth');
  const $ = (selector, context = document) => context.querySelector(selector);
  const $$ = (selector, context = document) => Array.from(context.querySelectorAll(selector));

  /* ======================================================================
     1) Year + scroll effects (header, progress bar, active nav, mobile bar)
     ====================================================================== */
  const yearEl = $('#year');
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  const header = $('#siteHeader');
  const scrollProgress = $('#scrollProgress');
  const mobileBar = $('#mobileBar');
  const bookingSection = $('#booking');
  const navLinks = $$('.nav__link');
  const trackedSections = ['home', 'services', 'about', 'journey', 'booking', 'faq', 'contact']
    .map((id) => document.getElementById(id))
    .filter(Boolean);

  let scrollTicking = false;

  function updateOnScroll() {
    const y = window.scrollY || window.pageYOffset || 0;

    if (header) header.classList.toggle('is-scrolled', y > 8);

    if (scrollProgress) {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const progress = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;
      scrollProgress.style.transform = `scaleX(${progress})`;
    }

    if (mobileBar) {
      let visible = y > 420;
      // إخفاء الشريط السفلي أثناء التواجد في قسم الحجز حتى لا يغطي النموذج وأزراره
      if (visible && bookingSection) {
        const rect = bookingSection.getBoundingClientRect();
        if (rect.top < window.innerHeight - 100 && rect.bottom > 160) visible = false;
      }
      mobileBar.classList.toggle('is-visible', visible);
      mobileBar.inert = !visible;
      document.body.classList.toggle('has-mobile-bar', visible);
    }

    // Active nav link (sections without a nav item — journey/booking — keep all links inactive)
    let activeId = trackedSections.length ? trackedSections[0].id : '';
    const offset = (header ? header.offsetHeight : 72) + 150;
    trackedSections.forEach((section) => {
      if (section.getBoundingClientRect().top <= offset) activeId = section.id;
    });
    const doc = document.documentElement;
    if (window.innerHeight + y >= doc.scrollHeight - 6) activeId = 'contact';
    navLinks.forEach((link) => {
      link.classList.toggle('is-active', link.dataset.nav === activeId);
    });

    scrollTicking = false;
  }

  function onScroll() {
    if (!scrollTicking) {
      scrollTicking = true;
      window.requestAnimationFrame(updateOnScroll);
    }
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll, { passive: true });

  /* ======================================================================
     2) Mobile navigation
     ====================================================================== */
  const navToggle = $('#navToggle');
  const mobileNav = $('#mobileNav');
  const navBackdrop = $('#navBackdrop');
  const desktopMedia = window.matchMedia('(min-width: 1041px)');
  let navOpen = false;
  let navFocusTimer = 0;

  function setNav(open, { returnFocus = false } = {}) {
    if (!navToggle || !mobileNav || !navBackdrop) return;
    navOpen = Boolean(open);
    window.clearTimeout(navFocusTimer);

    navToggle.setAttribute('aria-expanded', String(navOpen));
    navToggle.setAttribute('aria-label', navOpen ? NAV_LABELS.close : NAV_LABELS.open);
    mobileNav.classList.toggle('is-open', navOpen);
    navBackdrop.classList.toggle('is-open', navOpen);
    document.body.classList.toggle('nav-open', navOpen);

    if (navOpen) {
      navFocusTimer = window.setTimeout(() => {
        if (navOpen) {
          const firstLink = $('.mobile-nav__link', mobileNav);
          if (firstLink) firstLink.focus({ preventScroll: true });
        }
      }, prefersReducedMotion ? 0 : 280);
    } else if (returnFocus) {
      navToggle.focus({ preventScroll: true });
    }
  }

  if (navToggle && mobileNav && navBackdrop) {
    navToggle.addEventListener('click', () => setNav(!navOpen));
    navBackdrop.addEventListener('click', () => setNav(false, { returnFocus: true }));
    $$('a', mobileNav).forEach((link) => {
      link.addEventListener('click', () => setNav(false));
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && navOpen) setNav(false, { returnFocus: true });
    });
    const onDesktopChange = (event) => {
      if (event.matches && navOpen) setNav(false);
    };
    if (typeof desktopMedia.addEventListener === 'function') {
      desktopMedia.addEventListener('change', onDesktopChange);
    } else if (typeof desktopMedia.addListener === 'function') {
      desktopMedia.addListener(onDesktopChange);
    }
  }

  /* ======================================================================
     3) Reveal on scroll
     ====================================================================== */
  const revealElements = $$('[data-reveal]');
  if ('IntersectionObserver' in window && !prefersReducedMotion) {
    document.documentElement.classList.add('reveal-ready');
    const revealObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -6% 0px' }
    );
    revealElements.forEach((el) => revealObserver.observe(el));
  } else {
    revealElements.forEach((el) => el.classList.add('is-visible'));
  }

  /* ======================================================================
     4) FAQ: keep a single item open in older browsers too
     ====================================================================== */
  const faqItems = $$('.faq-item');
  faqItems.forEach((item) => {
    item.addEventListener('toggle', () => {
      if (item.open) {
        faqItems.forEach((other) => {
          if (other !== item && other.open) other.open = false;
        });
      }
    });
  });

  /* ======================================================================
     5) Toast + privacy dialog
     ====================================================================== */
  const toastEl = $('#toast');
  let toastTimer = 0;
  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add('is-visible');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toastEl.classList.remove('is-visible'), 2800);
  }

  const privacyDialog = $('#privacyDialog');
  function openPrivacy() {
    if (!privacyDialog) return;
    if (typeof privacyDialog.showModal === 'function') {
      if (!privacyDialog.open) privacyDialog.showModal();
    } else {
      privacyDialog.setAttribute('open', '');
    }
    document.body.classList.add('modal-open');
  }
  function closePrivacy() {
    if (!privacyDialog) return;
    if (typeof privacyDialog.close === 'function' && privacyDialog.open) {
      privacyDialog.close();
    } else {
      privacyDialog.removeAttribute('open');
    }
    document.body.classList.remove('modal-open');
  }
  if (privacyDialog) {
    $$('[data-open-privacy]').forEach((btn) => {
      btn.addEventListener('click', (event) => {
        event.preventDefault();
        openPrivacy();
      });
    });
    const closeBtn = $('[data-close-dialog]', privacyDialog);
    if (closeBtn) closeBtn.addEventListener('click', closePrivacy);
    privacyDialog.addEventListener('click', (event) => {
      if (event.target === privacyDialog) closePrivacy();
    });
    privacyDialog.addEventListener('close', () => document.body.classList.remove('modal-open'));
    privacyDialog.addEventListener('cancel', () => document.body.classList.remove('modal-open'));
  }

  /* ======================================================================
     6) Online booking
     ====================================================================== */
  const form = $('#bookingForm');
  const bookingCard = $('#bookingCard');
  const successPanel = $('#bookingSuccess');
  if (!form || !bookingCard || !successPanel) return;

  const successSummary = $('#successSummary');
  const copyBtn = $('#copyBooking');
  const newBookingBtn = $('#newBooking');
  const submitBtn = $('.btn--submit', form);
  const submitLabel = submitBtn ? $('.btn__label', submitBtn) : null;
  const submitDefaultLabel = submitLabel ? submitLabel.textContent : '';
  const submitError = $('#bookingSubmitError');
  const dateInput = $('#bookingDate');
  const datePreview = $('#datePreview');
  const nameInput = $('#bookingName');
  const phoneInput = $('#bookingPhone');
  const notesInput = $('#bookingNotes');
  const consentInput = $('#bookingConsent');
  const formSteps = $$('.form-step', form);
  const stepIndicators = $$('.booking-steps__item', form);
  const copyBtnDefaultHTML = copyBtn ? copyBtn.innerHTML : '';
  const copyResetTimers = { current: 0 };

  const state = { step: 1, lastBooking: null, sending: false };

  /* ---------- Dates ---------- */
  const pad2 = (value) => String(value).padStart(2, '0');
  const startOfDay = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const toISODate = (date) => `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
  const parseISODate = (value) => {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
    if (!match) return null;
    const year = Number(match[1]);
    const month = Number(match[2]) - 1;
    const day = Number(match[3]);
    const date = new Date(year, month, day);
    if (date.getFullYear() !== year || date.getMonth() !== month || date.getDate() !== day) return null;
    return date;
  };

  let dateFormatter;
  try {
    dateFormatter = new Intl.DateTimeFormat(I18N.dateLocale, {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  } catch (error) {
    dateFormatter = new Intl.DateTimeFormat(IS_EN ? 'en-US' : 'ar', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
  }

  const today = startOfDay(new Date());
  const maxDate = new Date(today);
  maxDate.setDate(maxDate.getDate() + CLINIC.bookingWindowDays);
  dateInput.min = toISODate(today);
  dateInput.max = toISODate(maxDate);

  /* ---------- Field helpers ---------- */
  const controlsByName = {
    date: dateInput,
    name: nameInput,
    phone: phoneInput,
    consent: consentInput,
  };

  function setError(name, message) {
    const errorEl = $(`[data-error-for="${name}"]`, form);
    if (!errorEl) return;
    const wrapper = errorEl.closest('[data-field]') || errorEl.closest('.form-step');
    const control = controlsByName[name];

    if (message) {
      errorEl.textContent = message;
      errorEl.hidden = false;
      if (wrapper) wrapper.classList.add('is-invalid');
      if (control) control.setAttribute('aria-invalid', 'true');
    } else {
      errorEl.hidden = true;
      errorEl.textContent = '';
      if (wrapper) wrapper.classList.remove('is-invalid');
      if (control) control.removeAttribute('aria-invalid');
    }
  }

  const clearError = (name) => setError(name, '');

  function getSelectedService() {
    const input = $('input[name="service"]:checked', form);
    if (!input) return null;
    return { value: input.value, label: input.dataset.label || input.value };
  }

  function getSelectedSlot() {
    const input = $('input[name="slot"]:checked', form);
    if (!input) return null;
    return {
      value: input.value,
      period: input.dataset.period || '',
      time: input.dataset.time || '',
    };
  }

  /**
   * يقبل الأرقام الدولية مع رمز الدولة (مثل +90 5XX XXX XX XX أو 00971...)
   * ويقبل أيضاً الصيغ المحلية السورية (09XXXXXXXX أو 932480595).
   * يُعيد رقماً دولياً بدون + أو null إذا كان الرقم غير صالح.
   */
  function normalizePhone(raw) {
    const value = String(raw || '').trim();
    if (!value) return null;

    let digits = value.replace(/\D/g, '');
    if (!digits) return null;

    const hasPlus = value.startsWith('+');
    const hasDoubleZero = value.startsWith('00');

    // رقم دولي صريح: +963... أو +90... أو 00963...
    if (hasPlus || hasDoubleZero) {
      if (hasDoubleZero) digits = digits.slice(2);
      // E.164: من 8 إلى 15 رقماً، ولا يبدأ رمز الدولة بصفر
      if (digits.length < 8 || digits.length > 15 || digits.startsWith('0')) return null;
      return digits;
    }

    // رقم سوري مكتوب برمز الدولة بدون +
    if (digits.startsWith('963')) {
      if (digits.length < 11 || digits.length > 13) return null;
      return digits;
    }

    // صيغة محلية سورية: 09XXXXXXXX أو 011XXXXXXX
    if (digits.startsWith('0')) {
      const local = digits.replace(/^0+/, '');
      if (local.length < 8 || local.length > 10) return null;
      return `963${local}`;
    }

    // رقم موبايل سوري بدون صفر البداية (932480595)
    if (/^9\d{8}$/.test(digits)) return `963${digits}`;

    // رقم دولي بدون + (مثل 905321234567) — نقبله إذا كان بطول E.164
    if (digits.length >= 10 && digits.length <= 15) return digits;

    return null;
  }

  function formatIntlPhone(intlDigits) {
    if (intlDigits.startsWith('963')) {
      const local = intlDigits.slice(3);
      if (local.length === 9) {
        return `+963 ${local.slice(0, 3)} ${local.slice(3, 6)} ${local.slice(6)}`;
      }
      return `+963 ${local}`;
    }
    return `+${intlDigits}`;
  }

  /* ---------- Validation ---------- */
  function validateStep(step) {
    if (step === 1) {
      if (!getSelectedService()) {
        setError('service', I18N.errors.service);
        return false;
      }
      clearError('service');
      return true;
    }

    if (step === 2) {
      let valid = true;
      const date = parseISODate(dateInput.value);

      if (!dateInput.value || !date) {
        setError('date', I18N.errors.dateRequired);
        valid = false;
      } else if (date < today) {
        setError('date', I18N.errors.datePast);
        valid = false;
      } else if (date > maxDate) {
        setError('date', I18N.errors.dateMax(CLINIC.bookingWindowDays));
        valid = false;
      } else {
        clearError('date');
      }

      if (!getSelectedSlot()) {
        setError('slot', I18N.errors.slot);
        valid = false;
      } else {
        clearError('slot');
      }
      return valid;
    }

    if (step === 3) {
      let valid = true;

      if (nameInput.value.trim().length < 2) {
        setError('name', I18N.errors.name);
        valid = false;
      } else {
        clearError('name');
      }

      if (!normalizePhone(phoneInput.value)) {
        setError('phone', I18N.errors.phone);
        valid = false;
      } else {
        clearError('phone');
      }

      if (!consentInput.checked) {
        setError('consent', I18N.errors.consent);
        valid = false;
      } else {
        clearError('consent');
      }
      return valid;
    }

    return true;
  }

  function focusFirstError(step) {
    if (step === 1) {
      const firstService = $('input[name="service"]', form);
      if (firstService) firstService.focus();
      return;
    }
    if (step === 2) {
      if (dateInput.getAttribute('aria-invalid') === 'true') {
        dateInput.focus();
        return;
      }
      const firstSlot = $('input[name="slot"]', form);
      if (firstSlot) firstSlot.focus();
      return;
    }
    if (step === 3) {
      if (nameInput.getAttribute('aria-invalid') === 'true') {
        nameInput.focus();
      } else if (phoneInput.getAttribute('aria-invalid') === 'true') {
        phoneInput.focus();
      } else {
        consentInput.focus();
      }
    }
  }

  /* ---------- Steps ---------- */
  function updateStepUI() {
    formSteps.forEach((fieldset) => {
      const step = Number(fieldset.dataset.step);
      const isActive = step === state.step;
      fieldset.hidden = !isActive;
      fieldset.classList.toggle('is-active', isActive);
    });

    stepIndicators.forEach((item) => {
      const index = Number(item.dataset.stepIndicator);
      item.classList.toggle('is-active', index === state.step);
      item.classList.toggle('is-done', index < state.step);
      if (index === state.step) item.setAttribute('aria-current', 'step');
      else item.removeAttribute('aria-current');
    });
  }

  function focusStepLegend(step) {
    const legend = $(`.form-step[data-step="${step}"] .form-step__title`, form);
    if (legend) legend.focus({ preventScroll: true });
  }

  function goToStep(step, { focus = true, scroll = false } = {}) {
    state.step = Math.min(3, Math.max(1, step));
    updateStepUI();
    // على الشاشات الصغيرة قد يكون النموذج أطول من الشاشة، لذلك نعيد بطاقة الحجز إلى الأعلى
    if (scroll) bookingCard.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
    if (focus) focusStepLegend(state.step);
  }

  function handleNext() {
    if (!validateStep(state.step)) {
      focusFirstError(state.step);
      return;
    }
    if (state.step < 3) goToStep(state.step + 1, { scroll: true });
  }

  $$('[data-next]', form).forEach((btn) => btn.addEventListener('click', handleNext));
  $$('[data-prev]', form).forEach((btn) => {
    btn.addEventListener('click', () => goToStep(state.step - 1, { scroll: true }));
  });

  /* ---------- Live clearing + date preview ---------- */
  function updateDatePreview() {
    const date = parseISODate(dateInput.value);
    if (date && date >= today && date <= maxDate && dateFormatter) {
      datePreview.textContent = `${I18N.datePreview}${dateFormatter.format(date)}`;
      datePreview.hidden = false;
    } else {
      datePreview.hidden = true;
      datePreview.textContent = '';
    }
  }

  $$('input[name="service"]', form).forEach((input) => {
    input.addEventListener('change', () => clearError('service'));
  });
  $$('input[name="slot"]', form).forEach((input) => {
    input.addEventListener('change', () => clearError('slot'));
  });
  dateInput.addEventListener('change', () => {
    clearError('date');
    updateDatePreview();
  });
  dateInput.addEventListener('input', () => {
    clearError('date');
    updateDatePreview();
  });
  nameInput.addEventListener('input', () => {
    if (nameInput.value.trim().length >= 2) clearError('name');
  });
  phoneInput.addEventListener('input', () => {
    if (normalizePhone(phoneInput.value)) clearError('phone');
  });
  consentInput.addEventListener('change', () => {
    if (consentInput.checked) clearError('consent');
  });

  /* ---------- Copy details ---------- */
  function buildPlainText(booking) {
    const L = I18N.labels;
    const lines = [
      I18N.plainTitle,
      `${L.ref}: ${booking.id}`,
      `${L.name}: ${booking.name}`,
      `${L.phone}: ${booking.phoneIntl}`,
      `${L.service}: ${booking.serviceLabel}`,
      `${L.date}: ${booking.dateLabel}`,
      `${L.slot}: ${booking.slotPeriod} (${booking.slotTime})`,
    ];
    if (booking.notes) lines.push(`${L.notes}: ${booking.notes}`);
    return lines.join('\n');
  }

  function renderSuccess(booking) {
    const L = I18N.labels;
    const rows = [
      [L.ref, booking.id, 'is-ref'],
      [L.service, booking.serviceLabel, ''],
      [L.date, booking.dateLabel, ''],
      [L.slot, { period: booking.slotPeriod, time: booking.slotTime }, ''],
      [L.name, booking.name, ''],
      [L.phone, booking.phoneIntl, 'is-num'],
    ];
    if (booking.notes) rows.push([L.notes, booking.notes, '']);

    successSummary.replaceChildren();
    rows.forEach(([label, value, className]) => {
      const row = document.createElement('div');
      row.className = 'success-summary__row';
      const dt = document.createElement('dt');
      dt.textContent = label;
      const dd = document.createElement('dd');
      if (className) dd.className = className;

      if (typeof value === 'object' && value !== null) {
        dd.append(document.createTextNode(`${value.period} — `));
        if (/\d/.test(value.time)) {
          const time = document.createElement('bdi');
          time.setAttribute('dir', 'ltr');
          time.textContent = value.time;
          dd.append(time);
        } else {
          dd.append(document.createTextNode(value.time));
        }
      } else {
        dd.textContent = value;
      }

      row.append(dt, dd);
      successSummary.append(row);
    });
  }

  function showSubmitError(message) {
    if (!submitError) {
      showToast(message);
      return;
    }
    submitError.textContent = message;
    submitError.hidden = false;
  }

  function hideSubmitError() {
    if (!submitError) return;
    submitError.hidden = true;
    submitError.textContent = '';
  }

  function setSubmitBusy(busy) {
    state.sending = busy;
    if (submitBtn) {
      submitBtn.disabled = busy;
      submitBtn.classList.toggle('is-loading', busy);
    }
    if (submitLabel) submitLabel.textContent = busy ? I18N.sendingLabel : submitDefaultLabel;
  }

  function persistBooking(booking) {
    try {
      const key = CLINIC.storageKey;
      const previous = JSON.parse(window.localStorage.getItem(key) || '[]');
      const list = Array.isArray(previous) ? previous : [];
      list.unshift(booking);
      window.localStorage.setItem(key, JSON.stringify(list.slice(0, 20)));
    } catch (error) {
      /* التخزين المحلي غير متاح */
    }

    if (CLINIC.webhookUrl) {
      try {
        window.fetch(CLINIC.webhookUrl, {
          method: 'POST',
          mode: 'no-cors',
          headers: { 'Content-Type': 'text/plain;charset=utf-8' },
          body: JSON.stringify(booking),
        }).catch(() => {});
      } catch (error) {
        /* تجاهل فشل الـ webhook حتى لا يتعطل الحجز */
      }
    }
  }

  async function submitBooking() {
    if (state.sending) return;

    const service = getSelectedService();
    const slot = getSelectedSlot();
    const date = parseISODate(dateInput.value);
    const localPhone = normalizePhone(phoneInput.value);

    if (!service || !slot || !date || !localPhone) {
      if (!validateStep(1)) { goToStep(1); focusFirstError(1); return; }
      if (!validateStep(2)) { goToStep(2); focusFirstError(2); return; }
      goToStep(3);
      return;
    }

    const booking = {
      id: `AW-${Date.now().toString(36).slice(-5).toUpperCase()}`,
      service: service.value,
      serviceLabel: service.label,
      date: dateInput.value,
      dateLabel: dateFormatter.format(date),
      slot: slot.value,
      slotPeriod: slot.period,
      slotTime: slot.time,
      name: nameInput.value.trim().replace(/\s+/g, ' '),
      phoneRaw: phoneInput.value.trim(),
      phoneLocal: localPhone,
      phoneIntl: formatIntlPhone(localPhone),
      notes: notesInput.value.trim(),
      createdAt: new Date().toISOString(),
    };

    hideSubmitError();
    setSubmitBusy(true);

    // إرسال طلب الحجز إلى خادم العيادة (يُسجَّل في لوحة الإدارة ويُشعِر الطبيب عبر Telegram)
    let ok = false;
    let errorMessage = I18N.errors.submit;
    const canSend = window.location.protocol === 'http:' || window.location.protocol === 'https:';
    if (canSend) {
      try {
        const response = await window.fetch('/api/bookings', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ref: booking.id,
            name: booking.name,
            phone: booking.phoneIntl,
            service: booking.serviceLabel,
            date: booking.date,
            time: `${booking.slotPeriod} — ${booking.slotTime}`,
            notes: booking.notes,
            lang: IS_EN ? 'en' : 'ar',
          }),
        });
        if (response.ok) {
          ok = true;
        } else {
          try {
            const data = await response.json();
            if (!IS_EN && data && data.error) errorMessage = data.error;
          } catch (error) { /* ignore non-JSON error body */ }
        }
      } catch (error) {
        /* فشل الشبكة — تظهر رسالة الخطأ المحلية */
      }
    }

    setSubmitBusy(false);
    if (!ok) {
      showSubmitError(errorMessage);
      return;
    }

    state.lastBooking = booking;
    persistBooking(booking);
    renderSuccess(booking);

    form.hidden = true;
    successPanel.hidden = false;

    bookingCard.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (state.step < 3) {
      handleNext();
      return;
    }
    if (!validateStep(3)) {
      focusFirstError(3);
      return;
    }
    submitBooking();
  });

  /* ---------- Copy request details ---------- */
  function legacyCopy(text, editable) {
    const selection = window.getSelection ? window.getSelection() : null;
    const previousRanges = [];
    if (selection) {
      for (let i = 0; i < selection.rangeCount; i += 1) previousRanges.push(selection.getRangeAt(i).cloneRange());
    }
    const el = document.createElement(editable ? 'div' : 'textarea');
    if (editable) {
      el.textContent = text;
      el.setAttribute('contenteditable', 'true');
    } else {
      el.value = text;
      el.setAttribute('readonly', '');
    }
    el.style.cssText = 'position:fixed;top:0;left:0;width:2em;height:2em;padding:0;margin:0;border:0;outline:0;box-shadow:none;background:transparent;color:transparent;opacity:0.01;font-size:16px;line-height:1;z-index:2147483647;white-space:pre;overflow:hidden;';
    document.body.appendChild(el);
    let copied = false;
    try {
      if (editable) {
        el.focus({ preventScroll: true });
        const range = document.createRange();
        range.selectNodeContents(el);
        if (selection) {
          selection.removeAllRanges();
          selection.addRange(range);
        }
      } else {
        el.focus({ preventScroll: true });
        el.select();
        try { el.setSelectionRange(0, text.length); } catch (e) { /* ignore */ }
      }
      copied = document.execCommand('copy');
    } catch (error) {
      copied = false;
    }
    el.remove();
    if (selection) {
      selection.removeAllRanges();
      previousRanges.forEach((range) => {
        try { selection.addRange(range); } catch (e) { /* ignore */ }
      });
    }
    return copied;
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (error) {
        /* fallback below (HTTP, iOS Safari, denied clipboard permission) */
      }
    }
    return legacyCopy(text, false) || legacyCopy(text, true);
  }

  /* ---------- Copy clinic coordinates ---------- */
  $$('[data-copy-coords]').forEach((btn) => {
    const value = btn.dataset.copyCoords || '';
    const useEl = btn.querySelector('use');
    let resetTimer = 0;
    btn.addEventListener('click', async () => {
      if (!value) return;
      const copied = await copyText(value);
      if (!copied) {
        showToast(I18N.toastCoordsCopyFail);
        return;
      }
      window.clearTimeout(resetTimer);
      if (useEl) useEl.setAttribute('href', '#i-check');
      btn.classList.add('is-copied');
      btn.setAttribute('aria-label', I18N.copiedCoordsLabel);
      btn.setAttribute('title', I18N.copiedCoordsLabel);
      showToast(I18N.toastCoordsCopied);
      resetTimer = window.setTimeout(() => {
        if (useEl) useEl.setAttribute('href', '#i-copy');
        btn.classList.remove('is-copied');
        btn.setAttribute('aria-label', I18N.copyCoordsLabel);
        btn.setAttribute('title', I18N.copyCoordsLabel);
      }, 2200);
    });
  });

  if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
      if (!state.lastBooking) return;
      window.clearTimeout(copyResetTimers.current);
      const copied = await copyText(buildPlainText(state.lastBooking));
      if (copied) {
        copyBtn.innerHTML = I18N.copiedBtn;
        showToast(I18N.toastCopied);
        copyResetTimers.current = window.setTimeout(() => {
          copyBtn.innerHTML = copyBtnDefaultHTML;
        }, 2600);
      } else {
        showToast(I18N.toastCopyFail);
      }
    });
  }

  /* ---------- Reset / new booking ---------- */
  function resetBooking({ focus = true } = {}) {
    form.reset();
    ['service', 'slot', 'date', 'name', 'phone', 'consent'].forEach(clearError);
    datePreview.hidden = true;
    datePreview.textContent = '';
    window.clearTimeout(copyResetTimers.current);
    if (copyBtn) copyBtn.innerHTML = copyBtnDefaultHTML;
    hideSubmitError();
    setSubmitBusy(false);

    state.lastBooking = null;
    state.step = 1;
    successPanel.hidden = true;
    form.hidden = false;

    updateStepUI();
    if (focus) focusStepLegend(1);
  }

  if (newBookingBtn) {
    newBookingBtn.addEventListener('click', () => {
      resetBooking({ focus: false });
      bookingCard.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
      window.setTimeout(() => focusStepLegend(1), prefersReducedMotion ? 0 : 350);
    });
  }

  /* ---------- Preselect a service from cards / footer ---------- */
  function preselectService(serviceId) {
    const radio = $(`input[name="service"][value="${serviceId}"]`, form);
    if (!radio) return;
    if (!successPanel.hidden) resetBooking({ focus: false });
    radio.checked = true;
    clearError('service');
    goToStep(2, { focus: false });

    window.requestAnimationFrame(() => {
      bookingCard.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
      window.setTimeout(() => focusStepLegend(2), prefersReducedMotion ? 0 : 420);
    });
  }

  $$('[data-service]').forEach((trigger) => {
    trigger.addEventListener('click', (event) => {
      event.preventDefault();
      preselectService(trigger.dataset.service);
      if (navOpen) setNav(false);
    });
  });

  /* ---------- Night mode ---------- */
  const THEME_KEY = 'dentalawad-theme';
  function currentTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  }
  function applyTheme(theme, persist) {
    const dark = theme === 'dark';
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    const meta = $('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', dark ? '#071C1A' : '#0B2B2A');
    const btn = $('#themeToggle');
    if (btn) {
      btn.setAttribute('aria-pressed', dark ? 'true' : 'false');
      const label = dark
        ? (IS_EN ? 'Switch to day mode' : 'التبديل إلى الوضع النهاري')
        : (IS_EN ? 'Switch to night mode' : 'تفعيل الوضع الليلي');
      btn.setAttribute('aria-label', label);
      btn.title = label;
    }
    if (persist) {
      try { localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light'); } catch (e) { /* ignore */ }
    }
  }
  function initTheme() {
    applyTheme(currentTheme(), false);
    const btn = $('#themeToggle');
    if (btn) {
      btn.addEventListener('click', () => {
        applyTheme(currentTheme() === 'dark' ? 'light' : 'dark', true);
      });
    }
    const mq = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');
    if (mq) {
      const onChange = (e) => {
        let saved = null;
        try { saved = localStorage.getItem(THEME_KEY); } catch (err) { /* ignore */ }
        if (!saved) applyTheme(e.matches ? 'dark' : 'light', false);
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  /* ---------- App-like pressed state for touch controls ---------- */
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
      const el = e.target.closest('button, a, summary, label, [role="button"]');
      if (!el || el.disabled) return;
      clear();
      pressed = el;
      el.classList.add('is-pressed');
    }, { passive: true });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach((evt) => document.addEventListener(evt, clear, { passive: true }));
    window.addEventListener('blur', clear);
    window.addEventListener('scroll', clear, { passive: true, capture: true });
  }

  /* ---------- Init ---------- */
  updateStepUI();
  updateOnScroll();
  initTheme();
  initTouchFeedback();
})();
