import { describe, expect, it } from "vitest";
import { ANSWERS, CHECK_WORDS, TASKS, classesOf } from "../lib/labels";

describe("words for the checks", () => {
  it.each(TASKS)("%s has everything that has to be said about it", (task) => {
    expect(Object.keys(CHECK_WORDS[task] ?? {}).sort()).toEqual(["limit", "name", "of", "picture", "wrong"]);
    for (const answer of [...classesOf(task), "unsure"]) expect(ANSWERS[answer], answer).toBeTruthy();
  });
});
