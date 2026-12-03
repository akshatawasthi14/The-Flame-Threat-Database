export function dateLabel(value) {
  return value ? new Date(value).toLocaleString() : "Unknown";
}

export function localDateInput(value) {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}
