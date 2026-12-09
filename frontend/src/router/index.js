import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'Home', component: () => import('@/components/Home.vue') },
  { path: '/issue/edit/:id', name: 'IssueEdit', component: () => import('@/view/IssueAdd.vue') },
  { path: '/issue/:id', name: 'Issue', component: () => import('@/view/IssueDetail.vue') },
  { path: '/issuelist', name: 'IssueList', component: () => import('@/view/IssueList.vue') },
  { path: '/issueadd', name: 'IssueAdd', component: () => import('@/view/IssueAdd.vue') },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

export default router
