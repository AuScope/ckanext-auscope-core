(function () {
  'use strict';

  if (!window.AirDatepicker || !HTMLElement.prototype.showPopover) return;

  const modes = ['days', 'months', 'years'];
  const lengths = { days: 10, months: 7, years: 4 };
  const units = { day: 'days', month: 'months', year: 'years' };
  const monthName = new Intl.DateTimeFormat('en-AU', { month: 'long' });
  const dayLabel = new Intl.DateTimeFormat('en-AU', { dateStyle: 'full' });
  const locale = {
    days: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
    daysShort: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
    daysMin: ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'],
    months: ['January', 'February', 'March', 'April', 'May', 'June',
      'July', 'August', 'September', 'October', 'November', 'December'],
    monthsShort: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    firstDay: 1
  };

  function localDate(year, month, day) {
    const date = new Date(2000, 0, 1, 12);
    date.setFullYear(year, month, day);
    return date;
  }

  function formatDate(date, mode) {
    return [
      String(date.getFullYear()).padStart(4, '0'),
      String(date.getMonth() + 1).padStart(2, '0'),
      String(date.getDate()).padStart(2, '0')
    ].join('-').slice(0, lengths[mode]);
  }

  function parseDate(value) {
    const match = /^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$/.exec(value);
    if (!match || Number(match[1]) === 0) return null;
    const [, year, month, day] = match;
    const mode = day ? 'days' : month ? 'months' : 'years';
    const date = localDate(Number(year), Number(month || 1) - 1, Number(day || 1));
    return formatDate(date, mode) === value ? { date, mode } : null;
  }

  let active;

  function openCalendar(control, trigger) {
    const input = control.querySelector('input');
    if (input.matches(':disabled, [readonly]')) return;

    const savedValue = input.value.trim();
    const existing = parseDate(savedValue);
    let mode = existing ? existing.mode : 'days';
    const popup = control.querySelector('template').content.firstElementChild.cloneNode(true);
    const period = popup.querySelector('[data-period]');
    const previous = popup.querySelector('[data-step="prev"]');
    const next = popup.querySelector('[data-step="next"]');
    const clear = popup.querySelector('[data-clear]');
    clear.hidden = clear.hidden || input.required;
    control.append(popup);

    function cells() {
      return Array.from(popup.querySelectorAll(
        '.air-datepicker-body:not(.-hidden-) [data-calendar-cell]:not(.-disabled-)'
      ));
    }

    function focusCell(cell, moveFocus) {
      cells().forEach((item) => { item.tabIndex = item === cell ? 0 : -1; });
      if (cell && moveFocus) cell.focus({ preventScroll: true });
    }

    function position() {
      if (!control.getClientRects().length) {
        close();
        return;
      }
      const rect = control.getBoundingClientRect();
      const gap = 4;
      const gutter = 8;
      const width = document.documentElement.clientWidth;
      const height = document.documentElement.clientHeight;
      const inlineStart = getComputedStyle(control).direction === 'rtl'
        ? rect.right - popup.offsetWidth : rect.left;
      popup.style.left = Math.max(gutter, Math.min(inlineStart, width - popup.offsetWidth - gutter)) + 'px';
      const below = rect.bottom + gap;
      const above = rect.top - popup.offsetHeight - gap;
      const top = below + popup.offsetHeight <= height - gutter || above < gutter ? below : above;
      popup.style.top = Math.max(gutter, Math.min(top, height - popup.offsetHeight - gutter)) + 'px';
    }

    function render() {
      const view = picker.currentView;
      const date = picker.viewDate;
      const year = date.getFullYear();
      const decade = Math.floor(year / 10) * 10;
      period.textContent = view === 'years' ? Math.max(1, decade) + '–' + (decade + 9)
        : view === 'months' ? String(year) : monthName.format(date) + ' ' + year;
      period.disabled = view === 'years';
      previous.disabled = view === 'years' ? decade === 0
        : year === 1 && (view === 'months' || date.getMonth() === 0);
      next.disabled = view === 'years' ? decade === 9990
        : year === 9999 && (view === 'months' || date.getMonth() === 11);
      const available = cells();
      const selected = available.find((cell) => cell.classList.contains('-selected-'));
      const current = available.find((cell) => cell.classList.contains('-current-'));
      focusCell(selected || current || available.find((cell) =>
        !cell.matches('.-other-month-, .-other-decade-')), false);
      if (popup.matches(':popover-open')) position();
    }

    const picker = new AirDatepicker(popup.querySelector('[data-calendar]'), {
      inline: true,
      locale,
      view: mode,
      minView: mode,
      startDate: existing ? existing.date : new Date(),
      selectOtherMonths: false,
      selectOtherYears: false,
      showOtherMonths: false,
      showOtherYears: false,
      onRenderCell({ date, cellType }) {
        const year = date.getFullYear();
        const value = formatDate(date, units[cellType]);
        const label = cellType === 'day' ? dayLabel.format(date)
          : cellType === 'month' ? monthName.format(date) + ' ' + year : value;
        const attrs = { role: 'button', tabindex: '-1', 'aria-label': label, 'data-calendar-cell': value };
        if (existing && savedValue === value) attrs['aria-current'] = 'true';
        const classes = year < 1 || year > 9999 ? '-disabled-' : (attrs['aria-current'] ? '-selected-' : '');
        return { classes, attrs };
      },
      onChangeView: () => render(),
      onChangeViewDate: () => queueMicrotask(() => {
        if (popup.matches(':popover-open')) render();
      })
    });

    function finish(value) {
      input.value = value;
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      close(true);
    }

    popup.addEventListener('click', (event) => {
      const button = event.target.closest('button');
      const cell = event.target.closest('[data-calendar-cell]:not(.-disabled-)');
      if (cell && picker.currentView === mode) {
        // The date belongs to the active precision, including when reselecting it.
        event.stopPropagation();
        finish(cell.dataset.calendarCell);
      } else if (cell) {
        // Air Datepicker drills down after this capture listener runs.
        queueMicrotask(() => {
          if (popup.matches(':popover-open')) focusCell(cells().find((item) => item.tabIndex === 0), true);
        });
      } else if (button?.dataset.view) {
        mode = button.dataset.view;
        picker.update({ minView: mode, view: mode });
        updateModes();
        render();
      } else if (button?.dataset.step) {
        picker[button.dataset.step]();
      } else if (button === period) {
        picker.up();
        if (period.disabled) focusCell(cells().find((item) => item.tabIndex === 0), true);
      } else if (button === clear) {
        finish('');
      } else if (button?.hasAttribute('data-close')) {
        close(true);
      }
    }, true);

    popup.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        close(true);
        return;
      }
      if (!event.target.hasAttribute('data-calendar-cell')) return;
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        event.target.click();
        return;
      }
      const columns = picker.currentView === 'days' ? 7 : 3;
      const offset = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns, ArrowDown: columns }[event.key];
      if (!offset) return;
      event.preventDefault();
      const available = cells();
      const nextCell = available[available.indexOf(event.target) + offset];
      if (nextCell) focusCell(nextCell, true);
    });

    function updateModes() {
      popup.querySelectorAll('[data-view]').forEach((button) => {
        button.setAttribute('aria-pressed', String(button.dataset.view === mode));
      });
    }

    const observer = new MutationObserver(position);

    function cleanup() {
      if (active?.popup !== popup) return;
      active = null;
      observer.disconnect();
      window.removeEventListener('resize', position);
      window.removeEventListener('scroll', position, true);
      trigger.setAttribute('aria-expanded', 'false');
      picker.destroy();
      popup.remove();
    }

    function close(restoreFocus) {
      if (popup.matches(':popover-open')) popup.hidePopover();
      cleanup();
      if (restoreFocus && trigger.isConnected) trigger.focus({ preventScroll: true });
    }

    active = { popup, trigger, close };
    popup.addEventListener('toggle', (event) => {
      if (event.newState === 'closed') cleanup();
    });
    trigger.setAttribute('aria-expanded', 'true');
    updateModes();
    popup.showPopover({ source: trigger });
    render();
    popup.querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
    window.addEventListener('resize', position);
    window.addEventListener('scroll', position, true);
    observer.observe(document.body, {
      childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'open']
    });
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-partial-date-toggle]');
    if (!trigger) return;
    if (active?.trigger === trigger && active.popup.matches(':popover-open')) {
      active.close(true);
      return;
    }
    if (active) active.close();
    openCalendar(trigger.closest('[data-auscope-partial-date]'), trigger);
  });

  document.addEventListener('focusin', (event) => {
    if (active && event.target !== active.trigger && !active.popup.contains(event.target)) active.close();
  });

  document.documentElement.classList.add('auscope-core-partial-date-enabled');
}());
