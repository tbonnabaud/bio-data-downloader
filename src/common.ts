import pako from "pako";

/**
 * The function `splitTextData` takes a string of text, splits it by commas, trims each resulting
 * string, and filters out any empty strings, returning an array of non-empty strings.
 * @param {string} text - The `splitTextData` function takes a string of text as input and splits it by
 * commas. It then trims any extra whitespace from each resulting string and filters out any empty
 * strings before returning an array of the cleaned-up strings.
 * @returns An array of strings is being returned after splitting the input text by commas, trimming
 * each element, and filtering out any empty strings.
 */
export function splitTextData(text: string): string[] {
  return text
    .split(",")
    .map((name) => name.trim())
    .filter((name) => name !== "");
}
