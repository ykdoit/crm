<script setup lang="ts">
withDefaults(
  defineProps<{
    open: boolean
    title: string
    width?: string
  }>(),
  { width: '640px' },
)
const emit = defineEmits<{ (e: 'close'): void }>()
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-mask" @click.self="emit('close')">
      <div class="modal-box" :style="{ maxWidth: width }" role="dialog" aria-modal="true" :aria-label="title">
        <header class="modal-head">
          <h3>{{ title }}</h3>
          <button type="button" class="icon-btn" aria-label="关闭" @click="emit('close')">×</button>
        </header>
        <div class="modal-body"><slot /></div>
        <footer v-if="$slots.footer" class="modal-foot"><slot name="footer" /></footer>
      </div>
    </div>
  </Teleport>
</template>
