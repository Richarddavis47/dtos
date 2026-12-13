(() => {
  const format = new Intl.DateTimeFormat(undefined, {
    weekday: 'short', month: 'short', day: 'numeric',
    hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
  });
  for (const time of document.querySelectorAll('time[data-local-kickoff]')) {
    const instant = new Date(time.dateTime);
    if (Number.isFinite(instant.getTime())) time.textContent = format.format(instant);
  }
})();
