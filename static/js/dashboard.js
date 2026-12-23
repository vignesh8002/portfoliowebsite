/* Dashboard enhancements: mobile sidebar + accessible confirm dialogs.
   Everything works without JavaScript (links navigate to confirm pages). */
(function () {
  'use strict';

  /* ---- Mobile sidebar ---------------------------------------------------- */
  var toggle = document.querySelector('[data-dashboard-toggle]');
  var sidebar = document.querySelector('[data-dashboard-sidebar]');
  var backdrop = document.querySelector('[data-dashboard-backdrop]');

  function setSidebar(open) {
    if (!sidebar || !toggle) return;
    sidebar.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    if (backdrop) backdrop.hidden = !open;
  }

  if (toggle && sidebar) {
    toggle.addEventListener('click', function () {
      setSidebar(!sidebar.classList.contains('is-open'));
    });
    if (backdrop) {
      backdrop.addEventListener('click', function () { setSidebar(false); });
    }
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && sidebar.classList.contains('is-open')) {
        setSidebar(false);
        toggle.focus();
      }
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth >= 720) setSidebar(false);
    });
  }

  /* ---- Confirmation dialogs (native <dialog>) ----------------------------- */
  document.querySelectorAll('[data-confirm-open]').forEach(function (trigger) {
    trigger.addEventListener('click', function (event) {
      var dialog = document.getElementById(trigger.getAttribute('data-confirm-open'));
      if (dialog && typeof dialog.showModal === 'function') {
        event.preventDefault();
        dialog.showModal();
        var cancel = dialog.querySelector('[data-confirm-close]');
        if (cancel) cancel.focus();
      }
      /* Without dialog support the link navigates to the confirm page. */
    });
  });

  document.querySelectorAll('[data-confirm-dialog]').forEach(function (dialog) {
    dialog.querySelectorAll('[data-confirm-close]').forEach(function (button) {
      button.addEventListener('click', function () {
        dialog.close();
      });
    });
  });
})();
