<template>
<div>
    <User></User>
</div>
<div style="display: flex;align-items: center;margin-top: 50px;margin-bottom: 100px;flex-direction: column;">
    <div style="display: flex;flex-direction: column; align-items: center;width: 650px;gap: 20px;">
        <div v-if="!id" style="display:flex;align-items:center;">
            <img :src="imageUrl('/static/img/fundingwiki-logo-fit_80x107px-v1.0.png')" style="width: 70px;"/>
            <h1 style="padding-left:10px">Brainstorm or find inspiration!</h1>
        </div>
        <h1 v-else>Edit issue</h1>
        <v-form 
            v-if="!form_success"
            ref="form" 
            v-model="isValid" 
            lazy-validation 
            validate-on="submit"
            style="width: 100%;">
            <div style="width: 100%;display: flex;flex-direction: column;;margin-top: 50px;">
                <div v-if="id || is_advanced" class="form_title" style="width: 100%;">
                    <v-text-field
                        v-model="title"
                        color="deep-purple"
                        label="Title"
                        variant="filled"
                        style="width: 100%;"
                    ></v-text-field>
                </div>
                <div style="width: 100%;position: relative;">
                    <v-textarea
                        v-model="issue_content"
                        color="deep-purple"
                        :label="id ? 'Description' : `What's on your mind?`"
                        rows="3"
                        variant="filled"
                        auto-grow
                        autofocus
                        :rules="content_not_empty"
                        style=""
                    ></v-textarea>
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
                <div v-if="!id && !is_advanced" class="form_tag">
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
                <div v-if="id" class="form_language" style="width: 100%;">
                    <v-select
                        v-model="visibility"
                        :items="[{ title: 'Public', value: 'public' }, { title: 'Private', value: 'private' }]"
                        item-title="title"
                        item-value="value"
                        color="deep-purple"
                        label="Visibility"
                        variant="filled"
                    ></v-select>
                </div>
                <div v-if="!id && is_advanced" class="form_language" style="width: 100%;">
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
                    <a v-if="!id" href="http://funding.wiki:8000/issue/add/?operation=KICKSTART&show_advance=1" style="color: blue; text-decoration: none;">Advanced</a>
                </div>
                <v-alert v-if="errorMessage" type="error" density="compact" class="mt-2">{{ errorMessage }}</v-alert>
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
                            {{ id ? 'Save changes' : 'Public search' }}
                        </v-btn>
                        <v-btn
                            v-if="!id"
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
    </div>
</div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {getCookie, setUserCookie} from '@/utils/cookies.js'
import {getIssues, getIssuesInterested, saveIssue, getTagByKeyword, getIssueById} from '@/services/issues.js'
import {isUserLogin} from '@/services/user.js'
import {getLanguages} from '@/services/language.js'

import { CdxIcon } from '@wikimedia/codex';
import { cdxIconBell } from '@wikimedia/codex-icons';

import User from '@/components/User.vue'
import IssueItem from '@/components/IssueItem.vue'
import MyIssues from '@/components/MyIssues.vue'

import {imageUrl} from '@/utils/util.js'

const router = useRouter()
const route = useRoute()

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

const id = ref(null)
const issue_content = ref('')

const title = ref('')
const tags = ref('')
const tag_option_list = ref([])
const language = ref('en')

const loading = ref(false)
const isValid = ref(false)
const errorMessage = ref('')
const visibility = ref('public')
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
    if (!id.value && wordCount === 1) {
        router.push({ path: '/issuelist', query: { show_my_new_issue: '0', search: content } })
        return
    }

    loading.value = true
    const { valid } = await form.value.validate()
    if (valid) {
        try {
            const response = await saveIssue(
                issue_content.value, tag_selected_list.value, id.value,
                id.value ? title.value : null, visibility.value,
            )
            if (id.value && response.redirect_url) {
                window.location.assign(response.redirect_url)
                return
            }
            form_success.value = true
            myIssuesKey.value += 1
            loading.value = false
            router.push({ path: '/issuelist', query: { show_my_new_issue: '1' } })
        } catch (error) {
            errorMessage.value = error?.response?.data?.message
                || error?.response?.data?.msg
                || (error?.response?.data?.result === 'title_collision'
                    ? `MediaWiki already has a page named “${error.response.data.title}”. Choose another title.`
                    : 'The issue could not be saved.')
            loading.value = false
        }
    }else{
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
    is_user_login.value = await isUserLogin()
    setUserCookie()
    // loadLanguages()

    const editId = route.params.id || route.query.editid
    if(editId){
        id.value = editId

        let issue = await getIssueById(editId)
        console.log(issue)

        title.value = issue.title
        issue_content.value = issue.description
        visibility.value = issue.visibility || 'public'

        tag_option_list.value = issue.tags.map(tag => ({
            ...tag,
            label: tag.title
        }))
        tag_selected_list.value = issue.tags
        tag_value.value = issue.tags.map((tag) => tag.qid)
    }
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
</style>
