// The command handler re-invokes `ctx.ui.custom()` after every action, so this view keeps no
// state between mounts and rebuilds from the latest ReviewState.
//
// Keys: up/down or j/k move, pgup/pgdn/home/end page, / filters (enter keeps the filter, esc
// clears it), enter/c discuss, i investigate, o overview, m flag, n note, s submit, esc/q close.

import type { Theme } from "@oh-my-pi/pi-coding-agent";
import { decodeKey } from "@oh-my-pi/pi-tui/driver/input/keys";
import { replaceTabs, truncate } from "@oh-my-pi/pi-tui/text/width";
import { ListNav } from "./list-nav.ts";

export type IssueListAction =
  | { kind: "overview" }
  | { kind: "toggle-flag"; index: number }
  | { kind: "edit-note"; index: number }
  | { kind: "chat"; index: number }
  | { kind: "investigate"; index: number }
  | { kind: "submit" }
  | { kind: "close" };

export interface IssueRow {
  index: number;
  severity: string;
  location: string;
  title: string;
  flagged: boolean;
  noted: boolean;
}

function severityColor(severity: string): "error" | "warning" | "success" | "muted" {
  const s = severity.toLowerCase();
  if (s === "blocker" || s === "critical" || s === "major") return "error";
  if (s === "minor") return "warning";
  if (s === "nit" || s === "style" || s === "praise") return "success";
  return "muted";
}

export class IssueList {
  #theme: Theme;
  #done: (result: IssueListAction) => void;
  #items: IssueRow[];
  #header: string;
  #nav: ListNav<IssueRow>;

  constructor(theme: Theme, items: IssueRow[], header: string, done: (result: IssueListAction) => void) {
    this.#theme = theme;
    this.#items = items;
    this.#header = header;
    this.#done = done;
    this.#nav = new ListNav(items, row => `${row.severity} ${row.title} ${row.location}`);
  }

  handleInput(data: string): void {
    const key = decodeKey(data, {});
    if (!key) return;
    const id = key.id;

    if (this.#items.length === 0) {
      if (id === "enter" || id === "s") this.#done({ kind: "submit" });
      else if (id === "o") this.#done({ kind: "overview" });
      else if (id === "escape" || id === "q") this.#done({ kind: "close" });
      return;
    }
    if (this.#nav.handleKey(key)) return;
    if (id === "escape" || id === "q") {
      this.#done({ kind: "close" });
      return;
    }
    if (id === "o") {
      this.#done({ kind: "overview" });
      return;
    }
    if (id === "s") {
      this.#done({ kind: "submit" });
      return;
    }
    const current = this.#nav.current();
    if (!current) return;
    if (id === "enter" || id === "c") this.#done({ kind: "chat", index: current.index });
    else if (id === "i") this.#done({ kind: "investigate", index: current.index });
    else if (id === "m") this.#done({ kind: "toggle-flag", index: current.index });
    else if (id === "n") this.#done({ kind: "edit-note", index: current.index });
  }

  render(width: number): string[] {
    const theme = this.#theme;
    const nav = this.#nav;
    const lines: string[] = [truncate(replaceTabs(theme.fg("accent", this.#header)), width), ""];

    if (this.#items.length === 0) {
      lines.push(truncate(theme.fg("success", "No findings. Press Enter or s to choose the review decision."), width));
      lines.push("");
      lines.push(truncate(theme.fg("muted", "enter/s: decide and submit  o: overview  esc/q: close"), width));
      return lines;
    }

    if (nav.filtering || nav.query) {
      const caret = nav.filtering ? "▏" : "";
      lines.push(truncate(replaceTabs(theme.fg("muted", `filter: ${nav.query}${caret}`)), width));
    }

    const page = nav.page();
    if (page.length === 0) {
      lines.push(truncate(theme.fg("muted", "No matches. Press esc to clear the filter."), width));
    } else {
      const hasFlags = this.#items.some(row => row.flagged);
      for (const { item: row, selected } of page) {
        const flag = hasFlags ? (row.flagged ? `${theme.fg("warning", "⚑")} ` : "  ") : "";
        const label = `${theme.fg(severityColor(row.severity), row.severity.toUpperCase())}  ${row.title}`;
        const detail = `${row.location}${row.noted ? " · note" : ""}`;
        lines.push(
          truncate(
            replaceTabs(
              selected
                ? `${theme.fg("accent", "› ")}${flag}${label}${theme.fg("muted", `  ${detail}`)}`
                : `  ${flag}${label}${theme.fg("dim", `  ${detail}`)}`,
            ),
            width,
          ),
        );
      }
    }

    lines.push("");
    lines.push(
      truncate(
        theme.fg(
          "muted",
          "enter/c: discuss  i: investigate  o: overview  m: flag  n: note  s: decide/submit  /: filter  esc/q: close",
        ),
        width,
      ),
    );
    return lines;
  }
}
