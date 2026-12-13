export type FeedbackQuestionType =
  | "RATING"
  | "TEXT"
  | "LINEAR_SCALE"
  | "MULTIPLE_CHOICE"
  | "CHECKBOX"
  | "SHORT_ANSWER"
  | "PARAGRAPH"
export type FeedbackMetric =
  "OVERALL" | "USABILITY" | "FEATURES" | "PERFORMANCE" | "USEFULNESS"

export type FeedbackQuestion = {
  id: string
  question_key: string
  question_type: FeedbackQuestionType
  prompt: string
  is_required: boolean
  is_active: boolean
  position: number
  text_limit: number | null
  metric_key: FeedbackMetric | null
  rating_style?: "FACES" | null
  options: string[]
  scale_min: number | null
  scale_max: number | null
  scale_min_label: string | null
  scale_max_label: string | null
  has_answers: boolean
}

export type FeedbackForm = {
  id: string
  version: number
  published_at: string | null
  questions: FeedbackQuestion[]
  has_submitted: boolean
}

export type FeedbackAnswerInput = {
  question_id: string
  rating_value?: number
  text_value?: string
  selected_options?: string[]
}

export type FeedbackHandoff = {
  formId: string
  reviewLatest: boolean
  answer?: { questionId: string; rating: number }
}

export type FeedbackSubmissionSummary = {
  id: string
  user_id: string
  user_name: string
  user_email: string
  role_code: string
  role_label: string
  form_version: number
  overall_rating: number | null
  written_excerpt: string | null
  submitted_at: string
  status: "SUBMITTED"
}

export type FeedbackSubmission = FeedbackSubmissionSummary & {
  answers: Array<{
    question_id: string
    question_key: string
    question_type: FeedbackQuestionType
    question_prompt: string
    position: number
    rating_value: number | null
    text_value: string | null
    selected_options: string[] | null
    scale_max: number | null
  }>
}

export type FeedbackFilters = {
  page: number
  search: string
  role_code: string
  submitted_from: string
  submitted_to: string
  sort_by: "submitted_at" | "user_name" | "overall_rating"
  sort_order: "asc" | "desc"
}

export type QualitativeFeedbackFilters = {
  page: number
  search: string
  question_key: string
  role_code: string
  submitted_from: string
  submitted_to: string
  sort_order: "asc" | "desc"
}

export type QualitativeFeedback = {
  submission_id: string
  question_key: string
  question_prompt: string
  response: string
  user_name: string
  role_code: string
  role_label: string
  submitted_at: string
}

export type FeedbackAnalytics = {
  total_submissions: number
  respondents: number
  active_questions: number
  written_respondents: number
  average_overall: number | null
  average_usability: number | null
  average_features: number | null
  average_performance: number | null
  ratings: Array<{
    question_key: string
    prompt: string
    position: number
    average: number | null
    responses: number
    distribution: Record<string, number>
  }>
  written: Array<{
    question_key: string
    prompt: string
    position: number
    responses: number
  }>
  choices: Array<{
    question_key: string
    prompt: string
    position: number
    question_type: FeedbackQuestionType
    responses: number
    distribution: Record<string, number>
  }>
  roles: Array<{
    role_code: string
    role_label: string
    submissions: number
    average_rating: number | null
  }>
  trends: Array<{ date: string; submissions: number }>
}

export type FeedbackView = "summary" | "question" | "individual"

export type FeedbackSettings = {
  published_version: number
  editable_version: number
  has_unpublished_changes: boolean
  published_at: string | null
  questions: FeedbackQuestion[]
}

export type FeedbackQuestionDraft = Omit<FeedbackQuestion, "id"> & {
  id?: string
}
