<script setup lang="ts">
import { currentTheme, setTheme, themeOptions, type ThemeKey } from '../theme'

function onChange(event: Event) {
  setTheme((event.target as HTMLSelectElement).value as ThemeKey)
}
</script>

<template>
  <label class="theme-switcher">
    <span>风格</span>
    <select class="theme-select" :value="currentTheme" aria-label="界面风格" @change="onChange">
      <option v-for="item in themeOptions" :key="item.key" :value="item.key">{{ item.label }}</option>
    </select>
  </label>
</template>

<style scoped>
.theme-switcher {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text-3);
  font-size: 12px;
  white-space: nowrap;
}
.theme-select {
  height: 28px;
  padding: 2px 24px 2px 8px;
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  background-color: var(--surface);
  color: var(--text);
  font-family: inherit;
  font-size: 12px;
  outline: none;
  cursor: pointer;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 24 24' fill='none' stroke='%236b7a90' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 7px center;
}
</style>
