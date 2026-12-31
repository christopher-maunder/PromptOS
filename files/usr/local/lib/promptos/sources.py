"""Finds where a program can be installed from when Debian itself does not have it.

Nothing here installs anything or trusts the model: every way found is shown to the user, who picks one.
Outside repositories come only from extrepo, the list Debian reviews and signs, with each one's key.
"""
import asyncio, gzip, lzma, os, re
import httpx, yaml

INDEX = "https://extrepo-team.pages.debian.net/extrepo-data/debian/trixie/index.yaml"
EARLY = re.compile(r"nightly|beta|testing|insider|unstable|preview|proposed|daily|master|developer|canary|(^|[-_.])(dev|rc|candidate|dbg|dbgsym|debug)($|[-_.])")
FILLER = {"the", "a", "an", "app", "application", "program", "software", "desktop", "client", "browser", "editor", "repo", "repository", "for", "and", "of",
          "official", "stable", "release", "packages", "package", "from", "by", "debian", "linux", "apt", "with", "to", "install", "latest", "com", "org", "io"}
squash = lambda s: re.sub(r"[^a-z0-9+]", "", s.lower())
tokens = lambda s: [w for w in re.findall(r"[a-z0-9+]+", s.lower()) if w not in FILLER]
# What people call a program when neither its repository nor its package says so.
KNOWN = {"vscode": ("vscode", "code"), "vs code": ("vscode", "code"), "visual studio code": ("vscode", "code"), "code": ("vscode", "code"),
         "chrome": ("google_chrome", "google-chrome-stable"), "google chrome": ("google_chrome", "google-chrome-stable"), "google-chrome": ("google_chrome", "google-chrome-stable"),
         "docker": ("docker-ce", "docker-ce"), "docker engine": ("docker-ce", "docker-ce"), "edge": ("edge", "microsoft-edge-stable"), "microsoft edge": ("edge", "microsoft-edge-stable"),
         "sublime": ("sublime_stable", "sublime-text"), "sublime text": ("sublime_stable", "sublime-text"), "brave": ("brave_release", "brave-browser"),
         "nodejs": ("node_24.x", "nodejs"), "node": ("node_24.x", "nodejs"), "gh": ("github-cli", "gh"), "github cli": ("github-cli", "gh"), "teams": ("teams-for-linux", "teams-for-linux"),
         "teamviewer": ("teamviewer_default", "teamviewer"), "opera": ("opera_stable", "opera-stable"), "terraform": ("hashicorp", "terraform"), "vagrant": ("hashicorp", "vagrant"),
         "packer": ("hashicorp", "packer"), "claude code": ("anthropic-claude-code", "claude-code"), "wine": ("winehq", "winehq-stable"),
         "mongodb": ("mongodb", "mongodb-org"), "mongo": ("mongodb", "mongodb-org")}


LONGEST = 12  # seconds for one place to answer, all its files together: a slow site must not hold up the rest


async def get(http, url, limit=30_000_000):
    """The contents of an address, or None. Remembers places that did not answer properly."""
    try:
        async with http.stream("GET", url, follow_redirects=True) as r:
            if r.status_code != 200:
                if r.status_code in (403, 429) or r.status_code >= 500:
                    http.silent.add(httpx.URL(url).host)
                return None
            data = b""
            async for part in r.aiter_bytes():
                data += part
                if len(data) > limit:
                    return None
            return data
    except httpx.InvalidURL:
        return None
    except httpx.HTTPError:
        http.silent.add(httpx.URL(url).host)
        return None


def match_repos(index, term):
    """The reviewed repositories that fit what the user called the program, best first."""
    want, words, known = squash(term), tokens(term), KNOWN.get(term.lower().strip(), ("",))[0]
    found = []
    for name, r in index.items():
        early = bool(EARLY.search(name)) and not EARLY.search(term.lower())
        base = squash(re.sub(r"[-_](stable|release|ce|default|oss)$", "", name))
        desc = tokens(r.get("description") or "")
        if name == known:
            score = 100
        elif base == want or squash(name) == want:
            score = 90
        elif words and all(w in tokens(name.replace("_", " ")) for w in words):
            score = 70
        elif words and len(want) > 3 and all(w in desc for w in words) and len(desc) <= len(words) + 4:
            score = 50
        else:
            continue
        found.append((early, -score, len(name), name))
    return [n for _, _, _, n in sorted(found)[:3]]


def lists(repo):
    """Addresses of the package lists of one repository, for this kind of computer."""
    source, extra = repo["source"], repo.get("components") or []
    if "amd64" not in (source.get("Architectures") or "amd64").split():
        return []
    uri = source["URIs"].split()[0].rstrip("/")
    suites = source["Suites"].split()
    if suites[0].endswith("/"):  # a flat repository has no sections
        return [f"{uri}/{suites[0].strip('./')}/Packages".replace("//Packages", "/Packages")]
    return [f"{uri}/dists/{s}/{c}/binary-amd64/Packages" for s in suites[:2] for c in (source.get("Components") or source.get("components") or "main").replace("<COMPONENTS>", " ".join(extra)).split()[:4]]


def parse(text):
    """name -> short description, for the programs in a package list."""
    out = {}
    for block in text.split("\n\n"):
        f = dict(re.findall(r"^(Package|Architecture|Description):[ \t]*(.*)$", block, re.M))
        if f.get("Package") and f.get("Architecture") in ("amd64", "all"):
            out[f["Package"]] = f.get("Description", "")
    return out


def pick(packages, term, repo, about):
    """The package in this repository that is the program itself, or None."""
    want, hints = squash(term), set(tokens(term) + tokens(repo.replace("_", " ")))
    about = set(tokens(about))

    def score(p):
        words = tokens(p.replace("_", "-"))
        s = 100 * (squash(p) == want) + 40 * sum(w in hints or w in want for w in words) + 10 * sum(w in about for w in words)
        s += 15 * bool(re.search(r"[-_](desktop|stable|client|browser|launcher|text|cli)$", p))
        s -= 12 * sum(w not in hints and w not in about and not w.isdigit() for w in words) + 60 * bool(EARLY.search(p)) * (not EARLY.search(term.lower()))
        s -= 80 * bool(re.search(r"(keyring|-common|-data|-dev|-doc|-libs?|-plugins?|-headers|-l10n|-locale)($|-)|^lib", p))
        return s, -len(p), p
    best = max(map(score, packages), default=(0, 0, None))
    return best[2] if best[0] >= 20 else None


async def packages_of(http, repo):
    async def one(url):
        for ext, open_ in ((".xz", lzma.decompress), (".gz", gzip.decompress), ("", bytes)):
            data = await get(http, url + ext)
            if data is not None:
                try:
                    return parse(open_(data).decode(errors="replace"))
                except (OSError, EOFError, lzma.LZMAError):
                    pass
        return {}
    out = {}
    for d in await asyncio.gather(*map(one, lists(repo))):
        out |= d
    return out


async def repositories(http, terms):
    """Ways to install from the maker's own repository."""
    raw = await get(http, INDEX) or await get(http, INDEX)  # everything depends on this one, so try twice
    if raw is None:
        return []
    http.silent.discard(httpx.URL(INDEX).host)
    index, names = yaml.safe_load(raw), []
    for t in terms:
        names += [(n, t) for n in match_repos(index, t) if n not in [x for x, _ in names]]

    async def check(name, term):
        r = index[name]
        about = r.get("description") or name
        have, sure = await packages_of(http, r), KNOWN.get(term.lower().strip(), ("", ""))
        p = (sure[1] if sure[1] in have else None) if name == sure[0] else pick(have, term, name, about)
        site = re.sub(r"^https?://([^/]+).*", r"\1", r["source"]["URIs"].split()[0])
        return p and {"kind": "repo", "repo": name, "package": p, "label": f"Add repository ({site})",
                      "about": f"{about.strip().splitlines()[0][:90]}, from {site}. Installs {p}. The repository stays on this computer, so updates come from there too."}

    async def limited(name, term):
        try:
            return await asyncio.wait_for(check(name, term), LONGEST)
        except asyncio.TimeoutError:
            http.silent.add(httpx.URL(index[name]["source"]["URIs"].split()[0]).host)
    # The one we know to be right needs no comparison with others.
    known = [(n, t) for n, t in names if KNOWN.get(t.lower().strip(), ("",))[0] == n]
    for group in (known, [x for x in names if x not in known][:4]):
        ways = [w for w in await asyncio.gather(*(limited(n, t) for n, t in group)) if w]
        if ways:
            return ways[:1]
    return []


async def pypi(http, term):
    name = term.lower().strip().replace(" ", "-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]+", name):
        return []
    raw = await get(http, f"https://pypi.org/pypi/{name}/json")
    if raw is None:
        return []
    i = httpx.Response(200, content=raw).json()["info"]
    # A matching name proves nothing here: it must belong to a well-known project of that name.
    links = " ".join([i.get("home_page") or ""] + list((i.get("project_urls") or {}).values()))
    home = next((m for m in re.findall(r"github\.com/([\w.-]+/[\w.-]+)", links) if squash(m.split("/")[1].removesuffix(".git")) in (squash(name), squash(name) + "cli")), None)
    raw = home and await get(http, f"https://api.github.com/repos/{home.removesuffix('.git')}")
    stars = httpx.Response(200, content=raw).json().get("stargazers_count", 0) if raw else 0
    if stars < 500:
        return []
    return [{"kind": "pypi", "package": name, "label": "Install from PyPI",
             "about": f"{name}, a Python program: \"{(i.get('summary') or 'no description')[:100]}\". From github.com/{home}, {stars:,} stars."}]


async def github(http, term):
    """A ready-made Linux build on the project's own release page."""
    want = squash(term)
    r = await get(http, "https://api.github.com/search/repositories?per_page=10&q=" + "+".join(re.findall(r"[A-Za-z0-9.-]+", term)) + "+in:name")
    if r is None:
        return []
    for repo in httpx.Response(200, content=r).json().get("items", []):
        if squash(repo["name"]) not in (want, want + "desktop", want + "app") or repo["stargazers_count"] < 200 or repo["archived"]:
            continue
        rel = await get(http, f"https://api.github.com/repos/{repo['full_name']}/releases/latest")
        files = httpx.Response(200, content=rel).json().get("assets", []) if rel else []
        ok = [f for f in files if not re.search(r"arm|aarch|i386|i686|armv|riscv|ppc", f["name"].lower())]
        for ext, kind in ((".deb", "deb"), (".appimage", "appimage")):
            hit = next((f for f in ok if f["name"].lower().endswith(ext)), None)
            if hit:
                return [{"kind": kind, "package": re.sub(r"[^a-z0-9-]", "-", repo["name"].lower()), "url": hit["browser_download_url"], "digest": hit.get("digest") or "",
                         "label": "Download from GitHub", "about": f"{hit['name']} ({hit['size'] // 1_000_000} MB) from github.com/{repo['full_name']}, {repo['stargazers_count']:,} stars. It will not update by itself."}]
    return []


async def ways(terms, flathub=()):
    """Every way to install a program Debian does not have, best first, and the places that did not answer. terms: names for the same program."""
    terms = list(dict.fromkeys(t.strip() for t in terms if t.strip()))
    async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=5), headers={"User-Agent": "PromptOS"}) as http:
        http.silent = set()
        out = await repositories(http, terms)
        out += [{"kind": "flathub", "package": i, "label": "Install from Flathub", "about": f"{n} ({i}) from Flathub, a public Linux app store. This can be a large download."} for i, n in flathub][:1]
        if not out:  # last resorts, where anyone can publish
            async def limited(find, host):
                try:
                    return await asyncio.wait_for(find(http, terms[0]), LONGEST)
                except asyncio.TimeoutError:
                    http.silent.add(host)
                    return []
            for part in await asyncio.gather(limited(github, "api.github.com"), limited(pypi, "pypi.org")):
                out += part
        return out, sorted(http.silent)
