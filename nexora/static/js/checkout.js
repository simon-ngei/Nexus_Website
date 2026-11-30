/* Nexora — M-Pesa STK Push checkout flow */
(function () {
    'use strict';

    const card = document.getElementById('checkoutCard');
    if (!card) return;

    const stkUrl = card.dataset.stkUrl;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')
        ? document.querySelector('[name=csrfmiddlewaretoken]').value
        : getCookie('csrftoken');

    const els = {
        stepPlan: document.getElementById('stepPlan'),
        stepWaiting: document.getElementById('stepWaiting'),
        stepSuccess: document.getElementById('stepSuccess'),
        stepFailed: document.getElementById('stepFailed'),
        phone: document.getElementById('mpesaPhone'),
        payBtn: document.getElementById('payBtn'),
        payError: document.getElementById('payError'),
        waitingPhone: document.getElementById('waitingPhone'),
        waitingAmount: document.getElementById('waitingAmount'),
        waitingBar: document.getElementById('waitingBar'),
        checkNowBtn: document.getElementById('checkNowBtn'),
        successReceipt: document.getElementById('successReceipt'),
        failedReason: document.getElementById('failedReason'),
        retryBtn: document.getElementById('retryBtn'),
        monthlyBtn: document.getElementById('monthlyBtn'),
        yearlyBtn: document.getElementById('yearlyBtn'),
    };

    let checkoutRequestId = null;
    let pollTimer = null;
    let waitTimer = null;

    function getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) return parts.pop().split(';').shift();
        return '';
    }

    function getBilling() {
        return els.yearlyBtn && els.yearlyBtn.classList.contains('active') ? 'yearly' : 'monthly';
    }

    function show(step) {
        [els.stepPlan, els.stepWaiting, els.stepSuccess, els.stepFailed].forEach((s) => s.classList.add('d-none'));
        step.classList.remove('d-none');
    }

    function showError(message) {
        els.payError.textContent = message;
        els.payError.classList.remove('d-none');
    }

    function clearError() {
        els.payError.classList.add('d-none');
        els.payError.textContent = '';
    }

    function currentAmount() {
        const priceEl = document.getElementById('checkoutPrice');
        return priceEl ? priceEl.textContent.replace('KES ', '').trim() : '';
    }

    function startWaiting() {
        els.waitingPhone.textContent = els.phone.value.trim();
        els.waitingAmount.textContent = 'KES ' + currentAmount();
        show(els.stepWaiting);
        // Animate the progress bar over ~90s, the usual STK window
        els.waitingBar.style.transition = 'none';
        els.waitingBar.style.width = '100%';
        void els.waitingBar.offsetWidth;
        els.waitingBar.style.transition = 'width 90s linear';
        els.waitingBar.style.width = '0%';
    }

    function stopTimers() {
        if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
        if (waitTimer) { clearTimeout(waitTimer); waitTimer = null; }
    }

    async function post(url, data) {
        const resp = await fetch(url, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'X-Requested-With': 'XMLHttpRequest',
            },
            body: data,
        });
        let payload = {};
        try { payload = await resp.json(); } catch (e) { /* ignore */ }
        return { ok: resp.ok, status: resp.status, payload };
    }

    async function initiate() {
        clearError();
        els.payBtn.disabled = true;
        els.payBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Sending prompt…';

        const formData = new FormData();
        formData.append('phone', els.phone.value.trim());
        formData.append('billing', getBilling());

        try {
            const { ok, payload } = await post(stkUrl, formData);
            if (!ok || !payload.ok) {
                showError(payload.error || 'Could not start the payment. Please try again.');
                return;
            }
            checkoutRequestId = payload.checkout_request_id;
            startWaiting();
            pollTimer = setInterval(pollStatus, 4000);
            waitTimer = setTimeout(() => stopTimers(), 95 * 1000);
        } catch (err) {
            showError('Network error. Check your connection and try again.');
        } finally {
            els.payBtn.disabled = false;
            els.payBtn.innerHTML = '<i class="bi bi-phone"></i> Pay with M-Pesa';
        }
    }

    async function pollStatus() {
        if (!checkoutRequestId) return;
        try {
            const resp = await fetch(`/payments/status/${checkoutRequestId}/`, {
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
            });
            if (!resp.ok) return;
            const data = await resp.json();
            handleStatus(data);
        } catch (err) { /* transient — keep polling */ }
    }

    async function checkNow() {
        if (!checkoutRequestId) return;
        els.checkNowBtn.disabled = true;
        try {
            const { payload } = await post(`/payments/status/${checkoutRequestId}/query/`, new FormData());
            if (payload && payload.status) handleStatus(payload);
            else if (payload && payload.error) showError(payload.error);
        } finally {
            els.checkNowBtn.disabled = false;
        }
    }

    function handleStatus(data) {
        if (data.status === 'success') {
            stopTimers();
            els.successReceipt.textContent = data.receipt || 'Confirmed';
            show(els.stepSuccess);
        } else if (data.status === 'failed' || data.status === 'cancelled') {
            stopTimers();
            els.failedReason.textContent = data.description || (data.status === 'cancelled'
                ? 'You cancelled the prompt on your phone.'
                : 'The payment could not be completed.');
            show(els.stepFailed);
        }
    }

    els.payBtn.addEventListener('click', initiate);
    els.checkNowBtn.addEventListener('click', checkNow);
    els.retryBtn.addEventListener('click', () => { show(els.stepPlan); });
    els.phone.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); initiate(); }
    });
})();
