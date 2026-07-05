// Dark/light theme persistence. The palette lives in App.css under
// :root (light, default) and :root[data-theme='dark']. The pre-paint script in
// index.html applies the saved theme; here we just flip + persist it at runtime.

const THEME_KEY = 'satyacheck_theme'

export function getInitialTheme() {
  const saved = localStorage.getItem(THEME_KEY)
  if (saved === 'light' || saved === 'dark') return saved
  return 'light' // light is the default per the design
}

export function applyTheme(theme) {
  document.documentElement.dataset.theme = theme
  localStorage.setItem(THEME_KEY, theme)
}
