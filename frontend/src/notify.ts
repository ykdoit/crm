import { reactive } from 'vue'

export interface Notice {
  id: number
  text: string
  type: 'success' | 'error' | 'info'
}

export const notices = reactive<Notice[]>([])
let seq = 0

export function notify(text: string, type: Notice['type'] = 'success'): void {
  const id = ++seq
  notices.push({ id, text, type })
  setTimeout(() => {
    const index = notices.findIndex((item) => item.id === id)
    if (index >= 0) notices.splice(index, 1)
  }, 2800)
}
