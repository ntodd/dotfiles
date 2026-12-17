import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { ListNav, type NavKey } from "./list-nav.ts";

const key = (id: string): NavKey => ({ id });
const char = (text: string): NavKey => ({ id: text, text });
const type = (nav: ListNav<string>, text: string) => {
  for (const ch of text) nav.handleKey(char(ch));
};

const ROWS = ["alpha check", "bravo jest", "charlie kotlin", "delta", "echo"];
const nav = (items: string[] = ROWS, window = 14) => new ListNav(items, item => item, window);

describe("ListNav filter", () => {
  it("treats j and k as search text while filtering", () => {
    const list = nav();
    assert.equal(list.handleKey(char("/")), true);
    type(list, "jest");
    assert.equal(list.query, "jest");
    assert.deepEqual(list.visible(), ["bravo jest"]);

    list.handleKey(key("backspace"));
    list.handleKey(key("backspace"));
    list.handleKey(key("backspace"));
    list.handleKey(key("backspace"));
    type(list, "kotlin");
    assert.deepEqual(list.visible(), ["charlie kotlin"]);
  });

  it("matches case-insensitively and points current at the first match", () => {
    const list = nav();
    list.handleKey(key("down"));
    list.handleKey(char("/"));
    type(list, "CHECK");
    assert.deepEqual(list.visible(), ["alpha check"]);
    assert.equal(list.current(), "alpha check");
  });

  it("consumes action letters while filtering", () => {
    const list = nav();
    list.handleKey(char("/"));
    for (const ch of ["q", "x", "c", "s"]) {
      assert.equal(list.handleKey(char(ch)), true, `${ch} should be consumed`);
    }
    assert.equal(list.query, "qxcs");
  });

  it("ignores non-printable keys while filtering without leaving filter mode", () => {
    const list = nav();
    list.handleKey(char("/"));
    assert.equal(list.handleKey(key("ctrl+a")), true);
    assert.equal(list.filtering, true);
    assert.equal(list.query, "");
  });

  it("moves with arrow keys while filtering", () => {
    const list = nav();
    list.handleKey(char("/"));
    type(list, "a");
    assert.equal(list.current(), "alpha check");
    list.handleKey(key("down"));
    assert.equal(list.current(), "bravo jest");
    list.handleKey(key("up"));
    list.handleKey(key("up"));
    assert.equal(list.current(), "delta");
  });

  it("keeps the query on enter, then clears it on escape", () => {
    const list = nav();
    list.handleKey(char("/"));
    type(list, "delta");
    list.handleKey(key("enter"));
    assert.equal(list.filtering, false);
    assert.deepEqual(list.visible(), ["delta"]);

    assert.equal(list.handleKey(key("escape")), true);
    assert.equal(list.query, "");
    assert.equal(list.visible().length, ROWS.length);
  });

  it("clears and exits on escape while typing", () => {
    const list = nav();
    list.handleKey(char("/"));
    type(list, "echo");
    list.handleKey(key("escape"));
    assert.equal(list.filtering, false);
    assert.equal(list.query, "");
  });

  it("leaves escape and enter to the view when no filter is active", () => {
    const list = nav();
    assert.equal(list.handleKey(key("escape")), false);
    assert.equal(list.handleKey(key("enter")), false);
    assert.equal(list.handleKey(char("q")), false);
  });

  it("returns no current row when the filter matches nothing", () => {
    const list = nav();
    list.handleKey(char("/"));
    type(list, "zzz");
    assert.deepEqual(list.visible(), []);
    assert.equal(list.current(), undefined);
    assert.deepEqual(list.page(), []);
  });
});

describe("ListNav navigation", () => {
  it("wraps with j/k and arrows", () => {
    const list = nav();
    list.handleKey(char("k"));
    assert.equal(list.current(), "echo");
    list.handleKey(char("j"));
    assert.equal(list.current(), "alpha check");
    list.handleKey(key("up"));
    assert.equal(list.current(), "echo");
    list.handleKey(key("down"));
    assert.equal(list.current(), "alpha check");
  });

  it("pages by the window size and clamps at the ends", () => {
    const list = nav(ROWS, 2);
    list.handleKey(key("pageDown"));
    assert.equal(list.current(), "charlie kotlin");
    list.handleKey(key("pageDown"));
    list.handleKey(key("pageDown"));
    assert.equal(list.current(), "echo");
    list.handleKey(key("pageUp"));
    assert.equal(list.current(), "charlie kotlin");
    list.handleKey(key("home"));
    assert.equal(list.current(), "alpha check");
    list.handleKey(key("end"));
    assert.equal(list.current(), "echo");
  });

  it("does not consume navigation keys on an empty list", () => {
    const list = nav([]);
    assert.equal(list.handleKey(char("j")), false);
    assert.equal(list.handleKey(key("pageDown")), false);
    assert.equal(list.current(), undefined);
  });
});

describe("ListNav page", () => {
  it("scrolls the window to keep the cursor visible", () => {
    const list = nav(ROWS, 3);
    assert.deepEqual(
      list.page().map(row => [row.item, row.selected]),
      [
        ["alpha check", true],
        ["bravo jest", false],
        ["charlie kotlin", false],
      ],
    );

    list.handleKey(key("end"));
    assert.deepEqual(
      list.page().map(row => [row.item, row.selected]),
      [
        ["charlie kotlin", false],
        ["delta", false],
        ["echo", true],
      ],
    );

    list.handleKey(key("up"));
    list.handleKey(key("up"));
    list.handleKey(key("up"));
    assert.deepEqual(
      list.page().map(row => row.item),
      ["bravo jest", "charlie kotlin", "delta"],
    );
  });
});
