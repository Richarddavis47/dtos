(() => {
  const format = new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York',
    weekday: 'short', month: 'short', day: 'numeric',
    hour: 'numeric', hour12: true, minute: '2-digit', timeZoneName: 'short',
  });
  for (const time of document.querySelectorAll('time[data-local-kickoff]')) {
    if (!/(Z|[+-]\d{2}:\d{2})$/.test(time.dateTime)) continue;
    const instant = new Date(time.dateTime);
    if (Number.isFinite(instant.getTime())) time.textContent = format.format(instant);
  }
})();
