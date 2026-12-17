// The command handler re-invokes `ctx.ui.custom()` after every action, so this view keeps no
// state between mounts and rebuilds from the latest resolve state.
//
// Keys: up/down or j/k move, pgup/pgdn/home/end page, / filters (enter keeps the filter, esc
// clears it), plus the item and list actions listed in the help line.

import type { Theme } from "@oh-my-pi/pi-coding-agent";
import { decodeKey } from "@oh-my-pi/pi-tui/driver/input/keys";
import { replaceTabs, truncate } from "@oh-my-pi/pi-tui/text/width";
import { ListNav } from "./list-nav.ts";

export type FeedbackListAction =
  | { kind: "overview" }
  | { kind: "toggle-select"; index: number }
  | { kind: "disposition"; index: number }
  | { kind: "edit-response"; index: number }
  | { kind: "edit-note"; index: number }
  | { kind: "chat"; index: number }
  | { kind: "investigate"; index: number }
  | { kind: "fix"; index: number }
  | { kind: "verify"; index: number }
  | { kind: "refresh" }
  | { kind: "submit" }
  | { kind: "close" };

export interface FeedbackRow {
  index: number;
  status: string;
  kind: string;
  location: string;
  title: string;
  selected: boolean;
  noted: boolean;
  outdated: boolean;
}

const INDEXED_ACTIONS: Record<string, FeedbackListAction["kind"]> = {
  enter: "chat",
  x: "toggle-select",
  d: "disposition",
  r: "edit-response",
  n: "edit-note",
  c: "chat",
  i: "investigate",
  f: "fix",
  v: "verify",
};

function statusColor(status: string): "error" | "warning" | "success" | "muted" | "accent" {
  if (status === "untriaged") return "warning";
  if (status === "accepted" || status === "fixed") return "accent";
  if (status === "verified" || status === "disputed" || status === "resolved") return "success";
  if (status === "deferred" || status === "replied") return "muted";
  return "error";
}

export class FeedbackList {
  #theme: Theme;
  #done: (result: FeedbackListAction) => void;
  #items: FeedbackRow[];
  #header: string;
  #nav: ListNav<FeedbackRow>;

  constructor(theme: Theme, items: FeedbackRow[], header: string, done: (result: FeedbackListAction) => void) {
    this.#theme = theme;
    this.#items = items;
    this.#header = header;
    this.#done = done;
    this.#nav = new ListNav(items, row => `${row.status} ${row.kind} ${row.location} ${row.title}`);
  }

  handleInput(data: string): void {
    const key = decodeKey(data, {});
    if (!key) return;
    if (this.#nav.handleKey(key)) return;
    const id = key.id;
    if (id === "escape" || id === "q") {
      this.#done({ kind: "close" });
      return;
    }
    const indexed = INDEXED_ACTIONS[id];
    if (indexed) {
      const current = this.#nav.current();
      if (current) this.#done({ kind: indexed, index: current.index } as FeedbackListAction);
      return;
    }
    if (id === "o") this.#done({ kind: "overview" });
    else if (id === "u") this.#done({ kind: "refresh" });
    else if (id === "s") this.#done({ kind: "submit" });
  }

  render(width: number): string[] {
    const theme = this.#theme;
    const nav = this.#nav;
    const lines: string[] = [truncate(replaceTabs(theme.fg("accent", this.#header)), width), ""];

    if (nav.filtering || nav.query) {
      const caret = nav.filtering ? "▏" : "";
      lines.push(truncate(replaceTabs(theme.fg("muted", `filter: ${nav.query}${caret}`)), width));
    }

    const page = nav.page();
    if (this.#items.length === 0) {
      lines.push(truncate(theme.fg("success", "No feedback to triage."), width));
    } else if (page.length === 0) {
      lines.push(truncate(theme.fg("muted", "No matches. Press esc to clear the filter."), width));
    } else {
      for (const { item: row, selected } of page) {
        const marker = row.selected ? "* " : "  ";
        const label = `${theme.fg(statusColor(row.status), row.status.toUpperCase())}  ${row.title}`;
        const suffix = [row.kind === "check" ? "check" : "", row.outdated ? "outdated" : "", row.noted ? "note" : ""]
          .filter(Boolean)
          .join(" · ");
        const detail = suffix ? `${row.location} · ${suffix}` : row.location;
        lines.push(
          truncate(
            replaceTabs(
              selected
                ? `${theme.fg("accent", "› ")}${marker}${label}${theme.fg("muted", `  ${detail}`)}`
                : `  ${marker}${label}${theme.fg("dim", `  ${detail}`)}`,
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
          "enter/c discuss  i investigate  f fix  v verify  d status  r reply  x select  u refresh  s submit  o overview  / filter  q close",
        ),
        width,
      ),
    );
    return lines;
  }
}
