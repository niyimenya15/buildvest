function bvEscapeHtml(value) {
  return String(value || '').replace(/[&<>'"]/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    "'": '&#39;',
    '"': '&quot;'
  }[char]));
}

(() => {
  const messageNodes = Array.from(document.querySelectorAll('.messages .message'));
  messageNodes.forEach((node, index) => {
    node.classList.add('message-autohide');
    const timeout = 2200 + (index * 220);
    setTimeout(() => node.classList.add('is-leaving'), timeout);
    setTimeout(() => node.remove(), timeout + 320);
  });
})();

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return '';
}

document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-copy]');
  if (!button) return;
  const target = document.querySelector(button.dataset.copy);
  if (!target) return;
  navigator.clipboard.writeText(target.value || target.textContent.trim()).then(() => {
    const old = button.textContent;
    button.textContent = 'Copied';
    setTimeout(() => { button.textContent = old; }, 1400);
  });
});

const sidebar = document.querySelector('[data-sidebar]');
const sidebarBackdrop = document.querySelector('[data-sidebar-backdrop]');
const openSidebar = () => {
  sidebar?.classList.add('is-open');
  sidebarBackdrop?.classList.add('is-open');
};
const closeSidebar = () => {
  sidebar?.classList.remove('is-open');
  sidebarBackdrop?.classList.remove('is-open');
};
document.querySelector('[data-sidebar-toggle]')?.addEventListener('click', openSidebar);
document.querySelector('[data-sidebar-close]')?.addEventListener('click', closeSidebar);
sidebarBackdrop?.addEventListener('click', closeSidebar);

const notificationRoot = document.querySelector('[data-notification-root]');
if (notificationRoot) {
  const panel = notificationRoot.querySelector('[data-notification-panel]');
  const button = notificationRoot.querySelector('[data-notification-button]');
  const countNode = notificationRoot.querySelector('[data-notification-count]');
  const listNode = notificationRoot.querySelector('[data-notification-list]');
  const apiUrl = notificationRoot.dataset.apiUrl;
  const readUrl = notificationRoot.dataset.readUrl;
  const clearUrl = notificationRoot.dataset.clearUrl;

  function updateNotificationCount(value) {
    const unreadCount = Number(value || 0);
    if (!countNode) return;
    countNode.textContent = unreadCount;
    countNode.classList.toggle('is-hidden', unreadCount === 0);
  }

  function renderNotifications(data) {
    updateNotificationCount(data.unread_count || 0);
    if (!data.notifications || data.notifications.length === 0) {
      listNode.innerHTML = '<div class="notif-empty">No notifications yet.</div>';
      return;
    }
    listNode.innerHTML = data.notifications.map((item) => `
      <div class="notif-item-shell ${item.is_read ? '' : 'is-unread'}" data-notification-row data-delete-url="${item.delete_url || ''}">
        <a class="notif-item ${item.is_read ? '' : 'is-unread'}" href="/notifications/" title="Open notifications">
          <strong>${bvEscapeHtml(item.title)}</strong>
          <small>${bvEscapeHtml(item.message)}<br>${bvEscapeHtml(item.created_at)}</small>
        </a>
        <button class="notif-delete" type="button" data-notification-delete aria-label="Delete notification">×</button>
      </div>
    `).join('');
  }

  async function loadNotifications() {
    try {
      const response = await fetch(apiUrl, { headers: { 'Accept': 'application/json' } });
      if (!response.ok) return;
      renderNotifications(await response.json());
    } catch (error) {
      // Keep the app usable if the network is offline.
    }
  }

  async function postNotificationAction(url) {
    if (!url) return null;
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Accept': 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': getCookie('csrftoken'),
      },
    });
    if (!response.ok) throw new Error('Notification action failed');
    return response.json();
  }

  button?.addEventListener('click', async () => {
    panel.hidden = !panel.hidden;
    if (!panel.hidden) {
      await loadNotifications();
      if (readUrl) {
        try {
          const data = await postNotificationAction(readUrl);
          updateNotificationCount(data?.unread_count || 0);
        } catch (error) {}
      }
    }
  });

  document.addEventListener('click', (event) => {
    if (!notificationRoot.contains(event.target)) panel.hidden = true;
  });

  notificationRoot.querySelector('[data-clear-notifications]')?.addEventListener('click', async () => {
    try {
      const data = await postNotificationAction(clearUrl || readUrl);
      renderNotifications(data || { unread_count: 0, notifications: [] });
    } catch (error) {}
  });

  notificationRoot.addEventListener('click', async (event) => {
    const deleteButton = event.target.closest('[data-notification-delete]');
    if (!deleteButton) return;
    event.preventDefault();
    event.stopPropagation();
    const row = deleteButton.closest('[data-notification-row]');
    const url = row?.dataset.deleteUrl;
    try {
      const data = await postNotificationAction(url);
      row?.classList.add('is-removing');
      setTimeout(() => row?.remove(), 180);
      updateNotificationCount(data?.unread_count || 0);
      setTimeout(() => {
        if (listNode && !listNode.querySelector('[data-notification-row]')) {
          listNode.innerHTML = '<div class="notif-empty">No notifications yet.</div>';
        }
      }, 220);
    } catch (error) {}
  });

  loadNotifications();
  setInterval(loadNotifications, 15000);
}

// BuildVest investment checkout: dynamic returns + payment instructions + AJAX submit.
const checkoutRoot = document.querySelector('[data-investment-checkout]');
if (checkoutRoot) {
  const form = checkoutRoot.querySelector('[data-investment-form]');
  const shareInput = checkoutRoot.querySelector('[data-share-input]');
  const minusButton = checkoutRoot.querySelector('[data-share-minus]');
  const plusButton = checkoutRoot.querySelector('[data-share-plus]');
  const amountNode = checkoutRoot.querySelector('[data-estimate-amount]');
  const dailyNode = checkoutRoot.querySelector('[data-estimate-daily]');
  const weeklyNode = checkoutRoot.querySelector('[data-estimate-weekly]');
  const monthlyNode = checkoutRoot.querySelector('[data-estimate-monthly]');
  const fiveNode = checkoutRoot.querySelector('[data-estimate-five]');
  const continuePayButton = checkoutRoot.querySelector('[data-continue-pay]');
  const paymentAlert = checkoutRoot.querySelector('[data-payment-alert]');
  const paymentAlertTitle = checkoutRoot.querySelector('[data-payment-alert-title]');
  const paymentAlertMessage = checkoutRoot.querySelector('[data-payment-alert-message]');
  const proceedProofButton = checkoutRoot.querySelector('[data-proceed-proof]');
  const proofStep = checkoutRoot.querySelector('[data-proof-step]');
  const submitButton = checkoutRoot.querySelector('[data-submit-payment]');
  let paymentMethods = null;
  let estimateTimer = null;

  function selectedPaymentMethod() {
    return checkoutRoot.querySelector('input[name="payment_method"]:checked')?.value || '';
  }

  function showInlineMessage(message, type = 'info') {
    const existing = checkoutRoot.querySelector('[data-checkout-inline-message]');
    if (existing) existing.remove();
    const node = document.createElement('div');
    node.className = `message ${type}`;
    node.dataset.checkoutInlineMessage = 'true';
    node.textContent = message;
    checkoutRoot.prepend(node);
    setTimeout(() => node.remove(), 4500);
  }

  async function loadEstimate() {
    if (!shareInput || !checkoutRoot.dataset.estimateUrl) return;
    const url = `${checkoutRoot.dataset.estimateUrl}?shares=${encodeURIComponent(shareInput.value || 1)}`;
    try {
      const response = await fetch(url, { headers: { 'Accept': 'application/json' } });
      if (!response.ok) return;
      const data = await response.json();
      if (!data.ok || !data.estimate) return;
      const estimate = data.estimate;
      shareInput.value = estimate.shares;
      amountNode.textContent = estimate.amount_display;
      dailyNode.textContent = estimate.daily_display;
      weeklyNode.textContent = estimate.weekly_display;
      monthlyNode.textContent = estimate.monthly_display;
      fiveNode.textContent = estimate.five_day_display;
    } catch (error) {}
  }

  function queueEstimate() {
    clearTimeout(estimateTimer);
    estimateTimer = setTimeout(loadEstimate, 180);
  }

  function changeShares(delta) {
    if (!shareInput) return;
    const min = parseInt(shareInput.getAttribute('min') || '1', 10);
    const max = parseInt(shareInput.getAttribute('max') || '999999', 10);
    const current = parseInt(shareInput.value || min, 10);
    shareInput.value = Math.max(min, Math.min(max, current + delta));
    queueEstimate();
  }

  async function loadPaymentMethods() {
    if (paymentMethods) return paymentMethods;
    try {
      const response = await fetch(checkoutRoot.dataset.methodsUrl, { headers: { 'Accept': 'application/json' } });
      if (!response.ok) throw new Error('Could not load payment methods');
      const data = await response.json();
      paymentMethods = data.methods || {};
    } catch (error) {
      paymentMethods = {
        mpesa: {
          label: 'M-Pesa',
          swahili_message: 'Lipa kupitia M-Pesa kwenda namba 0790439494, jina Rose Robeto Chaula. Baada ya kutuma pesa, bonyeza Proceed kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        },
        yas_tigo_pesa: {
          label: 'Mix by Yas / Tigo Pesa',
          swahili_message: 'Lipa kupitia Mix by Yas / Tigo Pesa kwenda namba 0714464882, jina Paskali Simon Mkalanga. Baada ya kutuma pesa, bonyeza Proceed kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        },
        airtel_money: {
          label: 'Airtel Money',
          swahili_message: 'Lipa kupitia Airtel Money kwenda namba 0666287157, jina Sabrina Abdallah Nzige. Baada ya kutuma pesa, bonyeza Proceed kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        }
      };
    }
    return paymentMethods;
  }

  minusButton?.addEventListener('click', () => changeShares(-1));
  plusButton?.addEventListener('click', () => changeShares(1));
  shareInput?.addEventListener('input', queueEstimate);

  checkoutRoot.querySelectorAll('[data-payment-method]').forEach((input) => {
    input.addEventListener('change', () => {
      checkoutRoot.querySelectorAll('.payment-method-card').forEach((card) => card.classList.remove('is-selected'));
      input.closest('.payment-method-card')?.classList.add('is-selected');
      paymentAlert.hidden = true;
    });
  });

  continuePayButton?.addEventListener('click', async () => {
    const methodCode = selectedPaymentMethod();
    if (!methodCode) {
      showInlineMessage('Please choose a payment method first.', 'warning');
      return;
    }
    const methods = await loadPaymentMethods();
    const method = methods[methodCode];
    if (!method) {
      showInlineMessage('Payment method is not available.', 'error');
      return;
    }
    paymentAlertTitle.textContent = method.label || 'Payment instructions';
    paymentAlertMessage.textContent = method.swahili_message || '';
    paymentAlert.hidden = false;
    paymentAlert.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });

  proceedProofButton?.addEventListener('click', () => {
    proofStep.hidden = false;
    proofStep.classList.add('is-active');
    proofStep.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  form?.addEventListener('submit', async (event) => {
    if (!checkoutRoot.dataset.submitUrl || !submitButton) return;
    event.preventDefault();
    submitButton.disabled = true;
    const oldText = submitButton.textContent;
    submitButton.textContent = 'Submitting...';
    try {
      const response = await fetch(checkoutRoot.dataset.submitUrl, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
          'Accept': 'application/json'
        },
        body: new FormData(form)
      });
      const data = await response.json();
      if (!response.ok || !data.ok) {
        showInlineMessage(data.message || 'Please check your payment proof and try again.', 'error');
        submitButton.disabled = false;
        submitButton.textContent = oldText;
        return;
      }
      showInlineMessage(data.message || 'Payment received.', 'success');
      setTimeout(() => {
        window.location.href = data.redirect_url || checkoutRoot.dataset.dashboardUrl || '/dashboard/';
      }, 900);
    } catch (error) {
      showInlineMessage('Network error. Please try again.', 'error');
      submitButton.disabled = false;
      submitButton.textContent = oldText;
    }
  });

  loadEstimate();
}

// Referral sharing helpers + green bonus guide.
document.addEventListener('click', async (event) => {
  const shareButton = event.target.closest('[data-share-referral]');
  if (shareButton) {
    const url = shareButton.dataset.shareUrl || window.location.href;
    const text = shareButton.dataset.shareText || 'Join BuildVest using my referral link.';
    if (navigator.share) {
      try {
        await navigator.share({ title: 'BuildVest Referral', text, url });
        return;
      } catch (error) {
        // Fallback to clipboard below.
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      const old = shareButton.textContent;
      shareButton.textContent = 'Link Copied';
      setTimeout(() => { shareButton.textContent = old; }, 1400);
    } catch (error) {}
  }

  const guideButton = event.target.closest('[data-referral-guide]');
  if (guideButton) {
    const message = 'Bonus guide: invite 50 people. They must register using your referral link/code, buy equipment shares, and their payments must be verified by admin. After 50 verified referrals, TZS 500,000 is credited to your wallet.';
    const toast = document.querySelector('[data-referral-toast]');
    if (toast) {
      toast.textContent = message;
      toast.hidden = false;
      toast.classList.add('is-open');
      setTimeout(() => {
        toast.classList.remove('is-open');
        toast.hidden = true;
      }, 7000);
    } else {
      alert(message);
    }
  }
});

// BuildVest customer care chatbot + live support websocket.
(function () {
  const root = document.querySelector('[data-carebot]');
  if (!root) return;

  const toggleButtons = Array.from(document.querySelectorAll('[data-carebot-toggle], [data-open-carebot]'));
  const closeButton = root.querySelector('[data-carebot-close]');
  const panel = root.querySelector('[data-carebot-panel]');
  const form = root.querySelector('[data-carebot-form]');
  const input = root.querySelector('[data-carebot-input]');
  const messages = root.querySelector('[data-carebot-messages]');
  const apiUrl = root.dataset.apiUrl;
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const wsUrl = `${protocol}://${window.location.host}/ws/support/user/`;

  let socket = null;
  let connecting = false;
  let renderedInitial = false;

  function escapeHtml(value) {
    return String(value || '').replace(/[&<>'"]/g, (char) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      "'": '&#39;',
      '"': '&quot;'
    }[char]));
  }

  function openChat() {
    if (!panel) return;
    panel.hidden = false;
    connectLiveSupport();
    setTimeout(() => input && input.focus(), 80);
  }

  function closeChat() {
    if (panel) panel.hidden = true;
  }

  function clearMessages() {
    if (messages) messages.innerHTML = '';
  }

  function appendMessage(type, message, meta) {
    if (!messages || !message) return;
    const node = document.createElement('div');
    node.className = `carebot-msg ${type || 'bot'}`;
    const metaHtml = meta ? `<span class="carebot-meta">${escapeHtml(meta)}</span>` : '';
    node.innerHTML = `${metaHtml}${escapeHtml(message).replace(/\n/g, '<br>')}`;
    messages.appendChild(node);
    messages.scrollTop = messages.scrollHeight;
  }

  function renderSupportMessage(message) {
    if (!message || !message.body) return;
    const role = message.role === 'staff' ? 'staff' : (message.role === 'user' ? 'user' : 'bot');
    appendMessage(role, message.body, message.sender_name || 'BuildVest Care');
  }

  function connectLiveSupport() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;
    if (connecting) return;
    connecting = true;

    try {
      socket = new WebSocket(wsUrl);
      socket.onopen = () => {
        connecting = false;
      };
      socket.onmessage = (event) => {
        const data = JSON.parse(event.data || '{}');
        if (data.type === 'support.init') {
          clearMessages();
          const history = data.messages || [];
          if (history.length) {
            history.forEach(renderSupportMessage);
          } else {
            appendMessage('bot', 'Hi! You can ask a question here. A BuildVest support staff member can reply live when online.', 'BuildVest Care');
          }
          renderedInitial = true;
        }
        if (data.type === 'support.message') {
          renderSupportMessage(data.message);
        }
      };
      socket.onerror = () => {
        connecting = false;
      };
      socket.onclose = () => {
        connecting = false;
      };
    } catch (error) {
      connecting = false;
      console.warn('Live support socket failed', error);
    }
  }

  async function askViaFallbackApi(question) {
    appendMessage('user', question, 'You');
    const loading = document.createElement('div');
    loading.className = 'carebot-msg bot';
    loading.textContent = 'Sending...';
    messages.appendChild(loading);
    messages.scrollTop = messages.scrollHeight;

    try {
      const response = await fetch(apiUrl, {
        method: 'POST',
        headers: {
          'Accept': 'application/json',
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({ message: question })
      });
      await response.json();
      loading.remove();
      // No automatic carebot acknowledgement here. This fallback only saves
      // the investor message; staff/admin will reply as a real chat message.
    } catch (error) {
      loading.remove();
      appendMessage('bot', 'Network error. Please try again.', 'BuildVest Care');
    }
  }

  async function askFaq(question) {
    const clean = (question || '').trim();
    if (!clean) return false;
    openChat();
    appendMessage('user', clean, 'You');

    const loading = document.createElement('div');
    loading.className = 'carebot-msg bot';
    loading.textContent = 'Checking BuildVest guide...';
    messages.appendChild(loading);
    messages.scrollTop = messages.scrollHeight;

    try {
      const response = await fetch(apiUrl, {
        method: 'POST',
        headers: {
          'Accept': 'application/json',
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({ message: clean, mode: 'faq' })
      });
      const data = await response.json();
      loading.remove();
      if (data && data.answered && data.answer) {
        appendMessage('bot', data.answer, data.matched_title || 'BuildVest Care');
        return true;
      }
      return false;
    } catch (error) {
      loading.remove();
      appendMessage('bot', 'Network error. Please try again.', 'BuildVest Care');
      return true;
    }
  }

  function sendQuestion(question) {
    const clean = (question || '').trim();
    if (!clean) return;
    openChat();
    if (input) input.value = '';

    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ message: clean }));
      return;
    }

    connectLiveSupport();
    window.setTimeout(() => {
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ message: clean }));
      } else {
        askViaFallbackApi(clean);
      }
    }, 350);
  }

  toggleButtons.forEach((button) => button.addEventListener('click', openChat));
  closeButton && closeButton.addEventListener('click', closeChat);
  form && form.addEventListener('submit', (event) => {
    event.preventDefault();
    sendQuestion(input ? input.value : '');
  });

  document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-chat-suggestion]');
    if (!button) return;
    const question = button.dataset.chatSuggestion || button.textContent;
    const answered = await askFaq(question);
    if (!answered) {
      sendQuestion(question);
    }
  });
})();

// BuildVest premium home interactions: scroll reveal, AJAX equipment cards, and quick estimate.
(() => {
  const home = document.querySelector('[data-home-page]');
  if (!home) return;

  const revealItems = document.querySelectorAll('.reveal-v2');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    revealItems.forEach((item, index) => {
      item.style.transitionDelay = `${Math.min(index * 70, 280)}ms`;
      observer.observe(item);
    });
  } else {
    revealItems.forEach((item) => item.classList.add('is-visible'));
  }

  const equipmentApi = home.dataset.equipmentApi;
  const select = home.querySelector('[data-home-equipment-select]');
  const sharesInput = home.querySelector('[data-home-shares]');
  const ajaxState = home.querySelector('[data-home-ajax-state]');
  const featureGrid = home.querySelector('[data-home-feature-grid]');
  const preview = {
    image: home.querySelector('[data-home-preview-image]'),
    name: home.querySelector('[data-home-preview-name]'),
    description: home.querySelector('[data-home-preview-description]'),
    price: home.querySelector('[data-home-preview-price]'),
    rate: home.querySelector('[data-home-preview-rate]'),
  };
  const estimate = {
    amount: home.querySelector('[data-home-estimate-amount]'),
    daily: home.querySelector('[data-home-estimate-daily]'),
    weekly: home.querySelector('[data-home-estimate-weekly]'),
    monthly: home.querySelector('[data-home-estimate-monthly]'),
  };

  let equipment = [];
  let estimateTimer = null;

  const formatTZS = (value) => {
    const number = Number(value || 0);
    return `TZS ${number.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
  };

  function setAjaxState(text, mode = 'live') {
    if (!ajaxState) return;
    ajaxState.textContent = text;
    ajaxState.dataset.mode = mode;
  }

  function selectedSlug() {
    return select ? select.value : '';
  }

  function getSelectedEquipment() {
    const slug = selectedSlug();
    return equipment.find((item) => item.slug === slug) || equipment[0] || null;
  }

  function updatePreview(item) {
    if (!item) return;
    if (preview.image) preview.image.src = item.image_url || '/static/img/construction-equipment.png';
    if (preview.name) preview.name.textContent = item.name || 'Available equipment';
    if (preview.description) preview.description.textContent = item.description || 'Construction equipment with daily admin-posted allocations.';
    if (preview.price) preview.price.textContent = formatTZS(item.price_per_share);
    if (preview.rate) preview.rate.textContent = `${Number(item.daily_interest_rate || 0).toLocaleString('en-US')}% daily`;
  }

  function renderSelect(items) {
    if (!select || !items.length) return;
    const current = select.value;
    select.innerHTML = items.slice(0, 8).map((item) => `<option value="${item.slug}">${item.name}</option>`).join('');
    if (current && items.some((item) => item.slug === current)) select.value = current;
  }

  function renderFeatureCards(items) {
    if (!featureGrid || !items.length) return;
    featureGrid.innerHTML = items.slice(0, 4).map((item) => `
      <a class="home-feature-card" href="/equipment/${item.slug}/" data-slug="${item.slug}">
        <img src="${item.image_url || '/static/img/construction-equipment.png'}" alt="${item.name}">
        <span class="feature-rate-v2">⚡ ${Number(item.daily_interest_rate || 0).toLocaleString('en-US')}% daily</span>
        <div class="feature-content-v2">
          <h3>${item.name}</h3>
          <div class="feature-meta-v2">
            <span>${formatTZS(item.price_per_share)}</span>
            <span>${item.available_slots || 0} slots</span>
          </div>
        </div>
      </a>
    `).join('');
  }

  async function refreshEstimate() {
    const item = getSelectedEquipment();
    if (!item) return;
    updatePreview(item);

    const shares = Math.max(1, parseInt(sharesInput?.value || '1', 10));
    if (sharesInput) sharesInput.value = shares;

    setAjaxState('Updating...', 'loading');
    try {
      const response = await fetch(`/api/v1/equipment/${item.slug}/estimate/?shares=${encodeURIComponent(shares)}`, {
        headers: { 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
      });
      if (!response.ok) throw new Error('Estimate failed');
      const data = await response.json();
      const values = data.estimate || data;
      if (estimate.amount) estimate.amount.textContent = values.amount_display || formatTZS(values.amount);
      if (estimate.daily) estimate.daily.textContent = values.daily_display || formatTZS(values.daily);
      if (estimate.weekly) estimate.weekly.textContent = values.weekly_display || formatTZS(values.weekly);
      if (estimate.monthly) estimate.monthly.textContent = values.monthly_display || formatTZS(values.monthly);
      setAjaxState('Live', 'live');
    } catch (error) {
      const price = Number(item.price_per_share || 0) * shares;
      const daily = price * Number(item.daily_interest_rate || 0) / 100;
      if (estimate.amount) estimate.amount.textContent = formatTZS(price);
      if (estimate.daily) estimate.daily.textContent = formatTZS(daily);
      if (estimate.weekly) estimate.weekly.textContent = formatTZS(daily * 7);
      if (estimate.monthly) estimate.monthly.textContent = formatTZS(daily * 30);
      setAjaxState('Offline preview', 'offline');
    }
  }

  function queueEstimate() {
    window.clearTimeout(estimateTimer);
    estimateTimer = window.setTimeout(refreshEstimate, 160);
  }

  async function loadEquipment() {
    if (!equipmentApi) {
      refreshEstimate();
      return;
    }
    setAjaxState('Loading...', 'loading');
    try {
      const response = await fetch(equipmentApi, { headers: { 'Accept': 'application/json' } });
      if (!response.ok) throw new Error('Could not load equipment');
      const data = await response.json();
      equipment = data.results || [];
      renderSelect(equipment);
      renderFeatureCards(equipment);
      updatePreview(getSelectedEquipment());
      refreshEstimate();
    } catch (error) {
      setAjaxState('Static', 'offline');
      refreshEstimate();
    }
  }

  select && select.addEventListener('change', refreshEstimate);
  sharesInput && sharesInput.addEventListener('input', queueEstimate);

  featureGrid && featureGrid.addEventListener('pointerover', (event) => {
    const card = event.target.closest('[data-slug]');
    if (!card || !equipment.length) return;
    const item = equipment.find((entry) => entry.slug === card.dataset.slug);
    if (item) updatePreview(item);
  });


  let homeRotateTimer = null;
  function startHomeAutoRotation() {
    if (!equipment.length || !select) return;
    window.clearInterval(homeRotateTimer);
    let index = Math.max(0, equipment.findIndex((item) => item.slug === select.value));
    homeRotateTimer = window.setInterval(() => {
      if (document.hidden || home.matches(':hover')) return;
      index = (index + 1) % Math.min(equipment.length, 6);
      const item = equipment[index];
      if (!item) return;
      const previewCard = home.querySelector('[data-home-preview-card]');
      previewCard && previewCard.classList.add('is-switching');
      select.value = item.slug;
      updatePreview(item);
      refreshEstimate();
      window.setTimeout(() => previewCard && previewCard.classList.remove('is-switching'), 260);
    }, 5200);
  }

  if (featureGrid) {
    featureGrid.addEventListener('click', (event) => {
      const card = event.target.closest('[data-slug]');
      if (!card || !select) return;
      select.value = card.dataset.slug;
      refreshEstimate();
    }, { capture: true });
  }

  loadEquipment().then(startHomeAutoRotation);
  window.setTimeout(startHomeAutoRotation, 900);
})();

// Final premium homepage interactions + AJAX feedback submit.
(() => {
  const root = document.querySelector('[data-premium-home]');
  if (!root) return;

  const revealItems = document.querySelectorAll('[data-reveal]');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.16 });
    revealItems.forEach((item) => observer.observe(item));
  } else {
    revealItems.forEach((item) => item.classList.add('is-visible'));
  }

  const equipmentApi = root.dataset.equipmentApi;
  const select = root.querySelector('[data-home-equipment-select]');
  const sharesInput = root.querySelector('[data-home-shares]');
  const minusBtn = root.querySelector('[data-home-share-minus]');
  const plusBtn = root.querySelector('[data-home-share-plus]');
  const cards = Array.from(root.querySelectorAll('.premium-machine-card'));
  const preview = {
    image: root.querySelector('[data-home-preview-image]'),
    name: root.querySelector('[data-home-preview-name]'),
    desc: root.querySelector('[data-home-preview-description]'),
    price: root.querySelector('[data-home-preview-price]'),
    rate: root.querySelector('[data-home-preview-rate]'),
    amount: root.querySelector('[data-home-estimate-amount]'),
    daily: root.querySelector('[data-home-estimate-daily]'),
    weekly: root.querySelector('[data-home-estimate-weekly]'),
    monthly: root.querySelector('[data-home-estimate-monthly]'),
  };

  let equipment = [];
  let currentIndex = 0;

  const money = (value) => `TZS ${Number(value || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;

  async function loadEquipment() {
    if (!equipmentApi) return;
    try {
      const response = await fetch(equipmentApi, { headers: { Accept: 'application/json' } });
      if (!response.ok) return;
      const data = await response.json();
      equipment = data.results || [];
      if (equipment.length && select) {
        select.innerHTML = equipment.slice(0, 10).map((item) => `<option value="${item.slug}">${item.name}</option>`).join('');
      }
      updatePreview(select?.value || equipment[0]?.slug);
    } catch (error) {}
  }

  function selectedEquipment(slug) {
    return equipment.find((item) => item.slug === slug) || equipment[currentIndex] || null;
  }

  function updatePreview(slug) {
    const item = selectedEquipment(slug);
    if (!item) return;
    currentIndex = Math.max(0, equipment.findIndex((entry) => entry.slug === item.slug));
    const shares = Math.max(1, parseInt(sharesInput?.value || '1', 10));
    const amount = Number(item.price_per_share || 0) * shares;
    const daily = amount * Number(item.daily_interest_rate || 0) / 100;

    if (preview.image && item.image_url) preview.image.src = item.image_url;
    if (preview.name) preview.name.textContent = item.name;
    if (preview.desc) preview.desc.textContent = item.description || 'Pick shares that fit your budget.';
    if (preview.price) preview.price.textContent = money(item.price_per_share || 0);
    if (preview.rate) preview.rate.textContent = `${Number(item.daily_interest_rate || 0).toFixed(0)}% daily`;
    if (preview.amount) preview.amount.textContent = money(amount);
    if (preview.daily) preview.daily.textContent = money(daily);
    if (preview.weekly) preview.weekly.textContent = money(daily * 7);
    if (preview.monthly) preview.monthly.textContent = money(daily * 30);

    cards.forEach((card) => card.classList.toggle('is-active', card.dataset.slug === item.slug));
  }

  function changeShares(delta) {
    if (!sharesInput) return;
    sharesInput.value = Math.max(1, parseInt(sharesInput.value || '1', 10) + delta);
    updatePreview(select?.value);
  }

  select?.addEventListener('change', () => updatePreview(select.value));
  sharesInput?.addEventListener('input', () => updatePreview(select?.value));
  minusBtn?.addEventListener('click', () => changeShares(-1));
  plusBtn?.addEventListener('click', () => changeShares(1));
  cards.forEach((card) => {
    card.addEventListener('mouseenter', () => updatePreview(card.dataset.slug));
    card.addEventListener('click', () => updatePreview(card.dataset.slug));
  });

  setInterval(() => {
    if (!equipment.length || document.hidden) return;
    currentIndex = (currentIndex + 1) % equipment.length;
    if (select) select.value = equipment[currentIndex].slug;
    updatePreview(equipment[currentIndex].slug);
  }, 4200);

  loadEquipment();
})();

(() => {
  const page = document.querySelector('[data-feedback-page]');
  if (!page) return;
  const form = page.querySelector('[data-feedback-form]');
  if (!form) return;

  const showMessage = (message, ok = true) => {
    const existing = page.querySelector('[data-feedback-toast]');
    if (existing) existing.remove();
    const node = document.createElement('div');
    node.dataset.feedbackToast = 'true';
    node.className = `feedback-toast ${ok ? 'success' : 'error'}`;
    node.textContent = message;
    page.appendChild(node);
    requestAnimationFrame(() => node.classList.add('is-visible'));
    setTimeout(() => node.remove(), 4200);
  };

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const oldText = button ? button.textContent : '';
    if (button) {
      button.disabled = true;
      button.textContent = 'Submitting...';
    }
    try {
      const response = await fetch(window.location.href, {
        method: 'POST',
        headers: {
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: new FormData(form),
      });
      const data = await response.json();
      if (!response.ok || !data.ok) {
        showMessage(data.message || 'Please check your feedback details.', false);
        return;
      }
      showMessage(data.message || 'Feedback submitted.');
      form.reset();
    } catch (error) {
      showMessage('Network error. Please try again.', false);
    } finally {
      if (button) {
        button.disabled = false;
        button.textContent = oldText;
      }
    }
  });
})();

// BuildVest v13: public mobile app landing interactions.
(() => {
  const root = document.querySelector('[data-mobile-home]');
  if (!root) return;

  const clock = root.querySelector('[data-mobile-clock]');
  const slides = Array.from(root.querySelectorAll('.bv-slide'));
  const dotsWrap = root.querySelector('[data-home-dots]');
  const filterButtons = Array.from(root.querySelectorAll('[data-home-filter]'));
  const cards = Array.from(root.querySelectorAll('[data-equipment-card]'));
  const sharesInput = root.querySelector('[data-home-shares]');
  const plusBtn = root.querySelector('[data-home-share-plus]');
  const minusBtn = root.querySelector('[data-home-share-minus]');
  const previewName = root.querySelector('[data-home-preview-name]');
  const previewPrice = root.querySelector('[data-home-preview-price]');
  const previewImage = root.querySelector('[data-home-preview-image]');
  const dailyNode = root.querySelector('[data-home-estimate-daily]');
  const weeklyNode = root.querySelector('[data-home-estimate-weekly]');
  const monthlyNode = root.querySelector('[data-home-estimate-monthly]');
  const balanceCard = root.querySelector('[data-tilt-card]');
  const equipmentApi = root.dataset.equipmentApi;

  let equipment = [];
  let selectedEquipment = null;
  let slideIndex = 0;

  const money = (value) => `TZS ${Number(value || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;

  function updateClock() {
    if (!clock) return;
    const now = new Date();
    clock.textContent = now.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  }

  function setSlide(index) {
    if (!slides.length) return;
    slideIndex = (index + slides.length) % slides.length;
    slides.forEach((slide, idx) => slide.classList.toggle('is-active', idx === slideIndex));
    if (dotsWrap) {
      Array.from(dotsWrap.children).forEach((dot, idx) => dot.classList.toggle('is-active', idx === slideIndex));
    }
  }

  function initSlider() {
    if (!dotsWrap || !slides.length) return;
    dotsWrap.innerHTML = slides.map((_, idx) => `<button type="button" aria-label="Show slide ${idx + 1}"></button>`).join('');
    Array.from(dotsWrap.children).forEach((dot, idx) => dot.addEventListener('click', () => setSlide(idx)));
    setSlide(0);
    window.setInterval(() => {
      if (!document.hidden) setSlide(slideIndex + 1);
    }, 4300);
  }

  async function loadEquipment() {
    const fallback = cards.map((card) => {
      const name = card.querySelector('h2')?.textContent || 'Equipment';
      const priceText = card.querySelector('.bv-feed-meta b')?.textContent || 'TZS 0';
      const rateText = card.querySelector('.bv-feed-image span')?.textContent || '8% daily';
      const price = Number(priceText.replace(/[^0-9.]/g, '')) || 0;
      const rate = Number(rateText.replace(/[^0-9.]/g, '')) || 8;
      return {
        slug: card.dataset.slug,
        name,
        price_per_share: price,
        daily_interest_rate: rate,
        image_url: card.querySelector('img')?.src || '/static/img/construction-equipment.png',
      };
    });

    equipment = fallback;

    if (equipmentApi) {
      try {
        const response = await fetch(equipmentApi, { headers: { Accept: 'application/json' } });
        if (response.ok) {
          const data = await response.json();
          if (Array.isArray(data.results) && data.results.length) equipment = data.results;
        }
      } catch (error) {}
    }

    selectedEquipment = equipment[0] || null;
    updatePreview(selectedEquipment);
  }

  function findEquipment(slug) {
    return equipment.find((item) => item.slug === slug) || equipment[0] || null;
  }

  function updatePreview(item) {
    if (!item) return;
    selectedEquipment = item;
    const shares = Math.max(1, parseInt(sharesInput?.value || '1', 10));
    if (sharesInput) sharesInput.value = shares;
    const amount = Number(item.price_per_share || 0) * shares;
    const daily = amount * Number(item.daily_interest_rate || 0) / 100;

    if (previewName) previewName.textContent = item.name || 'Equipment shares';
    if (previewPrice) previewPrice.textContent = money(item.price_per_share || amount || 0);
    if (previewImage && item.image_url) previewImage.src = item.image_url;
    if (dailyNode) dailyNode.textContent = money(daily);
    if (weeklyNode) weeklyNode.textContent = money(daily * 7);
    if (monthlyNode) monthlyNode.textContent = money(daily * 30);
  }

  function setShares(delta) {
    if (!sharesInput) return;
    sharesInput.value = Math.max(1, parseInt(sharesInput.value || '1', 10) + delta);
    updatePreview(selectedEquipment);
  }

  function applyFilter(filter) {
    filterButtons.forEach((button) => button.classList.toggle('is-active', button.dataset.homeFilter === filter));
    cards.forEach((card) => {
      const show = filter === 'all' || card.dataset.tier === filter;
      card.classList.toggle('is-hidden', !show);
    });
  }

  filterButtons.forEach((button) => button.addEventListener('click', () => applyFilter(button.dataset.homeFilter || 'all')));
  plusBtn && plusBtn.addEventListener('click', () => setShares(1));
  minusBtn && minusBtn.addEventListener('click', () => setShares(-1));
  sharesInput && sharesInput.addEventListener('input', () => updatePreview(selectedEquipment));

  cards.forEach((card) => {
    card.addEventListener('pointerenter', () => updatePreview(findEquipment(card.dataset.slug)));
    card.addEventListener('click', () => updatePreview(findEquipment(card.dataset.slug)), { capture: true });
  });

  if (balanceCard && window.matchMedia('(pointer: fine)').matches) {
    balanceCard.addEventListener('mousemove', (event) => {
      const rect = balanceCard.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;
      balanceCard.style.transform = `perspective(800px) rotateX(${y * -5}deg) rotateY(${x * 7}deg)`;
    });
    balanceCard.addEventListener('mouseleave', () => {
      balanceCard.style.transform = '';
    });
  }

  updateClock();
  window.setInterval(updateClock, 15000);
  initSlider();
  loadEquipment();
})();

// BuildVest final touch: account dropdown + smart topbar hide.
(() => {
  const menuRoot = document.querySelector('[data-user-menu]');
  if (menuRoot) {
    const toggle = menuRoot.querySelector('[data-user-menu-toggle]');
    const panel = menuRoot.querySelector('[data-user-menu-panel]');
    const close = () => { if (panel) panel.hidden = true; };
    toggle?.addEventListener('click', (event) => {
      event.stopPropagation();
      if (panel) panel.hidden = !panel.hidden;
    });
    panel?.addEventListener('click', (event) => {
      if (event.target.closest('[data-open-carebot]')) close();
    });
    document.addEventListener('click', (event) => {
      if (!menuRoot.contains(event.target)) close();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') close();
    });
  }

  const topbar = document.querySelector('.app-topbar');
  if (!topbar) return;

  let lastY = window.scrollY || 0;
  let ticking = false;
  let focusHideTimer = null;
  const canHide = () => window.matchMedia('(max-width: 980px)').matches;

  function showTopbar() {
    topbar.classList.remove('is-hidden-ui');
  }

  function hideTopbar() {
    if (canHide()) topbar.classList.add('is-hidden-ui');
  }

  function onScroll() {
    const y = window.scrollY || 0;
    const delta = y - lastY;
    if (Math.abs(delta) < 6) return;
    if (y > 80 && delta > 0) hideTopbar();
    if (delta < 0 || y < 24) showTopbar();
    lastY = y;
  }

  window.addEventListener('scroll', () => {
    if (!ticking) {
      window.requestAnimationFrame(() => {
        onScroll();
        ticking = false;
      });
      ticking = true;
    }
  }, { passive: true });

  document.addEventListener('focusin', (event) => {
    if (event.target.matches('input, textarea, select')) {
      window.clearTimeout(focusHideTimer);
      focusHideTimer = window.setTimeout(hideTopbar, 80);
    }
  });

  document.addEventListener('focusout', (event) => {
    if (event.target.matches('input, textarea, select')) {
      window.clearTimeout(focusHideTimer);
      focusHideTimer = window.setTimeout(showTopbar, 180);
    }
  });
})();


// BuildVest auth UX: show/hide password + live strength meter.
(() => {
  const scorePassword = (value) => {
    const password = String(value || '');
    let score = 0;
    if (password.length >= 8) score += 1;
    if (password.length >= 8) score += 1;
    if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score += 1;
    if (/\d/.test(password)) score += 1;
    if (/[^A-Za-z0-9]/.test(password)) score += 1;
    return score;
  };

  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-password-toggle]');
    if (!toggle) return;
    const wrap = toggle.closest('.password-wrap');
    const input = wrap ? wrap.querySelector('input') : null;
    if (!input) return;
    const visible = input.type === 'text';
    input.type = visible ? 'password' : 'text';
    toggle.textContent = visible ? '👁' : '✕';
    toggle.setAttribute('aria-label', visible ? 'Show password' : 'Hide password');
  });

  const passwordInput = document.querySelector('input[name="password1"]');
  const strength = document.querySelector('[data-password-strength]');
  if (!passwordInput || !strength) return;

  const updateStrength = () => {
    const value = passwordInput.value || '';
    const score = scorePassword(value);
    strength.className = 'password-strength';
    if (!value) {
      strength.textContent = 'Minimum 8 characters.';
      return;
    }
    if (value.length < 8) {
      strength.textContent = 'Too short. Use at least 8 characters.';
      strength.classList.add('is-weak');
      return;
    }
    if (score <= 2) {
      strength.textContent = 'Password strength: usable';
      strength.classList.add('is-fair');
    } else if (score <= 4) {
      strength.textContent = 'Password strength: good';
      strength.classList.add('is-good');
    } else {
      strength.textContent = 'Password strength: strong';
      strength.classList.add('is-strong');
    }
  };
  passwordInput.addEventListener('input', updateStrength);
  updateStrength();
})();

// BuildVest v20 language switch: English / Kiswahili.
(() => {
  const STORAGE_KEY = 'buildvest_language';
  const dictionary = {
    sw: {

      // Extended translations for templates that extend base.html
      'Welcome back': 'Karibu tena',
      'Log in with your phone number to continue investing.': 'Ingia kwa namba yako ya simu ili uendelee kuwekeza.',
      'No account?': 'Huna akaunti?',
      'Create one': 'Fungua akaunti',
      'Create your account': 'Fungua akaunti yako',
      'Use your phone number to join BuildVest and continue investing.': 'Tumia namba yako ya simu kujiunga na BuildVest na kuendelea kuwekeza.',
      'Minimum 8 characters.': 'Angalau herufi 8.',
      'Profile': 'Wasifu',
      'Account': 'Akaunti',
      'Primary Phone': 'Namba Kuu ya Simu',
      'City': 'Mji',
      'Role': 'Nafasi',
      'Administrator': 'Msimamizi',
      'Workspace': 'Sehemu ya Kazi',
      'Status': 'Hali',
      'Investor': 'Mwekezaji',
      'Back to Dashboard': 'Rudi Dashibodi',
      'Profile details': 'Taarifa za wasifu',
      'Basic information': 'Taarifa za msingi',
      'Keep your phone and city updated.': 'Sasisha namba yako ya simu na mji wako.',
      'Save Profile': 'Hifadhi Wasifu',
      'Equipment marketplace': 'Soko la Vifaa',
      'Browse construction assets and choose a share package that fits your capital.': 'Tazama vifaa vya ujenzi na uchague hisa zinazoendana na mtaji wako.',
      'All categories': 'Makundi yote',
      'All prices': 'Bei zote',
      'Filter': 'Chuja',
      'No results': 'Hakuna matokeo',
      'Try a different filter.': 'Jaribu kuchuja kwa njia nyingine.',
      'Buy with wallet': 'Nunua kwa salio',
      'Price / Share': 'Bei kwa Hisa',
      'Available': 'Zilizopo',
      'Old pending payment': 'Malipo ya zamani yanayosubiri',
      'You had a manual payment order before wallet recharge was added.': 'Ulikuwa na order ya malipo kabla ya mfumo wa kuongeza salio kuongezwa.',
      'Resume': 'Endelea',
      'Wallet balance': 'Salio la pochi',
      'No manual payment for every purchase. Recharge once, then buy shares from your wallet balance.': 'Hutalipa kila unaponunua. Ongeza salio mara moja, kisha nunua hisa kwa salio lako.',
      'Account required': 'Akaunti inahitajika',
      'Login or create an account to buy equipment shares.': 'Ingia au fungua akaunti ili kununua hisa za vifaa.',
      'Recharge needed': 'Unahitaji kuongeza salio',
      'Your wallet balance is not enough for this purchase.': 'Salio lako halitoshi kwa ununuzi huu.',
      'Cancel': 'Ghairi',
      'Investor voices': 'Sauti za Wawekezaji',
      'Share your BuildVest experience.': 'Shiriki uzoefu wako wa BuildVest.',
      'Write your feedback. You may also upload an optional reference image, such as a payout or transaction screenshot, to encourage other investors.': 'Andika maoni yako. Unaweza pia kuweka picha ya ushahidi kwa hiari, kama malipo au screenshot ya muamala, ili kuhamasisha wawekezaji wengine.',
      'Chat on WhatsApp': 'Chat WhatsApp',
      'Daily returns posted.': 'Faida za kila siku zimepostiwa.',
      'Payment verified.': 'Malipo yamethibitishwa.',
      'Withdrawal received.': 'Malipo ya kutoa yamepokelewa.',
      'Write feedback': 'Andika Maoni',
      'Your opinion matters': 'Maoni yako ni muhimu',
      'Optional. Only approved feedback appears publicly.': 'Hiari. Maoni yaliyokubaliwa tu ndiyo yataonekana public.',
      'Submit Feedback': 'Tuma Maoni',
      'Approved stories': 'Maoni Yaliyokubaliwa',
      'What investors say': 'Wawekezaji wanasemaje',
      'No public feedback yet. Submit yours after using BuildVest.': 'Bado hakuna maoni public. Tuma yako baada ya kutumia BuildVest.',
      'BuildVest Help Center': 'Kituo cha Msaada cha BuildVest',
      'Learn how BuildVest works, how to invest, how manual payments are verified, and how withdrawals start from TZS 20,000.': 'Jifunze BuildVest inavyofanya kazi, jinsi ya kuwekeza, malipo yanavyothibitishwa, na utoaji unaoanzia TZS 20,000.',
      'Ask Customer Care': 'Uliza Customer Care',
      'Need a quick answer?': 'Unahitaji jibu la haraka?',
      'Tap the chat button and ask about investing, payments, pending orders, withdrawals, or referral rewards.': 'Bonyeza kitufe cha chat na uliza kuhusu uwekezaji, malipo, orders, kutoa pesa au referral bonus.',
      'How do I invest?': 'Ninawekezaje?',
      'How do I pay?': 'Ninalipaje?',
      'New visitors': 'Wageni wapya',
      'Understand what BuildVest is and how to create an account using your phone number.': 'Elewa BuildVest ni nini na jinsi ya kufungua akaunti kwa namba yako ya simu.',
      'Investors': 'Wawekezaji',
      'Learn the investment flow, manual payment process, pending payments, withdrawals, and referral rewards.': 'Jifunze mtiririko wa uwekezaji, malipo, pending payments, kutoa pesa na referral rewards.',
      'Investor Instructions': 'Maelekezo kwa Mwekezaji',
      'Guides users can read anytime': 'Mwongozo ambao watumiaji wanaweza kusoma wakati wowote',
      'Public basics': 'Msingi wa public',
      'No public guides yet.': 'Bado hakuna mwongozo public.',
      'Investor instructions': 'Maelekezo kwa wawekezaji',
      'No investor guides yet.': 'Bado hakuna maelekezo kwa wawekezaji.',
      'Live updates': 'Taarifa za moja kwa moja',
      'Investment approvals, daily allocations, referrals and withdrawals.': 'Approvals za uwekezaji, daily allocations, referrals na withdrawals.',
      'Mark all read': 'Weka zote zimesomwa',
      'No notifications': 'Hakuna taarifa',
      'New activity will appear here.': 'Matukio mapya yataonekana hapa.',
      'Saved order': 'Order iliyohifadhiwa',
      'Awaiting payment proof': 'Inasubiri uthibitisho wa malipo',
      'This order is saved. You can leave the system, pay manually, then come back to this page to upload proof.': 'Order hii imehifadhiwa. Unaweza kutoka kwenye system, kulipa, kisha kurudi hapa kupakia proof.',
      'Daily Return': 'Faida ya Kila Siku',
      'Per Week': 'Kwa Wiki',
      'Payout': 'Malipo',
      'Wallet request': 'Ombi la pochi',
      'Amount to pay': 'Kiasi cha kulipa',
      'Payment instructions': 'Maelekezo ya malipo',
      'Please upload a receipt screenshot or paste the transaction message.': 'Tafadhali upload screenshot ya risiti au paste ujumbe wa muamala.',
      'Submit for Verification': 'Tuma kwa Uhakiki',
      'After submission, you will receive a notification and return to your dashboard.': 'Baada ya kutuma, utapokea taarifa na kurudi kwenye dashibodi.',
      'My portfolio': 'Portfolio yangu',
      'All investment requests and active equipment shares.': 'Maombi yote ya uwekezaji na hisa za vifaa zilizo active.',
      'Amount': 'Kiasi',
      'Daily Rate': 'Riba ya Siku',
      'Status': 'Hali',
      'No portfolio records.': 'Hakuna taarifa za portfolio.',
      'Referral center': 'Kituo cha Referral',
      'Share your invite link, earn 10% when your referral buys verified shares, and unlock TZS 500,000 after 50 verified referrals.': 'Shiriki link yako, pata 10% rafiki akinunua hisa zilizothibitishwa, na fungua bonus ya TZS 500,000 baada ya referrals 50.',
      'Verified Referrals': 'Referrals Waliothibitishwa',
      'Instant Referral Earnings': 'Referral Bonus ya Haraka',
      'Milestone Bonus': 'Bonus ya Hatua',
      'How to get the TZS 500,000 bonus': 'Jinsi ya kupata bonus ya TZS 500,000',
      'Invite friends using your referral link. When 50 people join through your code and each buys shares verified by admin, the system credits your TZS 500,000 milestone bonus.': 'Alika marafiki kwa referral link yako. Watu 50 wakijiunga kupitia code yako na kila mmoja akanunua hisa zilizothibitishwa na admin, system itaweka bonus ya TZS 500,000.',
      'Show Bonus Guide': 'Onyesha Mwongozo wa Bonus',
      'Your shareable invite link': 'Referral link yako',
      'Copy or share this full link. New users who register through it will be attached to your referral code automatically.': 'Copy au share link hii. Watumiaji wapya watakaojiunga kupitia link hii wataunganishwa na referral code yako automatically.',
      'Copy Link': 'Copy Link',
      'Share on WhatsApp': 'Share WhatsApp',
      'Share by SMS': 'Share kwa SMS',
      'Copy Code': 'Copy Code',
      'Referral code': 'Referral code',
      'Referral earning rules': 'Kanuni za referral bonus',
      'Your friend registers using your referral link or code.': 'Rafiki yako anajiunga kwa referral link au code yako.',
      'Your friend buys equipment shares and submits payment proof.': 'Rafiki yako ananunua hisa za vifaa na kutuma proof ya malipo.',
      'Admin verifies the investment. You instantly receive 10% referral bonus in your wallet.': 'Admin anathibitisha uwekezaji. Unapata 10% referral bonus moja kwa moja kwenye wallet.',
      'That 10% bonus can be requested from your wallet immediately after it is credited.': 'Bonus hiyo ya 10% unaweza kuiomba kutoka wallet mara tu ikiingia.',
      'Recent referrals': 'Referrals wa karibuni',
      'User': 'Mtumiaji',
      'Joined': 'Alijiunga',
      'No referrals yet.': 'Bado hakuna referrals.',
      'Referral bonuses': 'Referral bonus',
      'Bonus': 'Bonus',
      'No bonuses yet.': 'Bado hakuna bonus.',
      'Payout request': 'Ombi la Kutoa Pesa',
      'Available now': 'Kinachopatikana sasa',
      'Enter the mobile money details that should receive this payout.': 'Weka taarifa za mobile money zitakazopokea malipo haya.',
      'Submit Request': 'Tuma Ombi',
      'Recharge Account': 'Ongeza Salio la Akaunti',
      'Add money to your BuildVest account': 'Ongeza pesa kwenye akaunti yako ya BuildVest',
      'Recharge once. Invest anytime.': 'Ongeza salio mara moja. Wekeza muda wowote.',
      'Your money is credited after admin verifies the transaction proof.': 'Pesa yako itaingia baada ya admin kuthibitisha proof ya muamala.',
      'Select payment method': 'Chagua njia ya malipo',
      'Use one approved Tanzanian agent.': 'Tumia wakala mmoja aliyeidhinishwa Tanzania.',
      'Mix by Yas / Tigo Pesa': 'Mix by Yas / Tigo Pesa',
      'Airtel Money': 'Airtel Money',
      'Continue to Instructions': 'Endelea kwenye Maelekezo',
      'Recharge order': 'Order ya Recharge',
      'Pay this amount then upload proof.': 'Lipa kiasi hiki kisha upload proof.',
      'Submit Recharge Proof': 'Tuma Proof ya Recharge',
      'Available Balance (TZS)': 'Salio Linalopatikana (TZS)',
      'Instant Bonus': 'Bonus ya Haraka',
      'Total Withdrawn': 'Jumla Iliyotolewa',
      'Recharge requests': 'Maombi ya Recharge',
      'New': 'Mpya',
      'Withdrawals': 'Kutoa Pesa',
      'Request': 'Omba',
      'No withdrawals yet': 'Bado hakuna withdrawals',
      'Your payout requests will appear here.': 'Maombi yako ya payout yataonekana hapa.',
      'Latest': 'Za Karibuni',
      'No wallet activity yet': 'Bado hakuna historia ya wallet',
      'Phone login': 'Login ya simu',
      'Hide password': 'Ficha password',
      'Show password': 'Onyesha password',
      'Password strength: usable': 'Nguvu ya password: inatumika',
      'Password strength: good': 'Nguvu ya password: nzuri',
      'Password strength: strong': 'Nguvu ya password: imara',
      'Too short. Use at least 8 characters.': 'Fupi sana. Tumia angalau herufi 8.',
      'Enter your full name. Two names are enough.': 'Weka jina lako kamili. Majina mawili yanatosha.',
      'Use your active phone number. You will use this number to log in.': 'Tumia namba yako hai. Utatumia namba hii kuingia.',
      'Password': 'Password',
      'Confirm password': 'Thibitisha password',
      'Phone number': 'Namba ya simu',
      'Full name': 'Jina kamili',
      'Already have an account?': 'Tayari una akaunti?',
      'Open marketplace': 'Fungua soko',
      'Open Equipment': 'Fungua Vifaa',
      'Equipment': 'Vifaa',
      'Help': 'Msaada',
      'Feedback': 'Maoni',
      'WhatsApp': 'WhatsApp',
      'Investor Login': 'Ingia',
      'Login': 'Ingia',
      'Start Investing': 'Anza Kuwekeza',
      'Create Account': 'Fungua Akaunti',
      'Change Language': 'Badili Lugha',
      'Customer Care': 'Huduma kwa Wateja',
      'WhatsApp Support': 'Msaada WhatsApp',
      'Investor Feedback': 'Maoni ya Wawekezaji',
      'Profile': 'Wasifu',
      'Logout': 'Toka',
      'Signed in': 'Umeingia kama',
      'Welcome back': 'Karibu tena',
      'Dashboard': 'Dashibodi',
      'Recharge': 'Ongeza Salio',
      'Wallet': 'Pochi',
      'Portfolio': 'Hisa Zangu',
      'Referrals': 'Referral',
      'Notifications': 'Taarifa',
      'Mine': 'Akaunti',
      'Home': 'Nyumbani',
      'Invest': 'Wekeza',
      'Invest Now': 'Wekeza Sasa',
      'Recharge Wallet': 'Ongeza Salio',
      'Company Profile': 'Kuhusu Kampuni',
      'Start earning with equipment shares': 'Anza kupata faida kupitia hisa za vifaa',
      'minimum investment': 'kiwango cha chini cha uwekezaji',
      'Build wealth with machines': 'Jenga kipato kupitia vifaa',
      'Recharge wallet · buy shares fast': 'Ongeza salio · nunua hisa haraka',
      'Real investor feedback': 'Maoni halisi ya wawekezaji',
      'Read stories and share proof optional': 'Soma uzoefu; picha ni hiari',
      'Need help?': 'Unahitaji msaada?',
      'Talk to BuildVest on WhatsApp': 'Ongea na BuildVest WhatsApp',
      'All': 'Vyote',
      'Starter': 'Mwanzo',
      'Popular': 'Maarufu',
      'High Value': 'Thamani Kubwa',
      'Live preview': 'Makadirio ya moja kwa moja',
      'Daily': 'Kila siku',
      'Weekly': 'Kila wiki',
      'Monthly': 'Kila mwezi',
      'Community': 'Jamii',
      'Investor feedback': 'Maoni ya wawekezaji',
      'Share your experience. Transaction reference image is optional.': 'Shiriki uzoefu wako. Picha ya muamala si lazima.',
      'View': 'Tazama',
      'Questions about payments, withdrawals, or your account?': 'Una swali kuhusu malipo, kutoa pesa au akaunti?',
      'Chat': 'Chat',
      'Account Balance (TZS)': 'Salio la Akaunti (TZS)',
      'Withdraw': 'Toa Pesa',
      'Invite': 'Alika',
      'Overview': 'Muhtasari',
      'Shares': 'Hisa',
      'Invested': 'Uliweka',
      'Earned': 'Ulipata',
      'Allocations': 'Mgao',
      'Pending recharge': 'Recharge inasubiri',
      'Continue': 'Endelea',
      'Recent investments': 'Uwekezaji wa karibuni',
      'No shares yet': 'Bado huna hisa',
      'Recharge wallet, then buy equipment shares instantly.': 'Ongeza salio, kisha nunua hisa za vifaa mara moja.',
      'Wallet activity': 'Historia ya pochi',
      'No wallet activity': 'Hakuna historia ya pochi',
      'Recharge and investment activity will appear here.': 'Recharge na uwekezaji vitaonekana hapa.',
      'History': 'Historia',
      'Open Equipment Marketplace': 'Fungua Soko la Vifaa',
      'Buy Shares': 'Nunua Hisa',
      'Select shares': 'Chagua hisa',
      'Returns update live.': 'Faida hubadilika moja kwa moja.',
      'Total purchase': 'Jumla ya kununua',
      'Available balance': 'Salio lililopo',
      'Insufficient balance': 'Salio halitoshi',
      'Recharge your wallet to continue.': 'Ongeza salio ili uendelee.',
      'Buy with Wallet': 'Nunua kwa Salio',
      'Request Withdrawal': 'Omba Kutoa Pesa',
      'Submit': 'Tuma',
      'Send': 'Tuma',
      'Type your question...': 'Andika swali lako...',
      'BuildVest Care': 'BuildVest Care',
      'Payment': 'Malipo',
      'Withdrawals': 'Kutoa Pesa',
      'BuildVest': 'BuildVest',
      'Investments': 'Uwekezaji',
      'Recharge Requests': 'Maombi ya Recharge',
      'Daily Allocations': 'Mgao wa Kila Siku',
      'User Feedback': 'Maoni ya Watumiaji',
      'Admin Control': 'Usimamizi',
      'Manage Equipment': 'Simamia Vifaa',
      'Review requests': 'Kagua Maombi',
      'Operations': 'Uendeshaji',
      'Wallet Balance': 'Salio la Pochi',
      'Recharge now': 'Ongeza salio sasa',
      'Mark read': 'Soma zote',
      'View all notifications': 'Tazama taarifa zote',
      'No notifications yet.': 'Bado hakuna taarifa.',
      'Loading...': 'Inapakia...'
    }
  };

  const textNodeMap = new WeakMap();
  const attrMap = new WeakMap();
  const skipTags = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA', 'CODE', 'PRE']);

  function normalized(text) {
    return String(text || '').replace(/\s+/g, ' ').trim();
  }

  function translateString(value, lang) {
    if (lang === 'en') return value;
    const dict = dictionary[lang] || {};
    const key = normalized(value);
    return dict[key] || value;
  }

  function applyLanguage(lang) {
    document.documentElement.lang = lang === 'sw' ? 'sw' : 'en';
    document.body && document.body.setAttribute('data-lang', lang);

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        const parent = node.parentElement;
        if (!parent || skipTags.has(parent.tagName)) return NodeFilter.FILTER_REJECT;
        if (parent.closest('[data-no-translate]')) return NodeFilter.FILTER_REJECT;
        const value = normalized(node.nodeValue);
        if (!value) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });

    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);

    nodes.forEach((node) => {
      if (!textNodeMap.has(node)) textNodeMap.set(node, node.nodeValue);
      const original = textNodeMap.get(node);
      const leading = (original.match(/^\s*/) || [''])[0];
      const trailing = (original.match(/\s*$/) || [''])[0];
      const translated = translateString(original, lang);
      node.nodeValue = leading + normalized(translated) + trailing;
    });

    document.querySelectorAll('input[placeholder], textarea[placeholder], [aria-label], [title]').forEach((el) => {
      ['placeholder', 'aria-label', 'title'].forEach((attr) => {
        if (!el.hasAttribute(attr)) return;
        if (!attrMap.has(el)) attrMap.set(el, {});
        const store = attrMap.get(el);
        if (!store[attr]) store[attr] = el.getAttribute(attr);
        el.setAttribute(attr, lang === 'en' ? store[attr] : translateString(store[attr], lang));
      });
    });

    document.querySelectorAll('[data-lang-toggle]').forEach((btn) => {
      const nextLabel = lang === 'sw' ? 'EN' : 'SW';
      if (btn.matches('button, a')) {
        const current = normalized(btn.textContent);
        if (current === 'EN' || current === 'SW') btn.textContent = nextLabel;
      }
      btn.setAttribute('data-current-lang', lang === 'sw' ? 'Kiswahili' : 'English');
      btn.setAttribute('aria-label', lang === 'sw' ? 'Switch to English' : 'Badili kwenda Kiswahili');
    });
  }

  function setLanguage(lang) {
    const next = lang === 'sw' ? 'sw' : 'en';
    localStorage.setItem(STORAGE_KEY, next);
    applyLanguage(next);
  }

  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-lang-toggle]');
    if (!toggle) return;
    event.preventDefault();
    const current = localStorage.getItem(STORAGE_KEY) || 'en';
    setLanguage(current === 'sw' ? 'en' : 'sw');
  });

  const initial = localStorage.getItem(STORAGE_KEY) || 'en';
  window.addEventListener('DOMContentLoaded', () => applyLanguage(initial));
  if (document.readyState !== 'loading') applyLanguage(initial);

  // Keep templates rendered through base.html translated even when content is added later
  // by AJAX, notification polling, chatbot replies, or dynamic dashboard widgets.
  let languageObserverTimer = null;
  function observeLanguageChanges() {
    if (!document.body || window.__buildVestLanguageObserverReady) return;
    window.__buildVestLanguageObserverReady = true;
    const observer = new MutationObserver((mutations) => {
      const lang = localStorage.getItem(STORAGE_KEY) || 'en';
      if (lang === 'en') return;
      const shouldApply = mutations.some((mutation) => Array.from(mutation.addedNodes || []).some((node) => node.nodeType === 1 || node.nodeType === 3));
      if (!shouldApply) return;
      clearTimeout(languageObserverTimer);
      languageObserverTimer = setTimeout(() => applyLanguage(lang), 80);
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  window.addEventListener('DOMContentLoaded', observeLanguageChanges);
  observeLanguageChanges();
})();


// Public top account menu: one icon shows Register and Login.
(() => {
  const root = document.querySelector('[data-public-auth-menu]');
  if (!root) return;
  const toggle = root.querySelector('[data-public-auth-toggle]');
  const panel = root.querySelector('[data-public-auth-panel]');
  toggle?.addEventListener('click', (event) => {
    event.stopPropagation();
    panel.hidden = !panel.hidden;
  });
  document.addEventListener('click', (event) => {
    if (!root.contains(event.target)) panel.hidden = true;
  });
})();

// Swipe left or tap delete to remove notifications.
(() => {
  const list = document.querySelector('.notification-swipe-list');
  if (!list) return;

  async function deleteRow(row) {
    const url = row?.dataset.deleteUrl;
    if (!url) return;
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Accept': 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': getCookie('csrftoken'),
      },
    });
    if (!response.ok) throw new Error('Could not delete notification');
    row.classList.add('is-removing');
    setTimeout(() => {
      row.remove();
      if (!list.querySelector('[data-notification-row]') && !list.querySelector('[data-notification-empty]')) {
        list.innerHTML = '<div class="empty-state" data-notification-empty><strong>No notifications</strong><span>New activity will appear here.</span></div>';
      }
    }, 220);
  }

  list.addEventListener('submit', async (event) => {
    const form = event.target.closest('.notification-delete-form');
    if (!form) return;
    event.preventDefault();
    try { await deleteRow(form.closest('[data-notification-row]')); } catch (error) { form.submit(); }
  });

  list.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-notification-delete]');
    if (!button) return;
    event.preventDefault();
    try { await deleteRow(button.closest('[data-notification-row]')); } catch (error) {}
  });

  let startX = 0;
  let activeRow = null;
  list.addEventListener('pointerdown', (event) => {
    activeRow = event.target.closest('[data-notification-row]');
    if (!activeRow) return;
    startX = event.clientX;
  });
  list.addEventListener('pointermove', (event) => {
    if (!activeRow) return;
    const delta = event.clientX - startX;
    if (delta < -42) activeRow.classList.add('is-swiped');
    if (delta > 16) activeRow.classList.remove('is-swiped');
  });
  list.addEventListener('pointerup', () => { activeRow = null; });
  list.addEventListener('pointercancel', () => { activeRow = null; });
})();

// Feedback sliders on the home screen and feedback page.
(() => {
  document.querySelectorAll('[data-feedback-slider]').forEach((root) => {
    const slides = Array.from(root.querySelectorAll('[data-feedback-slide]'));
    const dotsWrap = root.querySelector('[data-feedback-dots]');
    const prev = root.querySelector('[data-feedback-prev]');
    const next = root.querySelector('[data-feedback-next]');
    if (!slides.length) return;
    let index = Math.max(0, slides.findIndex((slide) => slide.classList.contains('is-active')));

    function renderDots() {
      if (!dotsWrap) return;
      dotsWrap.innerHTML = '';
      slides.forEach((_, idx) => {
        const dot = document.createElement('button');
        dot.type = 'button';
        dot.setAttribute('aria-label', `Feedback ${idx + 1}`);
        dot.addEventListener('click', () => setSlide(idx));
        dotsWrap.appendChild(dot);
      });
    }

    function setSlide(nextIndex) {
      index = (nextIndex + slides.length) % slides.length;
      slides.forEach((slide, idx) => slide.classList.toggle('is-active', idx === index));
      if (dotsWrap) Array.from(dotsWrap.children).forEach((dot, idx) => dot.classList.toggle('is-active', idx === index));
    }

    renderDots();
    setSlide(index);
    prev?.addEventListener('click', () => setSlide(index - 1));
    next?.addEventListener('click', () => setSlide(index + 1));
    if (slides.length > 1) {
      setInterval(() => {
        if (!document.hidden) setSlide(index + 1);
      }, 4500);
    }
  });
})();
