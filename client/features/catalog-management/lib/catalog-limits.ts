// Keep aligned with server/app/shared/catalog_limits.py and its schema migration.
export const CATALOG_NAME_MAX_LENGTH = 255
export const CATALOG_DESCRIPTION_MAX_LENGTH = 10_000

export const catalogCharacterCount = (value: string) => value.length
