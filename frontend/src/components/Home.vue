<template>
<div>
    <User></User>
</div>
<div style="display: flex;align-items: center;margin-top: 50px;margin-bottom: 100px;flex-direction: column;">
    <div style="display: flex;flex-direction: column; align-items: center;width: 650px;gap: 20px;">
        <div style="display:flex;align-items:center;">
            <img :src="imageUrl('/static/img/fundingwiki-logo-fit_80x107px-v1.0.png')" style="width: 70px;"/>
            <h1 style="padding-left:10px">Brainstorm or find inspiration!</h1>
        </div>
        <v-form 
            v-if="!form_success"
            ref="form" 
            v-model="isValid" 
            lazy-validation 
            validate-on="submit"
            style="width: 100%;">
            <div style="width: 100%;display: flex;flex-direction: column;;margin-top: 50px;">
                <div v-if="is_advanced" class="form_title" style="width: 100%;">
                    <v-text-field
                        v-model="title"
                        color="deep-purple"
                        label="Title"
                        variant="filled"
                        style="width: 100%;"
                    ></v-text-field>
                </div>
                <div style="width: 100%;position: relative;">
                    <textarea
                        id="home-issue-content"
                        :value="issue_content"
                        rows="3"
                        autofocus
                        class="home-prompt"
                        placeholder="What's on your mind?"
                    ></textarea>
                    <!-- <v-btn
                        style="position: absolute; right: 8px; bottom: 8px;"
                        :disabled="loading"
                        :loading="loading"
                        color="grey-lighten-2"
                        size="36"
                        variant="text"
                        @click="submitForm"
                        icon
                        class="no-box-shadow"
                    >
                        <v-icon size="24" color="grey-darken-1">las la-arrow-circle-up</v-icon>
                    </v-btn> -->
                </div>
                <div v-if="!is_advanced" class="form_tag">
                    <el-select
                        v-model="tag_value"
                        multiple
                        filterable
                        remote
                        reserve-keyword
                        placeholder="Input tag keywords"
                        :remote-method="tagSearchByKeyword"
                        :loading="loading"
                        @change="handleTagChange"
                        @clear="handleTagClear"
                        style="width: 100%"
                    >
                        <el-option
                            v-for="item in tag_option_list"
                            :key="item.qid"
                            :label="item.label + ' - ' + item.description"
                            :value="item.qid"
                        />
                    </el-select>
                </div>
                <div v-if="is_advanced" class="form_language" style="width: 100%;">
                    <v-select
                        v-model="language"
                        :items="form_language_options"
                        item-title="label"
                        item-value="value"
                        color="deep-purple"
                        label="Language"
                        variant="filled"
                        style="width: 100%;"
                    ></v-select>
                </div>
                <div style="padding-right: 0px;display: flex;justify-content: flex-end;">
                    <a href="http://funding.wiki:8000/issue/add/?operation=KICKSTART&show_advance=1" style="color: blue; text-decoration: none;">Advanced</a>
                </div>
                <div style="display: flex; justify-content: center;width:100%">
                    <div class="form_btn" style="width: 320px;margin-top: 10px;display: flex;justify-content: space-between;">
                        <v-btn
                            class="text-none"
                            color="white"
                            variant="filled"
                            :loading="loading"
                            @click="submitForm"
                            border="none"
                            style="margin-right: 10px;background:#F58224;"
                        >
                            Public search
                        </v-btn>
                        <v-btn
                            class="text-none"
                            color="blue"
                            variant="outlined"
                            border="none"
                            style="background-color: #E1ECF4;"
                        >
                            Private project
                        </v-btn>
                    </div>
                </div>
                <v-alert v-if="errorMessage" type="error" density="compact" class="mt-2">
                    {{ errorMessage }}
                </v-alert>
            </div>
        </v-form>

        <div v-if="form_success" style="width: 100%;">
            <v-textarea
                v-model="issue_content"
                color="deep-purple"
                label="What's on your mind?"
                rows="3"
                variant="filled"
                auto-grow
                readonly
                style="background-color: rgba(76, 175, 80, 0.3); transition: background-color 2s;"
            ></v-textarea>
        </div>

        <div style="width: 100%;">
            <div style="width: 100%;">
                <MyIssues :key="myIssuesKey"></MyIssues>
            </div>
            <div v-if="issues_list.length > 0" style="width: 100%;">
                <div style="width: 100%;margin-top: 60px;border-bottom: 1px solid #efefef;"><h3>Related issues</h3></div>
                <div style="width: 100%;">
                    <div v-for="(issue, index) in issues_list" :key="index" class="issue_item">
                        <IssueItem :item="issue" @delete-issue="loadIssues"></IssueItem>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>
</template>

<script setup lang="ts">
import { inject, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {getCookie, setUserCookie} from '@/utils/cookies.js'
import {getIssues, getIssuesInterested, saveIssue, getTagByKeyword} from '@/services/issues.js'
import {isUserLogin} from '@/services/user.js'
import {getLanguages} from '@/services/language.js'

import User from './User.vue'
import IssueItem from './IssueItem.vue'
import MyIssues from './MyIssues.vue'

import {imageUrl} from '@/utils/util.js'

const router = useRouter()

const tag_value = ref([])
const tag_selected_list = ref([])

const form_language_options = ref([
    {
        label: 'English',
        value: 'en'
    },
    {
        label: 'Spanish',
        value: 'es'
    },
    {
        label: 'French',
        value: 'fr'
    },
])

const is_advanced = ref(false)

const issue_content = ref(inject<string>('earlyIssueDraft', ''))

const title = ref('')
const tags = ref('')
const tag_option_list = ref([])
const language = ref('en')

const loading = ref(false)
const errorMessage = ref('')
const isValid = ref(false)
const form = ref(null)
const form_success = ref(false)
const myIssuesKey = ref(0)

const submitForm = async () => {
    // Keep the prompt as a native textarea; read it only when the user submits.
    const prompt = document.getElementById('home-issue-content') as HTMLTextAreaElement | null
    if (prompt) issue_content.value = prompt.value
    const content = issue_content.value.trim()
    if (!content) {
        errorMessage.value = 'You must write something to submit.'
        return
    }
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

        const response = await saveIssue(issue_content.value, tag_selected_list.value)
        if (response?.result !== 'ok') {
            throw new Error('Unexpected response while saving issue')
        }

        form_success.value = true
        myIssuesKey.value += 1
        router.push({ path: '/issuelist', query: { show_my_new_issue: '1' } })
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

const handleTagChange = (values: any) => {
    if (!values || values.length === 0) {
        tag_selected_list.value = []
        return
    }
    // values contains the selected qid(s) — map them to the full option objects
    tag_selected_list.value = tag_option_list.value.filter((item) => values.includes(item.qid))
}

const handleTagClear = () => {
    tag_selected_list.value = []
}

const issues_list = ref([])
var loadIssues = async ()=>{
    issues_list.value = await getIssuesInterested()
}

var loadLanguages = async ()=>{
    let languages = await getLanguages()
    console.log(languages)
    form_language_options.value = languages.map((language) => ({
        label: language.name,
        value: language.code
    }))
}

const is_user_login = ref(false)
onMounted(async ()=>{
    loadIssues()
    is_user_login.value = await isUserLogin()
    setUserCookie()
    loadLanguages()
})

const tagSearchByKeyword = async (query) => {
  if (query) {
    let response = await getTagByKeyword(query)
    // console.log(response)
    tag_option_list.value = response
  }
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
.home-prompt {
    display: block;
    box-sizing: border-box;
    width: 100%;
    min-height: 76px;
    padding: 20px 16px;
    resize: vertical;
    border: 0;
    border-bottom: 1px solid #a2a9b1;
    border-radius: 4px 4px 0 0;
    background: #f5f5f5;
    color: #202122;
    font: 16px Arial, sans-serif;
}
.home-prompt:focus { outline: 2px solid #36c; outline-offset: 1px; }
.home-prompt::placeholder { color: #72777d; opacity: 1; }
</style>
