import { ref, type InjectionKey } from 'vue'

export const MEDIAWIKI_LAYOUT_PARTS = [
  'user',
  'personal',
  'sidebar',
  'footer',
  'logo',
  'site',
] as const

export type MediaWikiLayoutPart = typeof MEDIAWIKI_LAYOUT_PARTS[number]
export type LayoutLink = {
  key?: string
  id?: string
  text?: string
  href?: string
  title?: string
  class?: string
  icon?: string
  active?: boolean
  exists?: boolean
  html?: string
}
export type LayoutSidebarSection = { id: string; label: string; items: LayoutLink[] }
export type MediaWikiLayout = {
  user?: { registered: boolean; temp: boolean; name: string | null; id: number; options: Record<string, string | number> }
  personal?: LayoutLink[]
  sidebar?: LayoutSidebarSection[]
  footer?: {
    places: LayoutLink[]
    info: LayoutLink[]
    icons: Array<{ block: string; name: string; src?: string; url?: string; alt?: string; width?: string | number; height?: string | number; html?: string }>
  }
  logo?: Record<string, string | { src?: string; [key: string]: unknown }>
  site?: { name: string; mainPageUrl: string; scriptPath: string; apiUrl: string; articlePath: string; lang: string; dir: string; echo: boolean }
  raw?: Record<string, unknown>
}

const REQUEST_TIMEOUT_MS = 25_000
const MAX_REQUEST_ATTEMPTS = 2

function delay(milliseconds: number) {
  return new Promise(resolve => window.setTimeout(resolve, milliseconds))
}

/** Read the skin layout exposed by the MediaWiki LayoutExport action API. */
export function useMediaWikiLayout(options: { api?: string; title?: string | null } = {}) {
  const mediaWikiBaseUrl = import.meta.env.VITE_MEDIAWIKI_BASE_URL
  const api = options.api || new URL('api.php', new URL(mediaWikiBaseUrl, window.location.origin)).toString()
  const layout = ref<MediaWikiLayout | null>(null)
  const loading = ref(false)
  const error = ref<Error | null>(null)

  async function request(params: Record<string, string>) {
    const query = new URLSearchParams({ format: 'json', formatversion: '2', ...params })
    const url = `${api}${api.includes('?') ? '&' : '?'}${query}`
    let lastError: Error = new Error('Error de red desconocido')

    for (let attempt = 1; attempt <= MAX_REQUEST_ATTEMPTS; attempt++) {
      const controller = new AbortController()
      const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
      try {
        const response = await fetch(url, {
          credentials: 'include',
          signal: controller.signal,
        })
        const body = await response.text()
        const contentType = response.headers.get('content-type') || 'sin Content-Type'
        let data: { error?: { info?: string }; layout?: MediaWikiLayout; [key: string]: unknown }
        try {
          data = JSON.parse(body)
        } catch {
          const error = new Error(
            `MediaWiki devolvió HTTP ${response.status} (${contentType}) en ${response.url || url}; se esperaba JSON.`
          )
          if (!response.ok && response.status >= 500) throw Object.assign(error, { retryable: true })
          throw error
        }

        if (!response.ok) {
          const error = new Error(data.error?.info || `MediaWiki respondió HTTP ${response.status}.`)
          if (response.status === 429 || response.status >= 500) throw Object.assign(error, { retryable: true })
          throw error
        }
        if (data.error) throw new Error(data.error.info || 'MediaWiki rechazó la petición.')
        return data
      } catch (cause) {
        lastError = cause instanceof Error ? cause : new Error(String(cause))
        const retryable = Boolean((lastError as Error & { retryable?: boolean }).retryable) ||
          lastError.name === 'TypeError' || lastError.name === 'AbortError'
        if (!retryable || attempt === MAX_REQUEST_ATTEMPTS) break
        await delay(500 * attempt)
      } finally {
        window.clearTimeout(timeout)
      }
    }

    const detail = lastError.name === 'AbortError'
      ? `agotó el límite de ${REQUEST_TIMEOUT_MS / 1000} segundos`
      : lastError.message
    throw new Error(`No se pudo conectar con MediaWiki (${api}) tras ${MAX_REQUEST_ATTEMPTS} intentos: ${detail}`)
  }

  async function load(parts: MediaWikiLayoutPart[] = [...MEDIAWIKI_LAYOUT_PARTS], raw = false) {
    loading.value = true
    error.value = null
    try {
      const params: Record<string, string> = {
        action: 'layout',
        parts: parts.join('|'),
      }
      if (options.title) params.title = options.title
      if (raw) params.raw = '1'
      const result = await request(params)
      layout.value = { ...layout.value, ...result.layout }
      return layout.value
    } catch (cause) {
      error.value = cause instanceof Error ? cause : new Error(String(cause))
      throw error.value
    } finally {
      loading.value = false
    }
  }

  return { layout, loading, error, load }
}

export const MEDIAWIKI_LAYOUT_KEY: InjectionKey<ReturnType<typeof useMediaWikiLayout>> =
  Symbol('mediaWikiLayout')
