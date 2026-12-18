import { createApp } from 'vue'
import './style.css'

// Register only the Vuetify components used by the app instead of shipping the full library.
import { createVuetify } from 'vuetify'
import {
  VAlert, VBtn, VCard, VCardActions, VCardText, VCardTitle,
  VDialog, VForm, VIcon, VSelect, VSpacer, VTextarea, VTextField,
} from 'vuetify/components'

// The app only uses Element Plus' select and option controls.
import { ElOption, ElSelect } from 'element-plus'
import 'element-plus/es/components/select/style/css'
import 'element-plus/es/components/option/style/css'
import App from './App.vue'
import router from './router'

const vuetify = createVuetify({
  components: {
    VAlert, VBtn, VCard, VCardActions, VCardText, VCardTitle,
    VDialog, VForm, VIcon, VSelect, VSpacer, VTextarea, VTextField,
  },
})

const app = createApp(App)

// register global component
import ConfirmDialog from './components/common/ConfirmDialog.vue'
app.component('ConfirmDialog', ConfirmDialog)

app.component('ElOption', ElOption)
app.component('ElSelect', ElSelect)

async function showAppAfterCoreStyles() {
  const coreStyles = document.querySelector<HTMLLinkElement>('link[rel="preload"][as="style"][data-core-styles]')
  if (coreStyles) {
    await new Promise<void>((resolve) => {
      if (coreStyles.dataset.loaded === 'true') return resolve()
      coreStyles.addEventListener('load', () => resolve(), { once: true })
      coreStyles.addEventListener('error', () => resolve(), { once: true })
      coreStyles.rel = 'stylesheet'
      if (coreStyles.sheet) resolve()
    })
  }

  app.use(vuetify).use(router)
  await router.isReady()
  const earlyIssueDraft = (document.getElementById('initial-home-input') as HTMLTextAreaElement | null)?.value ?? ''
  app.provide('earlyIssueDraft', earlyIssueDraft)
  app.mount('#app')

  // Vector and Codex layout styles are non-critical for the initial home form.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const vectorStyles = document.createElement('link')
    vectorStyles.rel = 'stylesheet'
    const mediaWikiBaseUrl = import.meta.env.VITE_MEDIAWIKI_BASE_URL
    const loadUrl = new URL('load.php', new URL(mediaWikiBaseUrl, window.location.origin))
    loadUrl.search = new URLSearchParams({
      modules: 'skins.vector.styles|ext.LayoutExport.codex.styles',
      only: 'styles',
      skin: 'vector-2022',
    }).toString()
    vectorStyles.href = loadUrl.toString()
    vectorStyles.onerror = () => console.error('Could not load Vector 2022 styles from MediaWiki ResourceLoader.')
    document.head.appendChild(vectorStyles)
  }))
}

void showAppAfterCoreStyles()
