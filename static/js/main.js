/* Progressive enhancements only: the site works without JavaScript. */
(function () {
  'use strict';

  var root = document.documentElement;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  var finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');

  function motionAllowed() {
    return !reduceMotion.matches;
  }

  function onMediaChange(query, handler) {
    if (query.addEventListener) query.addEventListener('change', handler);
    else if (query.addListener) query.addListener(handler);
  }

  /* ---- Mobile navigation ------------------------------------------------- */
  var header = document.querySelector('[data-site-header]');
  var toggle = document.querySelector('[data-nav-toggle]');
  var nav = document.getElementById('primary-nav');
  var desktop = window.matchMedia('(min-width: 1100px)');

  function setMenu(open) {
    if (!header || !toggle) return;
    header.dataset.open = open ? 'true' : 'false';
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
  }

  if (header && toggle && nav) {
    toggle.addEventListener('click', function () {
      setMenu(header.dataset.open !== 'true');
    });

    // Close the panel after choosing a destination.
    nav.addEventListener('click', function (event) {
      if (event.target.closest('a')) setMenu(false);
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && header.dataset.open === 'true') {
        setMenu(false);
        toggle.focus();
      }
    });

    document.addEventListener('click', function (event) {
      if (header.dataset.open === 'true' && !header.contains(event.target)) {
        setMenu(false);
      }
    });

    function onBreakpoint() {
      if (desktop.matches) setMenu(false);
    }
    onMediaChange(desktop, onBreakpoint);
  }

  /* ---- Header scrolled state + reading progress -------------------------- */
  var progressBar = document.querySelector('[data-scroll-progress]');
  var scrollTicking = false;

  function updateScrollUI() {
    scrollTicking = false;
    var y = window.scrollY || window.pageYOffset || 0;

    if (header) header.dataset.scrolled = y > 8 ? 'true' : 'false';

    if (progressBar) {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      var ratio = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;
      progressBar.style.transform = 'scaleX(' + ratio.toFixed(4) + ')';
    }
  }

  function requestScrollUpdate() {
    if (scrollTicking) return;
    scrollTicking = true;
    window.requestAnimationFrame(updateScrollUI);
  }

  window.addEventListener('scroll', requestScrollUpdate, { passive: true });
  window.addEventListener('resize', requestScrollUpdate);
  updateScrollUI();

  /* ---- Scroll spy: mark the section currently in view -------------------- */
  var links = Array.prototype.slice.call(document.querySelectorAll('[data-nav-link]'));
  var sections = links
    .map(function (link) {
      var id = (link.getAttribute('href') || '').split('#')[1];
      return id ? document.getElementById(id) : null;
    })
    .filter(Boolean);

  if (links.length && sections.length && 'IntersectionObserver' in window) {
    var lastId = sections[sections.length - 1].id;
    var visible = {};

    function setActive(activeId) {
      links.forEach(function (link) {
        var id = (link.getAttribute('href') || '').split('#')[1];
        if (activeId && id === activeId) link.setAttribute('aria-current', 'true');
        else link.removeAttribute('aria-current');
      });
    }

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          visible[entry.target.id] = entry.isIntersecting;
        });

        var activeId = null;
        sections.forEach(function (section) {
          if (!activeId && visible[section.id]) activeId = section.id;
        });

        // Short final section: when the page is scrolled to the very end it
        // might not reach the detection band, so prefer it explicitly.
        var atBottom =
          window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
        if (atBottom && !activeId) activeId = lastId;

        setActive(activeId);
      },
      { rootMargin: '-45% 0px -50% 0px', threshold: 0 }
    );

    sections.forEach(function (section) {
      observer.observe(section);
    });

    window.addEventListener(
      'scroll',
      function () {
        var atBottom =
          window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
        if (atBottom) setActive(lastId);
      },
      { passive: true }
    );
  }

  /* ---- Scroll reveal (progressive enhancement) --------------------------- */
  var REVEAL_STAGGER = 70;
  var REVEAL_MAX_STEPS = 4;
  var revealItems = Array.prototype.slice.call(document.querySelectorAll('.reveal'));

  if (revealItems.length && 'IntersectionObserver' in window && motionAllowed()) {
    root.classList.add('reveal-ready');

    var revealObserver = new IntersectionObserver(
      function (entries, revealObs) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          var el = entry.target;
          var parent = el.parentElement;
          var index = 0;

          if (parent) {
            var siblings = Array.prototype.filter.call(parent.children, function (child) {
              return child.classList.contains('reveal');
            });
            index = siblings.indexOf(el);
            if (index < 0) index = 0;
          }

          var delay = (index % REVEAL_MAX_STEPS) * REVEAL_STAGGER;
          if (delay) el.style.setProperty('--reveal-delay', delay + 'ms');

          el.classList.add('is-visible');
          revealObs.unobserve(el);
        });
      },
      { rootMargin: '0px 0px -8% 0px', threshold: 0.08 }
    );

    revealItems.forEach(function (el) {
      revealObserver.observe(el);
    });

    // Fast scrolling or anchor jumps can move an item past the viewport
    // between observer deliveries; reveal anything already above the fold
    // so content is never left hidden.
    var passedTicking = false;

    function revealPassed() {
      passedTicking = false;
      revealItems.forEach(function (el) {
        if (el.classList.contains('is-visible')) return;
        var rect = el.getBoundingClientRect();
        if (rect.bottom < -10) {
          el.classList.add('is-visible');
          revealObserver.unobserve(el);
        }
      });
    }

    window.addEventListener(
      'scroll',
      function () {
        if (passedTicking) return;
        passedTicking = true;
        window.requestAnimationFrame(revealPassed);
      },
      { passive: true }
    );
    revealPassed();

    // If reduced motion is enabled while the page is open, show everything.
    onMediaChange(reduceMotion, function () {
      if (!reduceMotion.matches) return;
      revealItems.forEach(function (el) {
        el.classList.add('is-visible');
      });
      revealObserver.disconnect();
      root.classList.remove('reveal-ready');
    });
  }

  /* ---- Hero chip: pointer-driven 3D tilt --------------------------------- */
  var chipScene = document.querySelector('[data-chip-scene]');

  if (chipScene && finePointer.matches && motionAllowed()) {
    var heroStage = chipScene.closest('.hero__stage') || chipScene;
    var tiltFrame = null;
    var tiltX = 0;
    var tiltY = 0;

    var applyTilt = function () {
      tiltFrame = null;
      chipScene.style.setProperty('--tx', tiltX.toFixed(3));
      chipScene.style.setProperty('--ty', tiltY.toFixed(3));
    };

    heroStage.addEventListener('pointermove', function (event) {
      if (!motionAllowed()) return;
      var rect = heroStage.getBoundingClientRect();
      if (!rect.width || !rect.height) return;

      var x = (event.clientX - rect.left) / rect.width - 0.5;
      var y = (event.clientY - rect.top) / rect.height - 0.5;
      tiltX = Math.max(-0.5, Math.min(0.5, x)) * 2;
      tiltY = Math.max(-0.5, Math.min(0.5, y)) * 2;

      chipScene.classList.add('is-tilting');
      if (!tiltFrame) tiltFrame = window.requestAnimationFrame(applyTilt);
    });

    heroStage.addEventListener('pointerleave', function () {
      tiltX = 0;
      tiltY = 0;
      chipScene.classList.remove('is-tilting');
      applyTilt();
    });

    onMediaChange(reduceMotion, function () {
      if (!reduceMotion.matches) return;
      chipScene.classList.remove('is-tilting');
      tiltX = 0;
      tiltY = 0;
      applyTilt();
    });
  }

  /* ---- Contact card: subtle pointer-driven 3D tilt ----------------------- */
  var tiltCards = Array.prototype.slice.call(document.querySelectorAll('[data-tilt-card]'));

  if (tiltCards.length && finePointer.matches && motionAllowed()) {
    tiltCards.forEach(function (card) {
      var cardFrame = null;
      var cardX = 0;
      var cardY = 0;

      var applyCardTilt = function () {
        cardFrame = null;
        card.style.setProperty('--tx', cardX.toFixed(3));
        card.style.setProperty('--ty', cardY.toFixed(3));
      };

      card.addEventListener('pointermove', function (event) {
        if (!motionAllowed()) return;
        var rect = card.getBoundingClientRect();
        if (!rect.width || !rect.height) return;

        var x = (event.clientX - rect.left) / rect.width - 0.5;
        var y = (event.clientY - rect.top) / rect.height - 0.5;
        cardX = Math.max(-0.5, Math.min(0.5, x)) * 2;
        cardY = Math.max(-0.5, Math.min(0.5, y)) * 2;

        card.classList.add('is-tilting');
        if (!cardFrame) cardFrame = window.requestAnimationFrame(applyCardTilt);
      });

      card.addEventListener('pointerleave', function () {
        cardX = 0;
        cardY = 0;
        card.classList.remove('is-tilting');
        applyCardTilt();
      });

      onMediaChange(reduceMotion, function () {
        if (!reduceMotion.matches) return;
        card.classList.remove('is-tilting');
        cardX = 0;
        cardY = 0;
        applyCardTilt();
      });
    });
  }

  /* ---- Pointer-following glow on cards ----------------------------------- */
  var glowCards = Array.prototype.slice.call(
    document.querySelectorAll(
      '.skill-group, .info-card, .project-card, .contact-card--email, .contact-channel'
    )
  );

  if (glowCards.length && finePointer.matches && motionAllowed()) {
    glowCards.forEach(function (card) {
      var glowFrame = null;
      var glowX = 50;
      var glowY = 0;

      var applyGlow = function () {
        glowFrame = null;
        card.style.setProperty('--mx', glowX.toFixed(1) + 'px');
        card.style.setProperty('--my', glowY.toFixed(1) + 'px');
      };

      card.addEventListener('pointermove', function (event) {
        if (!motionAllowed()) return;
        var rect = card.getBoundingClientRect();
        if (!rect.width || !rect.height) return;

        glowX = event.clientX - rect.left;
        glowY = event.clientY - rect.top;
        if (!glowFrame) glowFrame = window.requestAnimationFrame(applyGlow);
      });

      card.addEventListener('pointerleave', function () {
        glowX = 50;
        glowY = 0;
        applyGlow();
      });
    });
  }

  /* ---- Theme toggle (dark default; choice persisted in localStorage) ----- */
  var themeToggles = Array.prototype.slice.call(document.querySelectorAll('[data-theme-toggle]'));

  function syncThemeToggles() {
    var light = root.dataset.theme === 'light';
    themeToggles.forEach(function (btn) {
      btn.setAttribute('aria-pressed', light ? 'true' : 'false');
      btn.setAttribute('aria-label', light ? 'Switch to dark theme' : 'Switch to light theme');
    });
  }

  if (themeToggles.length) {
    syncThemeToggles();
    themeToggles.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var light = root.dataset.theme !== 'light';
        if (light) root.dataset.theme = 'light';
        else delete root.dataset.theme;
        try {
          localStorage.setItem('theme', light ? 'light' : 'dark');
        } catch (error) { /* storage unavailable: theme still applies for the visit */ }
        syncThemeToggles();
      });
    });
  }

  /* ---- Hero starfield: lightweight twinkling canvas particles -------------- */
  var starCanvas = document.querySelector('[data-starfield]');

  if (starCanvas) {
    var starCtx = starCanvas.getContext('2d');
    var starList = [];
    var starRunning = true;
    var starVisible = true;
    var STAR_COLORS = ['255,255,255', '167,139,250', '125,211,252'];

    function seedStars() {
      var rect = starCanvas.getBoundingClientRect();
      var count = Math.max(40, Math.min(170, Math.round((rect.width * rect.height) / 9000)));
      starList = [];
      for (var i = 0; i < count; i++) {
        starList.push({
          x: Math.random() * rect.width,
          y: Math.random() * rect.height,
          r: Math.random() * 1.4 + 0.4,
          phase: Math.random() * Math.PI * 2,
          speed: 0.4 + Math.random() * 1.1,
          color: STAR_COLORS[Math.floor(Math.random() * STAR_COLORS.length)],
          drift: Math.random() * 0.08 + 0.02
        });
      }
    }

    function sizeStars() {
      var rect = starCanvas.getBoundingClientRect();
      var dpr = Math.min(2, window.devicePixelRatio || 1);
      starCanvas.width = Math.max(1, Math.round(rect.width * dpr));
      starCanvas.height = Math.max(1, Math.round(rect.height * dpr));
      starCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
      seedStars();
    }

    function drawStars(time) {
      var rect = starCanvas.getBoundingClientRect();
      starCtx.clearRect(0, 0, rect.width, rect.height);
      var t = time / 1000;
      starList.forEach(function (star) {
        var alpha = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(star.phase + t * star.speed));
        star.y -= star.drift;
        if (star.y < -2) star.y = rect.height + 2;
        starCtx.beginPath();
        starCtx.arc(star.x, star.y, star.r, 0, Math.PI * 2);
        starCtx.fillStyle = 'rgba(' + star.color + ',' + alpha.toFixed(3) + ')';
        starCtx.fill();
      });
      if (starRunning) window.requestAnimationFrame(drawStars);
    }

    sizeStars();
    if (motionAllowed()) {
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            var nowVisible = entry.isIntersecting;
            if (nowVisible && !starVisible) {
              starVisible = true;
              starRunning = true;
              window.requestAnimationFrame(drawStars);
            } else if (!nowVisible) {
              starVisible = false;
              starRunning = false;
            }
          });
        }).observe(starCanvas);
      }
      window.requestAnimationFrame(drawStars);
    } else {
      starRunning = false;
      drawStars(0);
    }

    var starResizeTimer = null;
    window.addEventListener('resize', function () {
      if (starResizeTimer) window.clearTimeout(starResizeTimer);
      starResizeTimer = window.setTimeout(sizeStars, 120);
    });
  }

  /* ---- Certificate viewer modal ------------------------------------------ */
  var certModal = document.querySelector('[data-certificate-viewer-modal]');
  var certTriggers = Array.prototype.slice.call(document.querySelectorAll('[data-certificate-viewer]'));

  if (certModal && certTriggers.length) {
    var certTitle = certModal.querySelector('[data-certificate-title]');
    var certBody = certModal.querySelector('[data-certificate-body]');
    var certDownload = certModal.querySelector('[data-certificate-download]');
    var certCloseBtn = certModal.querySelector('[data-certificate-close]');
    var lastCertTrigger = null;

    function closeCertificate() {
      certModal.hidden = true;
      certBody.innerHTML = '';
      document.body.classList.remove('certificate-open');
      if (lastCertTrigger) lastCertTrigger.focus();
    }

    function openCertificate(trigger) {
      var url = trigger.getAttribute('href');
      if (!url) return;
      var title = trigger.getAttribute('data-title') || 'Certificate';
      lastCertTrigger = trigger;
      certTitle.textContent = title;
      certDownload.setAttribute('href', url);
      certBody.innerHTML = '';
      var cleanUrl = url.split('?')[0].split('#')[0].toLowerCase();
      var media;
      if (cleanUrl.endsWith('.pdf')) {
        media = document.createElement('iframe');
        media.setAttribute('title', title + ' (PDF)');
        media.setAttribute('loading', 'lazy');
      } else {
        media = document.createElement('img');
        media.setAttribute('alt', title);
      }
      media.setAttribute('src', url);
      certBody.appendChild(media);
      certModal.hidden = false;
      document.body.classList.add('certificate-open');
      if (certCloseBtn) certCloseBtn.focus();
    }

    certTriggers.forEach(function (trigger) {
      trigger.addEventListener('click', function (event) {
        event.preventDefault();
        openCertificate(trigger);
      });
    });

    certModal.querySelectorAll('[data-certificate-close]').forEach(function (el) {
      el.addEventListener('click', closeCertificate);
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !certModal.hidden) closeCertificate();
    });
  }

  /* ---- Magnetic buttons: subtle pull toward the pointer ------------------- */
  var magneticItems = Array.prototype.slice.call(document.querySelectorAll('[data-magnetic]'));

  if (magneticItems.length && finePointer.matches && motionAllowed()) {
    magneticItems.forEach(function (item) {
      var strength = parseFloat(item.getAttribute('data-magnetic')) || 0.16;
      var magnetFrame = null;
      var magnetX = 0;
      var magnetY = 0;

      var applyMagnet = function () {
        magnetFrame = null;
        item.style.setProperty('--mag-x', magnetX.toFixed(1) + 'px');
        item.style.setProperty('--mag-y', magnetY.toFixed(1) + 'px');
      };

      item.addEventListener('pointermove', function (event) {
        if (!motionAllowed() || event.pointerType === 'touch') return;
        var rect = item.getBoundingClientRect();
        if (!rect.width || !rect.height) return;

        var relX = event.clientX - (rect.left + rect.width / 2);
        var relY = event.clientY - (rect.top + rect.height / 2);
        magnetX = Math.max(-8, Math.min(8, relX * strength));
        magnetY = Math.max(-6, Math.min(6, relY * strength));

        item.classList.add('is-magnet-active');
        if (!magnetFrame) magnetFrame = window.requestAnimationFrame(applyMagnet);
      });

      item.addEventListener('pointerleave', function () {
        magnetX = 0;
        magnetY = 0;
        item.classList.remove('is-magnet-active');
        applyMagnet();
      });

      onMediaChange(reduceMotion, function () {
        if (!reduceMotion.matches) return;
        item.classList.remove('is-magnet-active');
        magnetX = 0;
        magnetY = 0;
        applyMagnet();
      });
    });
  }
})();
