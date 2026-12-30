<template>
    <div style="display: flex;">
        <div>
            <div style="display:flex;flex-direction: column;align-items: center;padding-right:10px;">
                <a :class="'vote_a ' + (issue.is_voted_up?'voted_link':'')" data-type="up" aria-label="Vote up" title="Vote up" @click="issueVote(issue.id, issue.vote_up_ope)" href="javascript:;">
                    <svg class="vote-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 14h18L12 5 3 14z" /></svg>
                </a>
                <div class="vote_points">{{ issue.point }}</div>
                <a :class="'vote_a ' + (issue.is_voted_down?'voted_link':'')" data-type="down" aria-label="Vote down" title="Vote down" @click="issueVote(issue.id, issue.vote_down_ope)" href="javascript:;">
                    <svg class="vote-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10h18l-9 9-9-9z" /></svg>
                </a>
            </div>
            <div class="proposal_box" :class="{ 'has-proposals': proposalCount > 0, 'no-proposals': proposalCount === 0 }">
                <div style="font-size:16px;font-weight: bold;">{{ proposalCount }}</div>
                <div>{{ proposalCount === 1 ? 'proposal' : 'proposals' }}</div>
            </div>
        </div>
        <div style="flex-grow: 1;padding-left: 10px;">
            <div style="display: flex;justify-content: space-between;">
                <div>
                    <div v-if="issue.title != issue.description">
                        <a :href="issue.issue_link || issueUrl(issue)">{{ issue.title }}</a>
                        <div style="margin-top: 5px;font-size: 14px;white-space: pre-wrap">{{ issue.description }}</div>
                    </div>
                    <div v-else><a :href="issue.issue_link || issueUrl(issue)">{{ issue.title }}</a></div>
                    <div class="issue_tags">
                        <div class="tag_item" v-for="tag in issue.tags" :key="tag.id">
                            <div>{{ tag.title }}</div>
                            <div style="color:#999">{{ tag.description }}</div>
                        </div>
                    </div>
                </div>
                <!--projects-->
                <div>
                    <div v-if="issue.projects">
                        <template v-for="p in issue.projects" :key="p.id">
                            <div v-if="p.issues_count > 1" class="project_item">{{ p.name }}</div>
                        </template>
                    </div>
                </div>
            </div>

            <!--bottom links-->
            <div style="display: flex;flex-direction: row-reverse;padding:8px 0">
                <a @click="getSimilar(issue.id)">Similar issues</a>
                <div v-if="issue.edit_link || canDelete" style="margin-right: 10px;">
                    <a v-if="issue.edit_link" :href="issue.edit_link" style="margin-right:10px">Edit issue</a>
                    <a v-if="canDelete" @click="deleteIssue(issue.id)">delete</a>
                </div>
                <div v-if="issue.createdByUser" style="margin-right: 10px;">{{ issue.createdByUser.username }}</div>
            </div>
            <div v-if="show_similar">
                <div v-for="issue_similar in similar_issues_list" style="border-top: 1px solid #efefef;background-color: #efefef;">
                    <div style="padding: 10px;border-bottom: 1px solid #ccc;">{{ issue_similar.title }}</div>
                </div>
            </div>
        </div>
        <ConfirmDialog ref="confirmDialog" />
    </div>
</template>

<script setup lang="ts">
import { ref, defineEmits, watch, computed } from 'vue'
import {deleteIssueById, getSimilarIssues, issuesVote, getIssueById} from '@/services/issues.js'

const confirmDialog = ref()

const props = defineProps<{ item: object, canDelete?: boolean }>()

const issue = ref(props.item)
const proposalCount = computed(() => Number(issue.value.solution_count ?? issue.value.count_solution ?? 0))

watch(() => props.item, (newVal, oldVal) => {
  issue.value = props.item
})

const similar_issues_list = ref([])
const show_similar = ref(false)
const emit = defineEmits(['delete-issue'])
const getSimilar = async (id) => {
    show_similar.value = !show_similar.value

    if(similar_issues_list.value.length == 0){
        similar_issues_list.value = await getSimilarIssues(id)
    }
}
const deleteIssue = async (id)=>{
    if(await confirmDialog.value.open('Are you sure to delete this issue?')){
        await deleteIssueById(id)
        window.location.reload()
        // emit('delete-issue', id)
    }
}

const issueUrl = (item) => `/issue/${encodeURIComponent((item.title || '').trim().replace(/[\s_]+/g, '_'))}`

const issueVote = async (id, vote_type)=>{

    let response = await issuesVote(id, vote_type)
    console.log(response)

    issue.value = await getIssueById(id)
}


</script>

<style scoped>
.read-the-docs {
color: #888;
}
.issue_item{
    width: 100%;margin-top: 20px;border-bottom: 1px solid #efefef;
}
.vote_points {
    padding: 0 10px;
    font-size: 28px;
    line-height: 20px;
}
.vote_a {
    display: block;
    color: #72777d;
    line-height: 0;
    cursor: pointer;
}
.vote_a:hover {
    color: #202122;
}
.vote-icon {
    display: block;
    width: 26px;
    height: 26px;
    fill: currentColor;
}
.voted_link .vote-icon{
    color:#8DC63F
}
.proposal_box{
    font-size: 14px;
    display:flex;flex-direction: column;align-items: center;
}
.proposal_box.has-proposals{
    border: 1px solid rgb(245, 130, 36);
    border-radius: 5px;
    padding: 5px;
    color: rgb(245, 130, 36);
}
.proposal_box.no-proposals{
    color: #ccc;
}
.issue_tags{
    display: flex;flex-wrap: wrap;margin-top: 10px;
    gap: 5px;
}
.tag_item{
    background-color: #efefef;
    padding: 5px 10px;
    border-radius: 5px;
}
.project_item{
    background-color: #efefef;
    padding: 5px 10px;
    border-radius: 5px;
    margin-bottom: 5px;
    width: fit-content;
}
</style>
