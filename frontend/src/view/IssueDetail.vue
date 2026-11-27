<template>
<div>
    <User></User>
</div>
<div style="display: flex;align-items: center;margin-top: 50px;margin-bottom: 60px;flex-direction: column;">
    <div style="display: flex;flex-direction: column; align-items: center;width: 650px;gap: 20px;">
        <IssueForm :key="myIssuesKey" @submit-success="onSubmitSuccess"></IssueForm>
    </div>
</div>

<div style="display: flex;justify-content: space-around;margin-top: 20px;">
    <div>
        <div style="width: 650px;">
            <div class="page_section_title"><h2>Issue detail:</h2></div>
            <IssueItem :item="issue" @delete-issue="onDeleteIssues"></IssueItem>
        </div>
        <SolutionList :issue="issue" @edit-proposal="editProposal"></SolutionList>
        <div style="width: 650px;">
            <div class="page_section_title">
                <h2 v-if="issue.count_solution >= 0">{{ issue.count_solution === 0 ? 'Propose a solution' : 'Propose another solution' }}</h2>
            </div>
            <div ref="solutionFormAnchor">
                <SolutionForm ref="solutionFormRef" :issue="issue" :editing-solution="editingSolution" @submit-success="onSolutionSubmitSuccess"></SolutionForm>
            </div>
        </div>
    </div>
</div>
</template>

<script setup lang="ts">
import User from '@/components/User.vue'
import IssueForm from '@/components/IssueForm.vue'
import IssueItem from '@/components/IssueItem.vue'
import SolutionForm from '@/components/SolutionForm.vue'
import SolutionList from '@/components/SolutionList.vue'
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { getIssueBySlug } from '@/services/issues.js'

const route = useRoute()
const issueId = route.params.id

const issue = ref({})
const editingSolution = ref(null)
const solutionFormAnchor = ref(null)

onMounted(async ()=>{
    issue.value = await getIssueBySlug(issueId)
})

let onDeleteIssues = async ()=>{
    
}

let editProposal = async (solution) => {
    editingSolution.value = solution
    await nextTick()
    solutionFormAnchor.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

let onSolutionSubmitSuccess = async ()=>{
    // Refresh the issue details after a new solution is submitted
    editingSolution.value = null
    issue.value = await getIssueBySlug(issueId)
}
</script>

<style scoped>
.read-the-docs {
    color: #888;
}
.issue_title{
    text-align: left;
}
.issue_item{
    width: 100%;margin-top: 20px;border-bottom: 1px solid #efefef;
}
.page_section_title{
    border-bottom: 1px solid #efefef;
    margin-bottom: 10px;
    margin-top: 20px;
}
</style>