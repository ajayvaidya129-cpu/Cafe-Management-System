document.addEventListener("DOMContentLoaded", () => {
  const date = document.getElementById("booking-date");
  if (date) {
    const now = new Date();
    const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0,10);
    date.min = local;
  }
});
