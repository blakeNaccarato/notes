import type { App } from "./types";

/**
 * Function
 *
 * @param id id
 * @param showTree showTree
 * @param showId showId
 */
export default (id: string, priority: string = ""): string => {
  const tp = (app as App).plugins.getPlugin("templater-obsidian").templater
    .current_functions_object;
  const dv = (app as App).plugins.getPlugin("dataview").api;
  const { tasks } = dv.pages('"__plan/plans.md"')?.[0]?.file ?? {};
  if (!tasks) throw new Error("No tasks found");
  const identified = tasks.filter((task) => task.text.includes(`🆔 ${id}`))[0];
  if (!identified) throw new Error("No task with that ID found");
  const match = identified.text.match(/⛔\s(?<deps>[\w\d-,]+)/);
  const planned = match?.groups?.["deps"]?.split(",") ?? [];
  return tp.user.taskBlock(`
preset plan_view
view columns by priority
hide id
hide tags
hide task count
not done
filter by function [${planned.map((id) => `'${id}'`)}].includes(task.id)
${priority ? "priority is ${priority}" : ""}`);
};
