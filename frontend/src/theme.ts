import { ref } from 'vue'

export type ThemeKey = 'blue' | 'green' | 'warm' | 'dark'

export const themeOptions: { key: ThemeKey; label: string }[] = [
  { key: 'blue', label: '经典蓝白' },
  { key: 'green', label: '森系青绿' },
  { key: 'warm', label: '暖阳橙' },
  { key: 'dark', label: '暗夜科技' },
]

const validThemes = themeOptions.map((item) => item.key)
export const currentTheme = ref<ThemeKey>('blue')

export function setTheme(theme: ThemeKey): void {
  currentTheme.value = theme
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem('crm_theme', theme)
  } catch {
    // ignore storage errors
  }
}

export function initTheme(): void {
  let saved = ''
  try {
    saved = localStorage.getItem('crm_theme') || ''
  } catch {
    saved = ''
  }
  const theme = (validThemes.includes(saved as ThemeKey) ? saved : 'blue') as ThemeKey
  setTheme(theme)
}
