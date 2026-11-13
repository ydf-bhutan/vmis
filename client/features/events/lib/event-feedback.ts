export const EVENT_FEEDBACK_WORD_LIMITS = {
  questionPrompt: 30,
  choiceOption: 20,
  shortAnswer: 80,
  paragraphAnswer: 300,
  additionalComment: 300,
} as const

export function feedbackWordCount(value: string) {
  return value.trim().split(/\s+/u).filter(Boolean).length
}
