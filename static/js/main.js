/* Progressive enhancements only: the site works without JavaScript. */
(function () {
  'use strict';

  /* ---- Mobile navigation ------------------------------------------------- */
  var header = document.querySelector('[data-site-header]');
  var toggle = document.querySelector('[data-nav-toggle]');
  var nav = document.getElementById('primary-nav');
  var desktop = window.matchMedia('(min-width: 1000px)');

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
    if (desktop.addEventListener) desktop.addEventListener('change', onBreakpoint);
    else if (desktop.addListener) desktop.addListener(onBreakpoint);
  }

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
})();
