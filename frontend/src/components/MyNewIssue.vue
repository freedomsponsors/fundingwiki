<template>
<div v-if="issues_list.length > 0">
    <div style="width: 100%;margin-top: 60px;border-bottom: 1px solid #efefef;"><h3>My new issue</h3></div>
    <div style="width: 100%;">
        <IssueItem :item="issues_list[0]" @delete-issue="loadIssues" :can-delete="true"></IssueItem>
    </div>
</div>

</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {getIssuesMine} from '../services/issues.js'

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