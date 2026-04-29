function parseTicketFromOptions(options = {}) {
  if (options.ticket) return options.ticket
  if (!options.scene) return ''
  try {
    const decoded = decodeURIComponent(options.scene)
    const params = new URLSearchParams(decoded)
    return params.get('ticket') || ''
  } catch {
    return ''
  }
}

module.exports = {
  parseTicketFromOptions,
}
