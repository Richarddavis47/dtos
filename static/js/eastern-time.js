// Labels only. Sorting, expiry and eligibility use the original observation.
(() => {
  const format = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/New_York', month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', hourCycle: 'h23', minute: '2-digit', timeZoneName: 'short',
  });
  window.dtosEasternTime = value => {
    const raw = typeof value === 'string' ? value.trim() : '';
    const day = raw.slice(0, 10);
    const check = new Date(day + 'T00:00:00Z');
    if (!Number.isFinite(check.getTime()) || check.toISOString().slice(0, 10) !== day) return 'Time not recorded';
    if (raw === day) return day;
    if (!/^\d{4}-\d{2}-\d{2}[T ]([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?(Z|[+-]\d{2}:?\d{2}| UTC)?$/.test(raw)) return 'Time not recorded';
    if (!/(Z|[+-]\d{2}:?\d{2}| UTC)$/.test(raw)) return raw.replace('T', ' ') + ' (timezone not recorded)';
    const instant = new Date(raw.replace(/ UTC$/, 'Z').replace(' ', 'T'));
    return Number.isFinite(instant.getTime()) ? format.format(instant) : 'Time not recorded';
  };
})();
