<template>
<div>
    <User></User>
</div>
<div style="display: flex;align-items: center;margin-top: 50px;margin-bottom: 100px;flex-direction: column;">
    <div style="display: flex;flex-direction: column; align-items: center;width: 650px;gap: 20px;">
        <v-form 
            ref="form" 
            v-model="isValid" 
            lazy-validation 
            validate-on="submit"
            style="width: 100%;">
            <div style="width: 100%;display: flex;;margin-top: 50px;">
                <div style="flex-grow: 1;padding-right: 10px;">
                    <v-textarea
                        v-model="issue_content"
                        color="deep-purple"
                        label="What's on your mind?"
                        rows="5"
                        variant="filled"
                        auto-grow
                        autofocus
                        :rules="content_not_empty"
                        style=""
                    ></v-textarea>
                </div>
                <div style="width: 140px;">
                    <div class="form_btn" style="width: 320px;margin-top: 10px;display: flex; flex-direction: column;justify-content: space-between;gap:6px">
                        <v-btn
                            class="text-none"
                            color="white"
                            variant="filled"
                            :loading="loading"
                            @click="submitForm"
                            border="none"
                            style="margin-right: 10px;background:#F58224;width:130px"
                        >
                            Public search
                        </v-btn>
                        <a>Advanced search</a>
                        <v-btn
                            class="text-none"
                            color="blue"
                            variant="outlined"
                            border="none"
                            style="background-color: #E1ECF4;width:130px"
                        >
                            Private project
                        </v-btn>
                        <a href="http://funding.wiki:8000/issue/add/?operation=KICKSTART&show_advance=1">Advanced edition</a>
                    </div>
                </div>
            </div>
            <v-alert v-if="errorMessage" type="error" density="compact" class="mt-2">
                {{ errorMessage }}
            </v-alert>
        </v-form>

        <div style="width: 100%;">
            <div v-if="issues_list.length > 0" style="width: 100%;">
                <div style="width: 100%;margin-top: 60px;border-bottom: 1px solid #efefef;"><h3>Interesting issues for you</h3></div>
                <div style="width: 100%;">
                    <div v-for="(issue, index) in issues_list" :key="index" class="issue_item">
                        <IssueItem :item="issue" @delete-issue="loadIssues"></IssueItem>
                    </div>
                </div>
            </div>
            <MyIssues v-if="is_user_login" :key="myIssuesKey"></MyIssues>
        </div>
    </div>
</div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useRoute } from 'vue-router'
import {getCookie, setUserCookie} from '@/utils/cookies.js'
import {getIssues, getIssuesInterested, saveIssue} from '@/services/issues.js'
import {isUserLogin} from '@/services/user.js'
import {getLanguages} from '@/services/language.js'

import { CdxIcon } from '@wikimedia/codex';
import { cdxIconBell } from '@wikimedia/codex-icons';

import User from '@/components/User.vue'
import IssueItem from '@/components/IssueItem.vue'
import MyIssues from '@/components/MyIssues.vue'

import {imageUrl} from '@/utils/util.js'

const router = useRouter()

const issue_content = ref('')

const loading = ref(false)
const errorMessage = ref('')
const isValid = ref(false)
const form = ref(null)
const form_success = ref(false)
const myIssuesKey = ref(0)

issue_content.value = ''

const content_not_empty = [
    value => {
        if (value) return true
        return 'You must write something to submit.'
    },
]

const submitForm = async () => {
    const content = issue_content.value.trim()
    const wordCount = content.split(/\s+/).filter(Boolean).length
    if (wordCount === 1) {
        router.push({ path: '/issuelist', query: { show_my_new_issue: '0', search: content } })
        return
    }

    errorMessage.value = ''
    loading.value = true
    try {
        const { valid } = await form.value.validate()
        if (!valid) return

        const response = await saveIssue(issue_content.value)
        if (response?.result !== 'ok') {
            throw new Error('Unexpected response while saving issue')
        }

        form_success.value = true
        myIssuesKey.value += 1
        issues_list.value = await getIssues()
        router.push({ path: '/issuelist', query: { show_my_new_issue: '1' } })
        setTimeout(() => {
            form_success.value = false
            issue_content.value = ''
        }, 2000)
    } catch (error) {
        console.error('Unable to submit issue', error)
        errorMessage.value = error?.response?.status === 503
            ? 'Could not create a temporary MediaWiki account. Please try again.'
            : error?.response?.status === 401
                ? 'Could not verify your MediaWiki account. Please try again.'
                : 'Could not submit the issue. Please try again.'
    } finally {
        loading.value = false
    }
}

const issues_list = ref([])
var loadIssues = async (param)=>{
    // issues_list.value = await getIssuesInterested()
    issues_list.value = await getIssues(param)
}
const route = useRoute()
const is_user_login = ref(false)
onMounted(async ()=>{
    if (route.query.search) {
        issue_content.value = route.query.search
    }
    loadIssues({
        search: route.query.search
    })
    is_user_login.value = await isUserLogin()
    setUserCookie()
})

watch(() => route.query, (newVal, oldVal) => {
    loadIssues({
        search: route.query.search
    })
}, { deep: true })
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
