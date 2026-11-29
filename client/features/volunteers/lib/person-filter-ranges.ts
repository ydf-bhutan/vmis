export function ageRangeError(min: string, max: string) {
  const valid = (value: string) =>
    !value || (/^\d{1,3}$/.test(value) && Number(value) <= 120)
  if (!valid(min) || !valid(max)) return "Enter a whole number from 0 to 120."
  return min && max && Number(min) > Number(max)
    ? "Minimum age cannot exceed maximum age."
    : ""
}

export function hoursRangeError(min: string, max: string) {
  const valid = (value: string) =>
    !value || (/^\d{1,7}(\.\d{1,2})?$/.test(value) && Number(value) <= 1000000)
  if (!valid(min) || !valid(max))
    return "Enter a number from 0 to 1,000,000 with up to two decimal places."
  return min && max && Number(min) > Number(max)
    ? "Minimum hours cannot exceed maximum hours."
    : ""
}
