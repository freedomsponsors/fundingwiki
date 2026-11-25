import { delay } from '@/utils/mock.js'

const mockIssues = [
    { id: 1, title: 'Build a crowdfunding platform for open source projects', description: 'Build a crowdfunding platform for open source projects', createdByUser: { id: 1, username: 'admin', email: 'admin@localhost' }, creationDate: '2026-01-01T10:00:00Z', point: 3, solution_count: 0, faiss_id: -1, issue_from: 'user' },
    { id: 2, title: 'Create a peer-to-peer code review marketplace', description: 'Create a peer-to-peer code review marketplace', createdByUser: { id: 2, username: 'Mai', email: 'mai@localhost' }, creationDate: '2026-01-02T11:00:00Z', point: 1, solution_count: 0, faiss_id: -1, issue_from: 'user' },
    { id: 3, title: 'Decentralized bug bounty system', description: 'Decentralized bug bounty system', createdByUser: { id: 3, username: 'Ana', email: 'ana@localhost' }, creationDate: '2026-01-03T12:00:00Z', point: 5, solution_count: 0, faiss_id: -1, issue_from: 'user' },
]

const myIssues = [mockIssues[0]]

export async function saveIssue(issue_content) {
    await delay()
    const issue = { id: Date.now(), title: issue_content, description: issue_content, createdByUser: { id: 1, username: 'admin', email: 'admin@localhost' }, creationDate: new Date().toISOString(), point: 0, solution_count: 0, faiss_id: -1, issue_from: 'user' }
    mockIssues.unshift(issue)
    myIssues.unshift(issue)
    return { result: 'ok' }
}

export async function getIssues() {
    await delay()
    return [...mockIssues]
}

export async function deleteIssueById(id) {
    await delay()
    const i = mockIssues.findIndex(x => x.id === id)
    if (i !== -1) mockIssues.splice(i, 1)
    return { result: 'ok' }
}

export async function getIssuesMine() {
    await delay()
    return [...myIssues]
}

export async function getIssuesInterested() {
    await delay()
    return mockIssues.slice(1)
}

export async function getSimilarIssues() {
    await delay()
    return mockIssues.slice(0, 2)
}

export async function issuesVote(id, vote_type) {
    await delay()
    return { result: 'ok' }
}

export async function getIssueById(id) {
    await delay()
    return mockIssues.find(x => x.id === Number(id)) ?? null
}
