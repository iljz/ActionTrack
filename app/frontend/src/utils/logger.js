/**
 * Lightweight debug logger for Ball Tracker frontend.
 * Logs are prefixed with a tag and include timestamps.
 * Set localStorage.debug = 'true' to enable in production builds.
 */

const LOG_LEVELS = { DEBUG: 0, INFO: 1, WARN: 2, ERROR: 3 }

function isEnabled() {
  // Always enabled in dev; in prod, check localStorage
  if (import.meta.env.DEV) return true
  try {
    return localStorage.getItem('debug') === 'true'
  } catch {
    return false
  }
}

function timestamp() {
  return new Date().toISOString().slice(11, 23) // HH:mm:ss.SSS
}

function fmt(tag, level, msg, data) {
  const prefix = `[${timestamp()}] [${level}] [${tag}]`
  return data !== undefined ? [prefix, msg, data] : [prefix, msg]
}

export function createLogger(tag) {
  return {
    debug(msg, data) {
      if (isEnabled()) console.debug(...fmt(tag, 'DEBUG', msg, data))
    },
    info(msg, data) {
      if (isEnabled()) console.info(...fmt(tag, 'INFO', msg, data))
    },
    warn(msg, data) {
      console.warn(...fmt(tag, 'WARN', msg, data))
    },
    error(msg, data) {
      console.error(...fmt(tag, 'ERROR', msg, data))
    },
  }
}
