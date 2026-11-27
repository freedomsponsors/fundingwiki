import { createRouter, createWebHistory } from 'vue-router'
import Home from '@/components/Home.vue'
import IssueDetail from '@/view/IssueDetail.vue'
import IssueList from '@/view/IssueList.vue'
import IssueAdd from '@/view/IssueAdd.vue'

const routes = [
  { path: '/', name: 'Home', component: Home },
  { path: '/issue/edit/:id', name: 'IssueEdit', component: IssueAdd },
  { path: '/issue/:id', name: 'Issue', component: IssueDetail },
  { path: '/issuelist', name: 'IssueList', component: IssueList },
  { path: '/issueadd', name: 'IssueAdd', component: IssueAdd },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

export default router
