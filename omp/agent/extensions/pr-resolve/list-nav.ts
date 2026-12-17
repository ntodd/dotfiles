// Cursor, paging, and "/" filter state for the custom list views. It has no pi-tui imports so
// node --test can load it; the views decode raw input with pi-tui's decodeKey and pass the result.
//
// pr-review/list-nav.ts and pr-resolve/list-nav.ts are identical copies. Each extension is linked
// into omp on its own, so they don't import from each other.

/** A decoded key: `id` is pi-tui's key name ("up", "pageDown", "k", "shift+k"); `text` is set for printable input. */
export interface NavKey {
  id: string;
  text?: string;
}

export interface PageRow<T> {
  item: T;
  selected: boolean;
}

export class ListNav<T> {
  readonly #items: readonly T[];
  readonly #haystack: (item: T) => string;
  readonly #window: number;
  #cursor = 0;
  #offset = 0;
  #query = "";
  #filtering = false;

  constructor(items: readonly T[], haystack: (item: T) => string, window = 14) {
    this.#items = items;
    this.#haystack = haystack;
    this.#window = Math.max(1, window);
  }

  get filtering(): boolean {
    return this.#filtering;
  }

  get query(): string {
    return this.#query;
  }

  visible(): readonly T[] {
    const needle = this.#query.trim().toLowerCase();
    if (!needle) return this.#items;
    return this.#items.filter(item => this.#haystack(item).toLowerCase().includes(needle));
  }

  current(): T | undefined {
    const rows = this.visible();
    return rows[Math.min(this.#cursor, rows.length - 1)];
  }

  /** Rows inside the scroll window, moved as needed to keep the cursor visible. */
  page(): PageRow<T>[] {
    const rows = this.visible();
    if (rows.length === 0) return [];
    this.#cursor = Math.min(this.#cursor, rows.length - 1);
    if (this.#cursor < this.#offset) this.#offset = this.#cursor;
    if (this.#cursor >= this.#offset + this.#window) this.#offset = this.#cursor - this.#window + 1;
    this.#offset = Math.min(this.#offset, Math.max(0, rows.length - this.#window));
    return rows
      .slice(this.#offset, this.#offset + this.#window)
      .map((item, position) => ({ item, selected: this.#offset + position === this.#cursor }));
  }

  /**
   * Returns true when the key was consumed. While the filter prompt is open every key is
   * consumed, so action letters become search text instead of firing.
   */
  handleKey(key: NavKey): boolean {
    if (this.#filtering) {
      this.#handleFilterKey(key);
      return true;
    }
    if (key.id === "escape" && this.#query) {
      this.#setQuery("");
      return true;
    }
    if (key.id === "/") {
      this.#filtering = true;
      this.#cursor = 0;
      return true;
    }
    const count = this.visible().length;
    if (count === 0) return false;
    switch (key.id) {
      case "up":
      case "k":
        this.#move(-1, count);
        return true;
      case "down":
      case "j":
        this.#move(1, count);
        return true;
      case "pageUp":
        this.#cursor = Math.max(0, this.#cursor - this.#window);
        return true;
      case "pageDown":
        this.#cursor = Math.min(count - 1, this.#cursor + this.#window);
        return true;
      case "home":
        this.#cursor = 0;
        return true;
      case "end":
        this.#cursor = count - 1;
        return true;
      default:
        return false;
    }
  }

  #handleFilterKey(key: NavKey): void {
    switch (key.id) {
      case "escape":
        this.#filtering = false;
        this.#setQuery("");
        return;
      case "enter":
        this.#filtering = false;
        return;
      case "backspace":
        this.#setQuery(this.#query.slice(0, -1));
        return;
      case "up":
        this.#move(-1, this.visible().length);
        return;
      case "down":
        this.#move(1, this.visible().length);
        return;
      default:
        if (key.text !== undefined) this.#setQuery(this.#query + key.text);
    }
  }

  #setQuery(query: string): void {
    this.#query = query;
    this.#cursor = 0;
  }

  #move(delta: number, count: number): void {
    if (count === 0) return;
    this.#cursor = (Math.min(this.#cursor, count - 1) + delta + count) % count;
  }
}
