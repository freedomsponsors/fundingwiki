import {post, get, delete_by_id} from '../utils/request.js'

export async function saveIssue(issue_content, tag_selected_list, id=null, title=null, visibility=null) {
    let data = {
        issue_content:issue_content,
        tags: tag_selected_list
    }
    if (id) {
        data.id = id
        data.title = title
        data.visibility = visibility
    }
    var response = await post('vueapi/issues', data)
    return response
}

export async function getIssues(data) {
    var response = await get('vueapi/issues', data)
    return response
}

export async function deleteIssueById(id) {
    var response = await delete_by_id('vueapi/issues', id)
    return response
}

export async function getIssuesMine() {
    var response = await get('vueapi/issues_my', {})
    return response
}

export async function getIssuesInterested() {
    var response = await get('vueapi/issues_interested', {})
    return response
}

export async function getSimilarIssues(id) {
    var response = await get('vueapi/issues_similar', {id:id})
    return response
}

export async function issuesVote(id, vote_type) {
    var response = await post('vueapi/issue_vote', {id:id, vote_type:vote_type})
    return response
}

export async function getIssueById(id) {
    return await get('vueapi/get_issue_by_id', {id:id})
}

export async function getIssueBySlug(slug) {
    return await get('vueapi/get_issue_by_id', {slug})
}

export async function getTagByKeyword(keyword) {
    var param = {
        search:keyword,
        language: 'en'
    }
    var response = await post('vueapi/suggest_tags', param)
    return response
}