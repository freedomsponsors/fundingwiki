import axios from 'axios'
import { getCookie } from './cookies'

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL, withCredentials: true })
let identityBootstrapPromise = null
api.interceptors.request.use(config => {
    config.headers['X-CSRFToken'] = getCookie('csrftoken')
    return config
})

async function post(url, data) {
    try {
        return (await api.post(url, data)).data
    } catch (error) {
        if (error?.response?.status !== 401) throw error

        if (!identityBootstrapPromise) {
            identityBootstrapPromise = createMediaWikiTemporaryAccount()
                .finally(() => { identityBootstrapPromise = null })
        }
        try {
            await identityBootstrapPromise
        } catch (bootstrapError) {
            bootstrapError.response = {
                status: 503,
                data: { error: bootstrapError.message }
            }
            throw bootstrapError
        }
        return (await api.post(url, data)).data
    }
}

async function createMediaWikiTemporaryAccount() {
    const mediaWikiBaseUrl = import.meta.env.VITE_MEDIAWIKI_BASE_URL
    const apiUrl = new URL('api.php', new URL(mediaWikiBaseUrl, window.location.origin)).toString()

    const mwRequest = async (method, values) => {
        const options = { method, credentials: 'include' }
        let url = apiUrl
        if (method === 'GET') {
            const query = new URLSearchParams(values)
            url += `${url.includes('?') ? '&' : '?'}${query.toString()}`
        } else {
            options.headers = { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' }
            options.body = new URLSearchParams(values)
        }
        const response = await fetch(url, options)
        const result = await response.json()
        if (!response.ok || result.error) {
            const message = result.error?.info || `MediaWiki API returned ${response.status}`
            throw new Error(message)
        }
        return result
    }

    const userResult = await mwRequest('GET', {
        action: 'query', meta: 'userinfo', format: 'json', formatversion: '2'
    })
    const currentUser = userResult.query?.userinfo
    if (currentUser && !currentUser.anon && currentUser.id) return

    // Reserve MediaWiki's own generated name in this browser session.
    await mwRequest('POST', {
        action: 'acquiretempusername', format: 'json', formatversion: '2'
    })

    const siteInfo = await mwRequest('GET', {
        action: 'query', meta: 'siteinfo', siprop: 'general', format: 'json', formatversion: '2'
    })
    const mainPage = siteInfo.query?.general?.mainpage
    if (!mainPage) throw new Error('MediaWiki did not report its main page')

    const pageResult = await mwRequest('GET', {
        action: 'query', prop: 'revisions', rvprop: 'ids|content', rvslots: 'main',
        titles: mainPage, format: 'json', formatversion: '2'
    })
    const page = pageResult.query?.pages?.[0]
    const revision = page?.revisions?.[0]
    const content = revision?.slots?.main?.content ?? revision?.slots?.main?.['*']
    if (!revision?.revid || typeof content !== 'string') {
        throw new Error('MediaWiki main page could not be read for a no-change edit')
    }

    const tokenResult = await mwRequest('GET', {
        action: 'query', meta: 'tokens', type: 'csrf', format: 'json', formatversion: '2'
    })
    const token = tokenResult.query?.tokens?.csrftoken
    if (!token) throw new Error('MediaWiki did not provide an edit token')

    const editResult = await mwRequest('POST', {
        action: 'edit', title: mainPage, text: content, baserevid: String(revision.revid),
        summary: 'FundingWiki temporary account initialization', token,
        format: 'json', formatversion: '2'
    })
    const loginUrl = editResult.edit?.tempusercreatedredirect
    if (loginUrl) {
        const target = new URL(loginUrl, window.location.href)
        if (target.origin !== window.location.origin) {
            throw new Error('MediaWiki returned a login URL on a different origin')
        }
        const loginResponse = await fetch(target.href, { credentials: 'include' })
        if (!loginResponse.ok) throw new Error('MediaWiki could not attach the temporary account')
    }

    const verified = await mwRequest('GET', {
        action: 'query', meta: 'userinfo', format: 'json', formatversion: '2'
    })
    const identity = verified.query?.userinfo
    if (!identity || identity.anon || !identity.id) {
        throw new Error('MediaWiki did not attach the temporary account to this browser')
    }
}

async function get(url, data) {
    return (await api.get(url, { params: data })).data
}

async function delete_by_id(url, id) {
    return (await api.delete(url, { params: { id } })).data
}

export { post, get, delete_by_id }
