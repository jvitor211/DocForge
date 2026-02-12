/* ═══════════════════════════════════════════════
   DocForge — Interactive JavaScript
   ═══════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {

  // ── NAVBAR SCROLL ──
  const navbar = document.getElementById('navbar');
  let lastScroll = 0;

  window.addEventListener('scroll', () => {
    const currentScroll = window.scrollY;
    if (currentScroll > 50) {
      navbar.classList.add('scrolled');
    } else {
      navbar.classList.remove('scrolled');
    }
    lastScroll = currentScroll;
  }, { passive: true });

  // ── MOBILE MENU TOGGLE ──
  const mobileToggle = document.getElementById('mobileToggle');
  if (mobileToggle) {
    mobileToggle.addEventListener('click', () => {
      const navLinks = document.querySelector('.nav-links');
      const navActions = document.querySelector('.nav-actions');
      navLinks.classList.toggle('mobile-open');
      navActions.classList.toggle('mobile-open');
    });
  }

  // ── CODE TABS ──
  const codeTabs = document.querySelectorAll('.code-tab');
  codeTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const tabName = tab.getAttribute('data-tab');
      const parent = tab.closest('.code-window');

      // Deactivate all tabs
      parent.querySelectorAll('.code-tab').forEach(t => t.classList.remove('active'));
      parent.querySelectorAll('.code-content').forEach(c => c.classList.remove('active'));

      // Activate selected
      tab.classList.add('active');
      const targetContent = parent.querySelector(`#tab-${tabName}`);
      if (targetContent) {
        targetContent.classList.add('active');
      }
    });
  });

  // ── FORMAT TABS (Formatos Suportados) ──
  const formatTabs = document.querySelectorAll('.format-tab');
  formatTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const format = tab.getAttribute('data-format');

      // Deactivate all
      document.querySelectorAll('.format-tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.format-example').forEach(e => e.classList.remove('active'));

      // Activate selected
      tab.classList.add('active');
      const target = document.getElementById(`format-${format}`);
      if (target) {
        target.classList.add('active');
      }
    });
  });

  // ── SCROLL ANIMATIONS ──
  const animateElements = document.querySelectorAll('[data-animate]');

  const observerOptions = {
    root: null,
    rootMargin: '0px 0px -80px 0px',
    threshold: 0.1
  };

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const delay = entry.target.getAttribute('data-delay') || 0;
        setTimeout(() => {
          entry.target.classList.add('visible');
        }, parseInt(delay));
        observer.unobserve(entry.target);
      }
    });
  }, observerOptions);

  animateElements.forEach(el => observer.observe(el));

  // ── COUNTER ANIMATION ──
  const counters = document.querySelectorAll('[data-count]');

  const counterObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const target = parseInt(entry.target.getAttribute('data-count'));
        animateCounter(entry.target, target);
        counterObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.5 });

  counters.forEach(counter => counterObserver.observe(counter));

  function animateCounter(element, target) {
    const duration = 2000;
    const start = 0;
    const increment = target / (duration / 16);
    let current = start;

    const timer = setInterval(() => {
      current += increment;
      if (current >= target) {
        current = target;
        clearInterval(timer);
      }
      element.textContent = Math.floor(current);
    }, 16);
  }

  // ── COPY BUTTON ──
  const copyBtn = document.getElementById('copyBtn');
  if (copyBtn) {
    copyBtn.addEventListener('click', () => {
      navigator.clipboard.writeText('pip install docforge').then(() => {
        const originalText = copyBtn.textContent;
        copyBtn.textContent = '✅';
        setTimeout(() => {
          copyBtn.textContent = originalText;
        }, 2000);
      }).catch(() => {
        // Fallback
        const textArea = document.createElement('textarea');
        textArea.value = 'pip install docforge';
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
        const originalText = copyBtn.textContent;
        copyBtn.textContent = '✅';
        setTimeout(() => {
          copyBtn.textContent = originalText;
        }, 2000);
      });
    });
  }

  // ── SMOOTH SCROLL FOR ANCHOR LINKS ──
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
      const targetId = this.getAttribute('href');
      if (targetId === '#') return;

      e.preventDefault();
      const target = document.querySelector(targetId);
      if (target) {
        const navHeight = navbar.offsetHeight;
        const targetPosition = target.getBoundingClientRect().top + window.scrollY - navHeight - 20;
        window.scrollTo({
          top: targetPosition,
          behavior: 'smooth'
        });
      }
    });
  });

  // ── PARTICLE EFFECT ON HERO (subtle floating dots) ──
  const heroBg = document.querySelector('.hero-bg');
  if (heroBg) {
    for (let i = 0; i < 20; i++) {
      const particle = document.createElement('div');
      particle.style.cssText = `
        position: absolute;
        width: ${Math.random() * 3 + 1}px;
        height: ${Math.random() * 3 + 1}px;
        background: rgba(59, 130, 246, ${Math.random() * 0.3 + 0.1});
        border-radius: 50%;
        left: ${Math.random() * 100}%;
        top: ${Math.random() * 100}%;
        animation: float ${Math.random() * 6 + 4}s ease-in-out infinite;
        animation-delay: ${Math.random() * 4}s;
        pointer-events: none;
      `;
      heroBg.appendChild(particle);
    }
  }

  // ── TILT ON FEATURE CARDS (subtle 3D effect) ──
  const tiltCards = document.querySelectorAll('.feature-card, .price-card, .arch-card');

  tiltCards.forEach(card => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const centerX = rect.width / 2;
      const centerY = rect.height / 2;
      const rotateX = (y - centerY) / centerY * -3;
      const rotateY = (x - centerX) / centerX * 3;

      card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateY(-4px)`;
    });

    card.addEventListener('mouseleave', () => {
      card.style.transform = '';
    });
  });

  // ── TYPING EFFECT FOR GRADIENT TEXT (optional visual flair) ──
  const gradientTexts = document.querySelectorAll('.hero-title .gradient-text');
  gradientTexts.forEach(text => {
    text.style.backgroundSize = '200% auto';
    text.style.animation = 'shimmer 3s linear infinite';
  });
});
