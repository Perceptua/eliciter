"""Configuration, path wiring, and the one import that makes eliciter possible.

eliciter does not reimplement indexia's client. It puts `indexia/scripts` on the
path and imports `notelib` — the same module `add-note.sh` and the provocation
digest use — so a query here and a query there are the same query. `bootstrap()`
is what makes that import legal: notelib's `Arcade` reads BASE_URL / DB /
ARCADEDB_ROOT_PASSWORD from the environment and exits if any is missing, and
those come from indexia's `docker/.env`, which is the only place the password
is stored.

Read-only by construction, not by contract: nothing here hands out a writable handle.
`corpus.connect()` returns a gated `readonly.ReadOnlyGraph`, and `tests/test_readonly.py`
fails the build if any module in this project builds an `Arcade` of its own. What you write
in response to a prompt goes back through indexia's own workflows (`staging/`,
`add-note.sh`), which is where the Op log and embed-on-commit live.
See README §"Read-only, structurally".
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The sibling repos (indexia, perceptua, audua) are expected next to this checkout, so the
# defaults follow wherever the projects directory lives; .env overrides any of them.
PROJECTS = os.path.dirname(ROOT)

DEFAULTS = {
    "ELICITER_INDEXIA_ROOT": os.path.join(PROJECTS, "indexia"),
    "ELICITER_PERCEPTUA_POSTS": os.path.join(PROJECTS, "perceptua", "_posts"),
    "ELICITER_MISC_DIR": os.path.join(ROOT, "misc"),
    "ELICITER_TWEETS_DIR": os.path.join(ROOT, "tweets"),
    "ELICITER_BOOKS_DIR": os.path.join(ROOT, "books"),
    "ELICITER_AUDUA_ROOT": os.path.join(PROJECTS, "audua", "processing", "output"),
    "ELICITER_ARXIV_LOOKBACK_DAYS": "7",
    "ELICITER_ARXIV_MAX_RESULTS": "300",
    "ELICITER_ARXIV_DELAY": "3.0",
    "ELICITER_ARXIV_KEEP": "3",
    # 8473 deliberately: 8420 is indexia's UI, and 8080/8765 are asked to stay free.
    "ELICITER_UI_PORT": "8473",
}


def _load_env_file(path):
    """Parse a KEY=value file into a dict. Deliberately minimal: no export, no
    interpolation, no quotes beyond a single surrounding pair — that is all
    indexia's docker/.env uses, and a fuller parser would be a second, subtly
    different reading of a file someone else owns."""
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[k.strip()] = v
    return out


def _apply(env, override=False):
    for k, v in env.items():
        if override or k not in os.environ:
            os.environ[k] = v


PATH_SETTINGS = ("ELICITER_INDEXIA_ROOT", "ELICITER_PERCEPTUA_POSTS", "ELICITER_AUDUA_ROOT",
                 "ELICITER_MISC_DIR", "ELICITER_TWEETS_DIR", "ELICITER_BOOKS_DIR")


def _resolve_paths():
    """Make every path setting absolute: `~` expands, and a relative value (e.g.
    `../indexia` in .env) is taken relative to this repo, not to whatever directory
    the command happened to be run from."""
    for k in PATH_SETTINGS:
        v = os.environ.get(k)
        if v:
            os.environ[k] = os.path.normpath(os.path.join(ROOT, os.path.expanduser(v)))


def bootstrap():
    """Load config, export what notelib needs, and put indexia/scripts on sys.path.

    Order matters and is the whole point: eliciter's own `.env` is read first but
    never overrides a variable already exported by the shell wrapper, then
    indexia's `docker/.env` supplies the secret and the port. Idempotent.
    """
    _apply(_load_env_file(os.path.join(ROOT, ".env")))
    _apply(DEFAULTS)
    _resolve_paths()

    indexia_root = os.environ["ELICITER_INDEXIA_ROOT"]
    scripts = os.path.join(indexia_root, "scripts")
    if not os.path.isdir(scripts):
        raise SystemExit(
            f"indexia not found at {indexia_root} — set ELICITER_INDEXIA_ROOT in "
            f"{os.path.join(ROOT, '.env')} to wherever the indexia repo lives")

    ix = _load_env_file(os.path.join(indexia_root, "docker", ".env"))
    if not ix.get("ARCADEDB_ROOT_PASSWORD"):
        raise SystemExit(
            f"no ARCADEDB_ROOT_PASSWORD in {indexia_root}/docker/.env — eliciter reads "
            "indexia's secret rather than keeping a second copy; fill that file in first")
    _apply(ix)

    # notelib.Arcade reads exactly these three.
    port = os.environ.get("INDEXIA_HTTP_PORT", "2480")
    os.environ.setdefault("BASE_URL", os.environ.get("INDEXIA_URL", f"https://localhost:{port}"))
    os.environ.setdefault("DB", os.environ.get("INDEXIA_DB", "indexia"))

    if scripts not in sys.path:
        sys.path.insert(0, scripts)


# ---- typed accessors --------------------------------------------------------
# Read after bootstrap(). Each coerces once, so a bad value fails at startup with
# the name of the setting rather than deep inside a scoring loop.

# The interest profile's starting point, used only until `state/interests.json` exists
# (`scripts/interests.sh init` seeds the profile from these). Not settings: the profile is
# the one place these lists are tuned, so there is no .env variable to override them.
DEFAULT_INTERESTS = [
    "agency", "agents", "goal-directed behaviour", "collective intelligence",
    "basal cognition", "morphogenesis", "causal emergence", "alignment",
    "learnable novelty", "autopoiesis", "self-organization", "active inference",
    "developmental biology", "cognitive boundaries"]
DEFAULT_EXCLUDE = ["benchmark", "leaderboard", "refactor", "payment", "vulnerability",
                   "malware", "software engineering", "code generation"]
DEFAULT_CATEGORIES = ["cs.AI", "cs.LG", "cs.NE", "q-bio.NC", "nlin.AO"]


def _num(name, cast):
    raw = os.environ.get(name, DEFAULTS.get(name, ""))
    try:
        return cast(raw)
    except (TypeError, ValueError):
        raise SystemExit(f"{name}={raw!r} is not a valid {cast.__name__}")


def s(name):
    return os.environ.get(name, DEFAULTS.get(name, ""))


def i(name):
    return _num(name, int)


def f(name):
    return _num(name, float)


def categories():
    """The arxiv categories a sweep pulls from. In `state/interests.json` with the other
    lists, and tuned the same way; `DEFAULT_CATEGORIES` until the profile exists."""
    got = _profile_list("categories")
    return got if got is not None else list(DEFAULT_CATEGORIES)


def _profile_list(name):
    """One list from `state/interests.json`, or None when there is no profile yet."""
    from . import interests as profile        # lazy: that module imports this one
    data = profile.load()
    return list(data[name]) if data is not None else None


def interests():
    """What you have said you care about, independent of what you have written about.

    This is the one knob worth revisiting regularly: it is how a sweep learns about an
    interest before the corpus has a note on it. It lives in `state/interests.json` and is
    tuned by the `tune-interests` skill; `DEFAULT_INTERESTS` stands in for a checkout with
    no profile yet.
    """
    got = _profile_list("interests")
    return got if got is not None else list(DEFAULT_INTERESTS)


def exclude():
    """Terms that disqualify a paper. The counterweight to `interests()`.

    Needed because bag-of-words has no way to tell your sense of a word from the field's:
    `agents` means Levin's cells to you and LLM tool-callers to most of cs.AI in 2026, and
    the sweep cannot separate them without being told. Same home as `interests()`:
    `state/interests.json`, with `DEFAULT_EXCLUDE` until it exists.
    """
    got = _profile_list("exclude")
    return got if got is not None else list(DEFAULT_EXCLUDE)


def posts_dir():
    return os.environ["ELICITER_PERCEPTUA_POSTS"]


def misc_dir():
    """Where ad-hoc writing lives: dropped .txt/.md files, plus images a skill has already
    converted to markdown. Gitignored — this is the user's own material, not eliciter's, and
    is read through the same gate as the other sources even though it lives in this repo."""
    d = os.environ["ELICITER_MISC_DIR"]
    os.makedirs(d, exist_ok=True)
    return d


def tweets_dir():
    """Where your tweets live, one `.md` per tweet. Gitignored for the same reason misc/ is:
    it is your own writing, not eliciter's to publish. Read through the gate like every
    other source; the one sanctioned writer is `tweetstore.py` (import, and "posted")."""
    d = os.environ["ELICITER_TWEETS_DIR"]
    os.makedirs(d, exist_ok=True)
    return d


def books_dir():
    """Your reading list outside arxiv, one `.md` per book. Gitignored like misc/ and
    tweets/: it is a record of your reading, not eliciter's to publish. Read through the
    gate; the one sanctioned writer is `bookstore.py` (adding a book, updating one)."""
    d = os.environ["ELICITER_BOOKS_DIR"]
    os.makedirs(d, exist_ok=True)
    return d


def audua_root():
    return os.environ["ELICITER_AUDUA_ROOT"]


def out_dir(name):
    """A writable output directory under the project root, created on demand."""
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d
