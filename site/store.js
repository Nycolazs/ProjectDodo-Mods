// The Project Dodo Mod Store page. index.json is written by anyone who publishes a mod, so none of its text is
// trusted: every string goes into the page as text (textContent, append), links accept https: only, and nothing
// here builds HTML from strings.
"use strict";

(() => {
  const REPOSITORY = /^[A-Za-z0-9-]{1,39}\/[A-Za-z0-9._-]{1,100}$/.test(document.documentElement.dataset.repository)
    ? document.documentElement.dataset.repository : "Nycolazs/ProjectDodo-Mods";
  const GITHUB = "https://github.com/";
  const REPORT_URL = `${GITHUB}${REPOSITORY}/issues/new?template=report-mod.yml`;

  const KINDS = {
    nookkit: { label: "NookKit", about: "NookKit patches: they change the game's texts and data in memory." },
    luau: { label: "Luau", about: "A Luau script mod." },
    config: { label: "Config", about: "Settings or text files." },
    link: { label: "Link", about: "Hosted by its author, outside the store." },
  };
  const SORTS = ["popular", "downloads", "new", "name"];
  const MOD_ID = /^[a-z0-9][a-z0-9-]{1,46}[a-z0-9]$/;
  const LOGIN = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/;
  const SHA256 = /^[0-9a-f]{64}$/;
  const VERSION = /^\d{1,6}\.\d{1,6}\.\d{1,6}$/;
  const THUMB = /^(?:\/[^?#]*)?\/thumbs\/([a-z0-9][a-z0-9.-]{0,80}\.(?:png|jpg))$/;

  const $ = (id) => document.getElementById(id);
  const whole = new Intl.NumberFormat("en");
  const short = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
  const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  const hour = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
                                                  timeZone: "UTC" });
  const byName = new Intl.Collator("en", { sensitivity: "base", numeric: true });

  const state = { q: "", kind: "all", sort: "popular" };
  let mods = [];
  let byId = new Map();
  let loaded = false;
  let openedFromList = false;

  // ---- Untrusted data in, plain values out --------------------------------------------------------------------

  const text = (v, max = 4000) => (typeof v === "string" ? v.slice(0, max) : "");
  const count = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Math.floor(Number(v)) : 0);
  const when = (v) => { const t = Date.parse(text(v, 40)); return Number.isFinite(t) ? t : 0; };
  const fold = (s) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();

  function https(v) {
    const s = text(v, 2000);
    if (!s) return null;
    try {
      const u = new URL(s);
      return u.protocol === "https:" && !u.username && !u.password ? u.href : null;
    } catch {
      return null;
    }
  }

  // Thumbnails are copied next to this page (thumbs/); they're only ever loaded from there.
  function thumbnail(v) {
    const u = https(v);
    const m = u && THUMB.exec(new URL(u).pathname);
    return m ? `thumbs/${m[1]}` : null;
  }

  function normalize(raw) {
    if (!raw || typeof raw !== "object") return null;
    const id = text(raw.id, 48);
    const kind = typeof raw.kind === "string" && Object.hasOwn(KINDS, raw.kind) ? raw.kind : null;
    const name = text(raw.name, 60).trim();
    if (!MOD_ID.test(id) || !kind || !name) return null;
    const author = raw.author && typeof raw.author === "object" ? raw.author : {};
    const login = text(author.github, 39);
    const m = {
      id, kind, name,
      author: text(author.name, 60).trim() || login || "Unknown author",
      login: LOGIN.test(login) ? login : "",
      version: VERSION.test(text(raw.version, 20)) ? raw.version : "",
      minDodo: VERSION.test(text(raw.min_dodo_version, 20)) ? raw.min_dodo_version : "",
      gameVersion: text(raw.game_version, 20),
      license: text(raw.license, 64),
      description: text(raw.description, 1000).trim(),
      changelog: text(raw.changelog, 2000).trim(),
      tags: Array.isArray(raw.tags) ? raw.tags.filter((t) => typeof t === "string" && t).slice(0, 8)
        .map((t) => t.slice(0, 24)) : [],
      files: Array.isArray(raw.files) ? raw.files.slice(0, 200)
        .map((f) => (f && typeof f === "object" ? text(f.path, 120) : "")).filter(Boolean) : [],
      likes: count(raw.likes),
      downloads: count(raw.downloads),
      comments: count(raw.comments),
      updated: when(raw.updated_at),
      created: when(raw.created_at) || when(raw.updated_at),
      zipUrl: https(raw.zip_url),
      zipSize: count(raw.zip_size),
      sha256: SHA256.test(text(raw.zip_sha256, 64)) ? raw.zip_sha256 : "",
      issueUrl: https(raw.issue_url),
      releaseUrl: https(raw.release_url),
      homepage: https(raw.homepage),
      externalUrl: https(raw.external_url),
      thumb: thumbnail(raw.thumbnail_url),
    };
    m.haystack = fold([m.name, m.author, m.login, m.description, m.id, m.tags.join(" ")].join("\n"));
    return m;
  }

  // ---- DOM helpers: text only --------------------------------------------------------------------------------

  function h(tag, attrs, ...children) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else e.setAttribute(k, v === true ? "" : String(v));
    }
    for (const c of children) if (c != null && c !== false) e.append(c);
    return e;
  }

  function icon(name) {
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(NS, "use");
    use.setAttribute("href", `#i-${name}`);
    svg.append(use);
    return svg;
  }

  // A link out of the page: https only, never with the opener or the referrer.
  function out(label, url, cls, iconName) {
    const href = https(url);
    if (!href) return null;
    return h("a", { class: cls, href, rel: "noopener noreferrer" }, iconName ? icon(iconName) : null, label);
  }

  const plural = (n, one, many) => `${whole.format(n)} ${n === 1 ? one : many}`;
  const date = (t) => (t ? day.format(t) : "");
  const isoDate = (t) => (t ? new Date(t).toISOString() : null);

  function size(n) {
    if (n < 1024) return plural(n, "byte", "bytes");
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`;
    return `${(n / 1048576).toFixed(1)} MB`;
  }

  function thumbFor(m, cls) {
    const box = h("div", { class: `thumb ${cls} kind-${m.kind}`, "aria-hidden": "true" });
    const letter = h("span", { text: Array.from(m.name)[0].toUpperCase() });
    box.append(letter);
    if (m.thumb) {
      const img = h("img", { src: m.thumb, alt: "", loading: "lazy", decoding: "async" });
      img.addEventListener("load", () => box.classList.add("has-img"), { once: true });
      img.addEventListener("error", () => img.remove(), { once: true });
      box.append(img);
    }
    return box;
  }

  // The GitHub login, when it says more than the name shown (anyone can call themselves "Project Dodo team").
  const handle = (m) => m.login && m.login.toLowerCase() !== m.author.toLowerCase();

  function badge(kind) {
    return h("span", { class: `badge kind-${kind}`, title: KINDS[kind].about }, KINDS[kind].label);
  }

  // ---- The list ----------------------------------------------------------------------------------------------

  function matches(m, words) {
    return words.every((w) => m.haystack.includes(w));
  }

  function sorted(list) {
    const cmp = {
      popular: (a, b) => b.likes - a.likes || b.downloads - a.downloads || byName.compare(a.name, b.name),
      downloads: (a, b) => b.downloads - a.downloads || b.likes - a.likes || byName.compare(a.name, b.name),
      new: (a, b) => b.updated - a.updated || byName.compare(a.name, b.name),
      name: (a, b) => byName.compare(a.name, b.name) || a.id.localeCompare(b.id),
    }[state.sort];
    return list.sort(cmp);
  }

  function card(m) {
    const link = h("a", { class: "card-link", href: `#${m.id}` }, m.name);
    link.addEventListener("click", () => { openedFromList = true; });
    const by = h("p", { class: "card-by" }, "by ", h("span", { class: "who" }, m.author),
                 handle(m) ? h("span", { class: "login" }, ` @${m.login}`) : null);
    const head = h("div", { class: "card-head" }, thumbFor(m, "thumb-card"),
                   h("div", { class: "card-title" }, h("h3", null, link), by));
    const facts = h("p", { class: "card-kind" }, badge(m.kind),
                    m.version ? h("span", { class: "ver" }, `v${m.version}`) : null);
    const foot = h("p", { class: "card-foot" },
      h("span", { class: "metric" }, icon("like"), h("span", { class: "num" }, short.format(m.likes)),
        h("span", { class: "vh" }, m.likes === 1 ? " like" : " likes")),
      h("span", { class: "metric" }, icon("download"), h("span", { class: "num" }, short.format(m.downloads)),
        h("span", { class: "vh" }, m.downloads === 1 ? " download" : " downloads")),
      m.updated ? h("span", { class: "metric metric-date" }, icon("clock"),
        h("time", { datetime: isoDate(m.updated) }, h("span", { class: "vh" }, "Updated "), date(m.updated))) : null);
    return h("li", { class: `card kind-${m.kind}` }, head, facts, h("p", { class: "card-desc" }, m.description), foot);
  }

  function render() {
    const list = $("list");
    const status = $("status");
    const words = fold(state.q).split(/\s+/).filter(Boolean);
    const found = mods.filter((m) => matches(m, words));
    const counts = { all: found.length, nookkit: 0, luau: 0, config: 0, link: 0 };
    for (const m of found) counts[m.kind] += 1;
    for (const span of document.querySelectorAll("[data-count]")) {
      span.textContent = loaded ? whole.format(counts[span.dataset.count]) : "";
    }
    const shown = sorted(found.filter((m) => state.kind === "all" || m.kind === state.kind));
    list.replaceChildren(...shown.map(card));
    list.setAttribute("aria-busy", "false");

    $("toolbar").hidden = !mods.length;
    if (!mods.length) {
      status.textContent = "No mods yet.";
      showNotice("empty");
    } else if (!shown.length) {
      status.textContent = "No mod matches.";
      showNotice("nomatch");
    } else {
      hideNotice();
      status.textContent = shown.length === mods.length ? plural(mods.length, "mod", "mods")
        : `Showing ${whole.format(shown.length)} of ${plural(mods.length, "mod", "mods")}`;
    }
  }

  function hideNotice() {
    $("notice").hidden = true;
    $("status").classList.remove("vh");
  }

  function showNotice(what) {
    const notice = $("notice");
    notice.hidden = false;
    $("status").classList.add("vh"); // the notice says it
    notice.className = `notice notice-${what}`;
    if (what === "empty") {
      notice.replaceChildren(
        h("div", null,
          h("h3", null, "No mods yet"),
          h("p", null, "The store is open and the first mod could be yours. You can publish one from your browser in a "
            + "few minutes, with no Git needed."),
          h("p", { class: "notice-actions" },
            out("Publish a mod", `${GITHUB}${REPOSITORY}/blob/main/CONTRIBUTING.md`, "btn btn-primary"),
            out("What the store accepts", `${GITHUB}${REPOSITORY}/blob/main/docs/RULES.md`, "btn btn-quiet"))));
    } else if (what === "nomatch") {
      const where = state.kind === "all" ? "" : ` among the ${KINDS[state.kind].label} mods`;
      const reset = h("button", { type: "button", class: "btn btn-quiet" }, "Clear the search and filters");
      reset.addEventListener("click", () => {
        Object.assign(state, { q: "", kind: "all" });
        syncControls();
        saveQuery();
        render();
        $("q").focus();
      });
      notice.replaceChildren(h("div", null,
        h("h3", null, state.q ? `Nothing matches “${state.q}”${where}` : `No mods${where} yet`),
        h("p", null, "Check the spelling, try fewer words, or look in every kind."),
        h("p", { class: "notice-actions" }, reset)));
    } else {
      const retry = h("button", { type: "button", class: "btn btn-primary" }, "Try again");
      retry.addEventListener("click", load);
      notice.replaceChildren(
        h("span", { class: "notice-icon" }, icon("warn")),
        h("div", null,
          h("h3", null, "The mod list didn't load"),
          h("p", null, "Check your connection and try again. The list is rebuilt every hour, so if it fails again "
            + "it should be back in a few minutes."),
          h("p", { class: "notice-actions" }, retry,
            out("Browse the mods on GitHub", `${GITHUB}${REPOSITORY}/tree/main/mods`, "btn btn-quiet"))));
    }
  }

  function renderStats(index) {
    const stats = $("stats");
    if (!mods.length) {
      stats.replaceChildren("No mods are published yet.");
    } else {
      const likes = mods.reduce((s, m) => s + m.likes, 0);
      const downloads = mods.reduce((s, m) => s + m.downloads, 0);
      const strong = (s) => h("strong", null, s);
      stats.replaceChildren(strong(plural(mods.length, "mod", "mods")), ", downloaded ",
                            strong(plural(downloads, "time", "times")), " and liked ",
                            strong(plural(likes, "time", "times")), ".");
    }
    const generated = when(index && index.generated_at);
    $("refresh").textContent = generated
      ? `Likes and downloads are refreshed every hour. Last refresh: ${hour.format(generated)} UTC.`
      : "Likes and downloads are refreshed every hour.";
  }

  // ---- The detail panel --------------------------------------------------------------------------------------

  function fact(label, ...value) {
    return [h("dt", null, label), h("dd", null, ...value)];
  }

  function steps(...items) {
    return h("ol", { class: "steps" }, ...items.map((i) => h("li", null, ...[].concat(i))));
  }

  function detail(m) {
    const body = [];
    const author = [h("span", { class: "who" }, m.author)];
    if (m.login) {
      author.push(" (", out(`@${m.login}`, `${GITHUB}${m.login}`, "login"), " on GitHub)");
    }
    body.push(h("div", { class: "d-head" }, thumbFor(m, "thumb-detail"),
      h("div", null,
        h("p", { class: "d-kind" }, badge(m.kind), m.version ? h("span", { class: "ver" }, `v${m.version}`) : null),
        h("h2", { id: "d-title" }, m.name),
        h("p", { class: "d-by" }, "by ", ...author))));

    const source = `${GITHUB}${REPOSITORY}/tree/main/mods/${m.id}`;
    const actions = h("div", { class: "d-actions" });
    if (m.kind === "link") {
      actions.append(out("Author's page", m.externalUrl, "btn btn-primary", "external") || "");
    } else {
      const dl = out("Download", m.zipUrl, "btn btn-primary", "download")
        || out("Release page", m.releaseUrl, "btn btn-primary", "external");
      if (dl && m.zipUrl && m.zipSize) dl.append(h("span", { class: "btn-note" }, size(m.zipSize)));
      if (dl) actions.append(dl);
    }
    for (const a of [out("Like on GitHub", m.issueUrl, "btn btn-ghost", "like"),
                     out("Source", source, "btn btn-ghost", "source")]) if (a) actions.append(a);
    body.push(actions);

    if (m.kind === "link") {
      body.push(h("div", { class: "callout callout-warn" }, icon("warn"),
        h("p", null, h("strong", null, "The store doesn't check this mod's files. "),
          "They're hosted on the author's own page, and may contain game files or anything else. Download them only "
          + "if you trust the author.",
          m.externalUrl ? null : " This mod's link isn't a secure https:// address, so the store doesn't show it.")));
    } else if (m.kind === "luau") {
      body.push(h("div", { class: "callout" }, icon("warn"),
        h("p", null, h("strong", null, "This is a script. "),
          "A Luau mod can do anything the game can, so the launcher installs it turned off and asks before you "
          + "turn it on.")));
    }

    body.push(h("section", { class: "d-section" }, h("h3", null, "About"),
      h("p", { class: "prose" }, m.description || "No description.")));

    if (m.tags.length) {
      body.push(h("ul", { class: "tags", "aria-label": "Tags" }, ...m.tags.map((t) => h("li", null, t))));
    }

    if (m.changelog) {
      body.push(h("section", { class: "d-section" },
        h("h3", null, m.version ? `What's new in ${m.version}` : "What's new"),
        h("p", { class: "prose" }, m.changelog)));
    }

    const facts = h("dl", { class: "facts" });
    if (m.version) facts.append(...fact("Version", m.version));
    if (m.minDodo) facts.append(...fact("Needs", `Project Dodo ${m.minDodo} or newer`));
    if (m.gameVersion) facts.append(...fact("Game version", m.gameVersion));
    if (m.license) facts.append(...fact("Licence", m.license));
    facts.append(...fact("Likes", whole.format(m.likes)), ...fact("Downloads", whole.format(m.downloads)));
    if (m.updated) facts.append(...fact("Updated", h("time", { datetime: isoDate(m.updated) }, date(m.updated))));
    if (m.created && m.created !== m.updated) {
      facts.append(...fact("First published", h("time", { datetime: isoDate(m.created) }, date(m.created))));
    }
    if (m.issueUrl) {
      facts.append(...fact("Comments", out(m.comments ? plural(m.comments, "comment", "comments")
        : "Ask the author a question", m.issueUrl, null)));
    }
    if (m.homepage) facts.append(...fact("Homepage", out(new URL(m.homepage).host, m.homepage, null)));
    body.push(h("section", { class: "d-section" }, h("h3", null, "Details"), facts));

    body.push(installSection(m));

    if (m.files.length) {
      body.push(h("details", { class: "files" },
        h("summary", null, `Files in this mod (${whole.format(m.files.length)})`),
        h("ul", null, ...m.files.map((f) => h("li", null, h("code", null, f))))));
    }

    if (m.sha256 && m.kind !== "link") {
      const copy = h("button", { type: "button", class: "btn btn-quiet btn-small" }, "Copy");
      const said = h("span", { class: "vh", role: "status" });
      const done = (label, message) => {
        copy.textContent = label;
        said.textContent = message;
        setTimeout(() => { copy.textContent = "Copy"; said.textContent = ""; }, 2500);
      };
      const failed = () => done("Select it to copy", "Couldn't copy: select the SHA-256 to copy it");
      copy.addEventListener("click", () => {
        if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") { failed(); return; }
        navigator.clipboard.writeText(m.sha256).then(() => done("Copied", "SHA-256 copied"), failed);
      });
      body.push(h("div", { class: "hash" },
        h("p", null, "SHA-256 of the zip, to check a download made by hand:"),
        h("p", { class: "hash-row" }, h("code", null, m.sha256), copy, said)));
    }

    body.push(h("p", { class: "d-report" }, out("Report this mod", REPORT_URL, null, "flag"),
      " if it breaks the rules, contains game files, or isn't its uploader's work."));
    return body;
  }

  // The first step of an install by hand: where the zip is, as far as the index says.
  function downloadStep(m) {
    if (m.zipUrl) return ["Download the zip with the ", h("strong", null, "Download"), " button above."];
    const release = out("its release page", m.releaseUrl, null);
    if (release) return ["Download the zip from ", release, "."];
    return ["Download the zip from the store's ", out("Releases", `${GITHUB}${REPOSITORY}/releases`, null), "."];
  }

  function installSection(m) {
    const sec = h("section", { class: "d-section install" }, h("h3", null, "Install"));
    const inMods = (...rest) => [h("strong", null, "Mods"), " \u2192 ", ...rest];
    if (m.kind === "link") {
      sec.append(h("p", null, "This mod isn't hosted here, so the launcher can't install it from the store. Follow the "
        + "instructions on the author's page. If it gives you a zip with a romfs folder, import it in the launcher: ",
        ...inMods(h("strong", null, "Import zip")), "."));
      return sec;
    }
    if (m.kind === "config") {
      sec.append(
        h("p", null, "The launcher can't install a config mod by itself: in its Mod Store, this mod's ",
          h("strong", null, "Download"), " button opens the mod's release page."),
        h("div", { class: "how" }, h("h4", null, "By hand"),
          steps(downloadStep(m), "Unzip it and open the mod's notes (README.md).",
                "Follow the notes to put each file where it goes.")));
      return sec;
    }
    const needs = m.minDodo ? ` (${m.minDodo} or newer)` : "";
    sec.append(
      h("div", { class: "how" }, h("h4", null, "In the launcher"),
        steps([`Open the Project Dodo launcher${needs} and go to `, ...inMods(h("strong", null, "Mod Store")), "."],
        [`Find \u201c${m.name}\u201d and click `, h("strong", null, "Install"), "."],
        m.kind === "luau" ? "It's installed turned off. Turn it on in Mods when you're ready; the launcher asks first."
          : "The launcher checks the download against the store's list and turns the mod on. Updates show up there "
            + "too.")),
      h("div", { class: "how" }, h("h4", null, "By hand"),
        steps(downloadStep(m),
        ["In the launcher, open ", ...inMods(h("strong", null, "Import zip")), " and pick the file."],
        "Play: the mod applies the next time the game starts.")));
    return sec;
  }

  function notFound(id) {
    const back = h("button", { type: "button", class: "btn btn-primary" }, "See all mods");
    back.addEventListener("click", () => $("detail").close());
    return [h("div", { class: "d-missing" },
      h("h2", { id: "d-title" }, "This mod isn't in the store"),
      h("p", null, `No mod has the id “${id}”. It may have been renamed or taken down.`),
      h("p", null, back))];
  }

  function route() {
    const dialog = $("detail");
    let id = "";
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { id = ""; }
    if (!MOD_ID.test(id)) {
      openedFromList = false;
      if (dialog.open) dialog.close();
      return;
    }
    if (!loaded) return;
    const m = byId.get(id);
    $("d-body").replaceChildren(...(m ? detail(m) : notFound(id)));
    document.title = m ? `${m.name} - Project Dodo Mod Store` : "Project Dodo Mod Store";
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    $("d-close").focus();
  }

  function setupDialog() {
    const dialog = $("detail");
    $("d-close").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
    dialog.addEventListener("close", () => {
      document.title = "Project Dodo Mod Store";
      const id = location.hash.slice(1);
      if (!MOD_ID.test(id)) return;
      if (openedFromList) {
        openedFromList = false;
        history.back();
      } else {
        history.replaceState(history.state, "", location.pathname + location.search);
      }
      const link = document.querySelector(`.card-link[href="#${CSS.escape(id)}"]`);
      if (link) link.focus();
    });
    window.addEventListener("hashchange", route);
  }

  // ---- Controls and the URL ------------------------------------------------------------------------------------

  function readQuery() {
    const p = new URLSearchParams(location.search);
    state.q = (p.get("q") || "").slice(0, 100);
    const kind = p.get("kind");
    state.kind = kind && Object.hasOwn(KINDS, kind) ? kind : "all";
    state.sort = SORTS.includes(p.get("sort")) ? p.get("sort") : "popular";
  }

  function saveQuery() {
    const p = new URLSearchParams();
    if (state.q.trim()) p.set("q", state.q.trim());
    if (state.kind !== "all") p.set("kind", state.kind);
    if (state.sort !== "popular") p.set("sort", state.sort);
    const qs = p.toString();
    history.replaceState(history.state, "", location.pathname + (qs ? `?${qs}` : "") + location.hash);
  }

  function syncControls() {
    $("q").value = state.q;
    $("sort").value = state.sort;
    for (const r of document.querySelectorAll('input[name="kind"]')) r.checked = r.value === state.kind;
  }

  function setupControls() {
    let timer = 0;
    $("toolbar").addEventListener("submit", (e) => e.preventDefault());
    $("q").addEventListener("input", () => {
      state.q = $("q").value.slice(0, 100);
      render();
      clearTimeout(timer);
      timer = setTimeout(saveQuery, 300);
    });
    $("sort").addEventListener("change", () => { state.sort = $("sort").value; saveQuery(); render(); });
    $("kinds").addEventListener("change", (e) => {
      if (e.target.name !== "kind") return;
      state.kind = e.target.value;
      saveQuery();
      render();
    });
  }

  const THEMES = ["auto", "light", "dark"];
  const THEME_LABEL = { auto: "automatic", light: "light", dark: "dark" };
  const THEME_ICON = { auto: "auto", light: "sun", dark: "moon" };

  function setupTheme() {
    const button = $("theme");
    const show = (t) => {
      $("theme-label").textContent = `Theme: ${THEME_LABEL[t]}`;
      button.querySelector("use").setAttribute("href", `#i-${THEME_ICON[t]}`);
      button.title = "Change the colour theme (automatic follows your system)";
    };
    let theme = document.documentElement.dataset.theme || "auto";
    show(theme);
    button.addEventListener("click", () => {
      theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length];
      if (theme === "auto") delete document.documentElement.dataset.theme;
      else document.documentElement.dataset.theme = theme;
      try {
        if (theme === "auto") localStorage.removeItem("dodo-theme");
        else localStorage.setItem("dodo-theme", theme);
      } catch {
        // Not saved: it lasts until the page is closed.
      }
      show(theme);
    });
  }

  // ---- Loading -----------------------------------------------------------------------------------------------

  function load() {
    hideNotice();
    $("toolbar").hidden = false;
    $("list").setAttribute("aria-busy", "true");
    $("status").textContent = "Loading the mods…";
    fetch("index.json", { cache: "no-cache", credentials: "omit" })
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((index) => {
        if (!index || typeof index !== "object" || !Array.isArray(index.mods)) throw new Error("not an index");
        const seen = new Set();
        mods = index.mods.slice(0, 5000).map(normalize).filter((m) => m && !seen.has(m.id) && seen.add(m.id));
        byId = new Map(mods.map((m) => [m.id, m]));
        loaded = true;
        renderStats(index);
        render();
        route();
      })
      .catch(() => {
        loaded = false;
        $("list").replaceChildren();
        $("toolbar").hidden = true;
        $("list").setAttribute("aria-busy", "false");
        $("status").textContent = "The mod list didn't load.";
        $("stats").textContent = "The mod counts aren't available right now.";
        showNotice("error");
      });
  }

  readQuery();
  syncControls();
  setupControls();
  setupTheme();
  setupDialog();
  load();
})();
