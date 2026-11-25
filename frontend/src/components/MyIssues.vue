<template>
<div v-if="issues_list.length > 0">
    <div style="width: 100%;margin-top: 60px;border-bottom: 1px solid #efefef;"><h3>My issues</h3></div>
    <div style="width: 100%;">
        <div v-for="(issue, index) in issues_list" :key="index" class="issue_item">
            <!-- <div>{{ issue.content }}</div> -->
            <IssueItem :item="issue" @delete-issue="loadIssues" :can-delete="true"></IssueItem>
        </div>
    </div>
</div>

</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {getIssuesMine} from '@/services/issues.js'

import IssueItem from './IssueItem.vue'

const issues_list = ref([])
var loadIssues = async ()=>{
    issues_list.value = await getIssuesMine()
}
onMounted(loadIssues)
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
</style>