/* Nexora — global behaviour */
(function () {
    'use strict';

    // Navbar shadow once scrolled
    const navbar = document.querySelector('.navbar');
    const onScroll = () => {
        if (!navbar) return;
        navbar.classList.toggle('navbar-scrolled', window.scrollY > 24);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    // Monthly / Yearly billing toggle (index pricing section + checkout page)
    const monthlyBtn = document.getElementById('monthlyBtn');
    const yearlyBtn = document.getElementById('yearlyBtn');
    if (monthlyBtn && yearlyBtn) {
        const setBilling = (cycle) => {
            const isMonthly = cycle === 'monthly';
            monthlyBtn.classList.toggle('active', isMonthly);
            yearlyBtn.classList.toggle('active', !isMonthly);
            monthlyBtn.setAttribute('aria-pressed', String(isMonthly));
            yearlyBtn.setAttribute('aria-pressed', String(!isMonthly));

            document.querySelectorAll('.price-value').forEach((el) => {
                el.textContent = isMonthly ? el.dataset.monthly : el.dataset.yearly;
            });
            document.querySelectorAll('.price-period').forEach((el) => {
                el.textContent = isMonthly ? '/month' : '/year';
            });

            const checkoutPrice = document.getElementById('checkoutPrice');
            if (checkoutPrice) {
                checkoutPrice.textContent = 'KES ' + (isMonthly ? checkoutPrice.dataset.monthly : checkoutPrice.dataset.yearly);
            }
            document.dispatchEvent(new CustomEvent('billing:changed', { detail: { cycle: cycle } }));
        };
        monthlyBtn.addEventListener('click', () => setBilling('monthly'));
        yearlyBtn.addEventListener('click', () => setBilling('yearly'));
    }

    // Highlight the active nav link based on the section in view
    const sections = ['home', 'about', 'how-it-works', 'pricing'];
    const navLinks = document.querySelectorAll('.navbar .nav-link');
    if ('IntersectionObserver' in window && navLinks.length) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                navLinks.forEach((link) => {
                    link.classList.toggle('active', link.getAttribute('href').endsWith('#' + entry.target.id));
                });
            });
        }, { rootMargin: '-40% 0px -55% 0px' });
        sections.forEach((id) => {
            const el = document.getElementById(id);
            if (el) observer.observe(el);
        });
    }
})();
