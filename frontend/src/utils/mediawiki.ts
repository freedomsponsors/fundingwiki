/** Build an absolute URL for a MediaWiki entry point such as api.php or load.php. */
export function mediaWikiUrl(script: string): URL {
  const baseUrl = import.meta.env.VITE_MEDIAWIKI_BASE_URL || '/w/'
  return new URL(script, new URL(baseUrl, window.location.origin))
}
