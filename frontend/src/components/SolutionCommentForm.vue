<template>
    <v-form 
        ref="form" 
        v-model="isValid" 
        lazy-validation 
        validate-on="submit"
        style="width: 100%;">
        <div style="width: 100%;">
            <div style="">
                <v-textarea
                    v-model="form_content"
                    label="Comment on this solution"
                    rows="1"
                    auto-grow
                    :rules="content_not_empty"
                    @focus="isFocus = true"
                    @blur="isFocus = false"
                    style=""
                ></v-textarea>
                <v-btn
                    v-show="isFocus || form_content.trim() !== ''"
                    class="text-none"
                    color="blue"
                    variant="outlined"
                    border="none"
                    :loading="loading"
                    @click="submitForm"
                    style="background-color: #E1ECF4;"
                >{{currentEditComment ? 'Edit' : ''}} Comment</v-btn>
                <v-alert v-if="errorMessage" type="error" density="compact" class="mt-2">
                    {{ errorMessage }}
                </v-alert>
                <a 
                    v-show="isFocus || form_content.trim() !== ''" 
                    v-if="currentEditComment || form_content.trim() !== ''" 
                    @click="form_content='';currentEditComment=null" style="margin-left: 10px;"
                >Cancel</a>
            </div>
        </div>
    </v-form>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import {saveSolutionComment} from '@/services/solution_comment.js'

const props = defineProps({
    solution: {
        type: Object,
        required: true
    },
    editingComment: {
        type: Object,
        default: null
    }
})
console.log(props.solution.id)

const isFocus = ref(false)

const form_content = ref('')

const loading = ref(false)
const isValid = ref(false)
const form = ref(null)
const currentEditComment = ref(null)
const errorMessage = ref('')

const emit = defineEmits(['submit-success'])

watch(() => props.editingComment, (newVal) => {
    if (newVal && typeof newVal.content === 'string') {
        form_content.value = newVal.content
        currentEditComment.value = newVal
    }
}, { immediate: true })

const content_not_empty = [
    value => {
        if (value) return true
        return 'You must write something to submit.'
    },
]

const submitForm = async () => {
    const content = form_content.value.trim()

    if (!content) {
        return
    }

    errorMessage.value = ''
    loading.value = true
    try {
        const { valid } = await form.value.validate()
        if (!valid) {
            return
        }

        const editingCommentId = currentEditComment.value?.id ?? null
        const response = await saveSolutionComment(props.solution.id, content, editingCommentId)
        if (response?.result !== 'ok') {
            throw new Error('Unexpected response while saving comment')
        }

        form_content.value = ''
        currentEditComment.value = null
        emit('submit-success')
    } catch (error) {
        console.error('Unable to submit solution comment', error)
        errorMessage.value = error?.response?.status === 503
            ? 'Could not create a temporary MediaWiki account. Please try again.'
            : 'Could not submit the comment. Please try again.'
    } finally {
        loading.value = false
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
