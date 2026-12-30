<template>
  <div class="vector-app" :lang="layout?.site?.lang" :dir="layout?.site?.dir || 'ltr'">
    <div class="vector-header-container">
      <header class="vector-header mw-header no-font-mode-scale">
        <div class="vector-header-start">
          <button
            class="vector-main-menu-button"
            type="button"
            aria-label="Menú principal"
            :aria-expanded="menuOpen"
            @click="menuOpen = !menuOpen"
          >
            <svg aria-hidden="true" viewBox="0 0 20 20" width="20" height="20"><path d="M2 4h16v1.5H2zm0 5.25h16v1.5H2zm0 5.25h16V16H2z" fill="currentColor" /></svg>
          </button>
          <a class="mw-logo" :href="layout?.site?.mainPageUrl || '/doc/Main_Page'">
            <img v-if="logoIcon" class="mw-logo-icon" :src="logoIcon" alt="" aria-hidden="true" height="50" width="50">
            <span class="mw-logo-container skin-invert">
              <img v-if="logoWordmark" class="mw-logo-wordmark" :src="logoWordmark" :alt="layout?.site?.name || 'Funding.wiki'">
              <strong v-else class="mw-logo-wordmark">{{ layout?.site?.name || 'Funding.wiki' }}</strong>
            </span>
          </a>
        </div>

        <div class="vector-header-end">
          <nav class="vector-user-links vector-user-links-main" aria-label="Herramientas personales">
            <details v-if="personalMenuItems.length" class="vector-user-menu">
              <summary aria-label="Herramientas personales">
                <svg aria-hidden="true" viewBox="0 0 20 20" width="20" height="20"><path d="M10 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm0 1.5c-3.1 0-5.5 1.65-5.5 3.7V17h11v-1.8c0-2.05-2.4-3.7-5.5-3.7Z" fill="currentColor" /></svg>
                <span>{{ layout?.user?.name || 'Cuenta' }}</span>
              </summary>
              <ul><li v-for="item in personalMenuItems" :key="item.value"><a :href="item.url">{{ item.label }}</a></li></ul>
            </details>
          </nav>
        </div>
      </header>
    </div>

    <div class="mw-page-container">
      <div class="mw-page-container-inner">
        <div v-if="menuOpen && layout?.sidebar?.length" class="vector-column-start">
          <div class="vector-main-menu-container">
            <div id="mw-navigation">
              <nav id="mw-panel" class="vector-main-menu-landmark" aria-label="Navegación del sitio">
                <div id="vector-main-menu-pinned-container" class="vector-pinnable-element">
                  <div class="vector-main-menu">
                    <section
                      v-for="section in layout.sidebar"
                      :id="`p-${section.id}`"
                      :key="section.id"
                      class="vector-menu mw-portlet"
                    >
                      <h3 class="vector-menu-heading">{{ section.label }}</h3>
                      <div class="vector-menu-content">
                        <ul class="vector-menu-content-list">
                          <li v-for="(item, index) in section.items" :key="item.key || item.id || index" class="mw-list-item">
                            <a :href="item.href || '#'" :title="item.title"><span>{{ item.text || item.key }}</span></a>
                          </li>
                        </ul>
                      </div>
                    </section>
                  </div>
                </div>
              </nav>
            </div>
          </div>
        </div>

        <div class="mw-content-container">
          <main id="content" class="mw-body">
            <div id="bodyContent" class="vector-body">
              <router-view />
            </div>
          </main>
        </div>

        <div class="mw-footer-container">
          <footer id="footer" class="mw-footer" v-if="layout?.footer">
            <div v-if="layout.footer.info?.length" id="footer-info" class="mw-footer-content">
              <ul class="mw-footer-content-list">
                <li v-for="(item, index) in layout.footer.info" :key="item.key || item.id || index" class="mw-footer-info">
                  <span v-if="item.html" v-html="item.html"></span>
                  <a v-else-if="item.href" :href="item.href">{{ item.text || item.key }}</a>
                  <span v-else>{{ item.text || item.key }}</span>
                </li>
              </ul>
            </div>
            <div v-if="layout.footer.places?.length" id="footer-places" class="mw-footer-content">
              <ul class="mw-footer-content-list">
                <li v-for="(item, index) in layout.footer.places" :key="item.key || item.id || index" class="mw-footer-places">
                  <a v-if="item.href" :href="item.href">{{ item.text || item.key }}</a>
                  <span v-else-if="item.html" v-html="item.html"></span>
                </li>
              </ul>
            </div>
            <div v-if="layout.footer.icons?.length" id="footer-icons" class="mw-footer-content">
              <ul class="mw-footer-content-list">
                <li v-for="(icon, index) in layout.footer.icons" :key="`${icon.block}-${icon.name}-${index}`" class="mw-footer-icons">
                  <a v-if="icon.src && icon.url" :href="icon.url"><img :src="icon.src" :alt="icon.alt || icon.name" :width="icon.width" :height="icon.height"></a>
                  <img v-else-if="icon.src" :src="icon.src" :alt="icon.alt || icon.name" :width="icon.width" :height="icon.height">
                  <span v-else-if="icon.html" v-html="icon.html"></span>
                </li>
              </ul>
            </div>
          </footer>
        </div>
      </div>
    </div>
    <div v-if="error" class="cdx-message cdx-message--error" role="alert">
      <div class="cdx-message__content">
        No se pudo cargar la navegación de MediaWiki: {{ error.message }}
        <button type="button" :disabled="mediaWikiLayout.loading.value" @click="retryLayout">Reintentar</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, provide, ref } from 'vue'
import { MEDIAWIKI_LAYOUT_KEY, useMediaWikiLayout } from './composables/useMediaWikiLayout'

const mediaWikiLayout = useMediaWikiLayout()
const { layout, error } = mediaWikiLayout
const menuOpen = ref(false)

const logoIcon = computed(() => {
  const icon = layout.value?.logo?.icon || layout.value?.logo?.['1x']
  return typeof icon === 'string' ? icon : icon?.src
})
const logoWordmark = computed(() => {
  const wordmark = layout.value?.logo?.wordmark
  return typeof wordmark === 'string' ? wordmark : wordmark?.src
})
const personalMenuItems = computed(() => (layout.value?.personal || [])
  .filter(item => item.href && (item.text || item.key))
  .map((item, index) => ({
    value: item.key || item.id || index,
    label: item.text || item.key || '',
    url: item.href,
  })))

provide(MEDIAWIKI_LAYOUT_KEY, mediaWikiLayout)
function retryLayout() {
  void mediaWikiLayout.load().catch(() => {})
}
onMounted(() => {
  document.body.classList.add('skin-vector', 'skin-vector-2022', 'skin--responsive')
  void mediaWikiLayout.load().catch(() => {})
})
</script>
