import type { OptionItem } from './api'

export const leadStatusMap: Record<string, { label: string; tone: string }> = {
  new: { label: '新线索', tone: 'blue' },
  following: { label: '跟进中', tone: 'amber' },
  converted: { label: '已转客户', tone: 'green' },
  invalid: { label: '无效线索', tone: 'gray' },
}

export const stageMap: Record<string, { label: string; tone: string }> = {
  initial: { label: '初步接触', tone: 'gray' },
  requirement: { label: '需求确认', tone: 'blue' },
  proposal: { label: '方案报价', tone: 'indigo' },
  negotiation: { label: '商务谈判', tone: 'amber' },
  won: { label: '赢单', tone: 'green' },
  lost: { label: '输单', tone: 'red' },
}

export const contractStatusMap: Record<string, { label: string; tone: string }> = {
  draft: { label: '草稿', tone: 'gray' },
  active: { label: '执行中', tone: 'blue' },
  completed: { label: '已完成', tone: 'green' },
  terminated: { label: '已终止', tone: 'red' },
}

export const paymentStatusMap: Record<string, { label: string; tone: string }> = {
  pending: { label: '待回款', tone: 'amber' },
  overdue: { label: '已逾期', tone: 'red' },
  paid: { label: '已回款', tone: 'green' },
}

export const customerLevelMap: Record<string, { label: string; tone: string }> = {
  key: { label: '重点客户', tone: 'red' },
  normal: { label: '普通客户', tone: 'blue' },
  potential: { label: '潜在客户', tone: 'amber' },
}

export const followMethodMap: Record<string, string> = {
  phone: '电话',
  wechat: '微信',
  visit: '上门拜访',
  email: '邮件',
  other: '其他',
}

export function statusLabel(map: Record<string, { label: string }>, value?: string | null): string {
  if (!value) return '-'
  return map[value]?.label || value
}

export function statusTone(map: Record<string, { tone: string }>, value?: string | null): string {
  if (!value) return 'gray'
  return map[value]?.tone || 'gray'
}

export function fmtDate(value?: string | null): string {
  if (!value) return '-'
  return String(value).slice(0, 10)
}

export function fmtDateTime(value?: string | null): string {
  if (!value) return '-'
  return String(value).replace('T', ' ').slice(0, 16)
}

export function fmtMoney(value?: number | string | null): string {
  const num = Number(value || 0)
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function fmtMoneyCompact(value?: number | string | null): string {
  const num = Number(value || 0)
  if (Math.abs(num) >= 10000) return `¥${(num / 10000).toLocaleString('zh-CN', { maximumFractionDigits: 2 })} 万`
  return fmtMoney(num)
}

export function toDateTimeInput(value?: string | null): string {
  if (!value) return ''
  return String(value).slice(0, 16)
}

export function optionLabel(options: OptionItem[] | undefined, value?: string | null): string {
  if (!value) return '-'
  return options?.find((item) => item.value === value)?.label || value
}

export function truncate(value?: string | null, length = 40): string {
  const text = String(value || '')
  return text.length > length ? `${text.slice(0, length)}…` : text
}
