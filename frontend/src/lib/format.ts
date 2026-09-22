/** Imported cells can hold any text, so only real web addresses become links. */
export function isHttpUrl(value: unknown): value is string {
  return typeof value === "string" && /^https?:\/\//i.test(value);
}

const withoutModel: Record<string, string> = {
  offline: "No AI model used",
  template: "Filled-in template, no AI model used",
  workbook: "Copied from the intro in your workbook, no AI model used",
};

/** Says who wrote a piece of text, from the API's `generated_by` value. */
export function writtenBy(generatedBy?: string | null): string | null {
  if (!generatedBy) return null;
  return withoutModel[generatedBy] || `Written by an AI model (${generatedBy})`;
}

export function shortDateTime(value?: string | null): string {
  return value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";
}
