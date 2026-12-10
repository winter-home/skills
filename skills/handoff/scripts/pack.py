#!/usr/bin/env python3
"""Pack the current Git work context into a handoff zip for another PC."""

import argparse
import base64
import datetime
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit, urlunsplit
import zipfile
import zlib

FORMAT_VERSION = 1

SECRET_NAMES = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore", "*.jks",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", ".npmrc", ".pypirc", ".netrc",
    "credentials*.json", "*secret*.json", "settings.local.json",
)
SECRET_NAME_ALLOW = ("*.example", "*.sample", "*.template", "*.pub")

SECRET_PATTERNS = (
    ("private-key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("openai-anthropic-key", re.compile(rb"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
    ("slack-token", re.compile(rb"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("assigned-secret", re.compile(
        rb"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
)

# Fixed diff output so the receiving side can always `git apply` it.
DIFF_FLAGS = ("--no-ext-diff", "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
              "--submodule=short", "--find-renames", "--unified=3",
              # `git add -N` files only in changes.patch, as new files; work inside a submodule stays out.
              "--ita-invisible-in-index", "--ignore-submodules=dirty")
RUN_RECORDS = (("implan", "progress.md"), ("lwork", "brief.md"), ("pwork", "brief.md"), ("rplan", "brief.md"))
BUNDLE = "git/commits.bundle"
HUNK = re.compile(rb"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
QUOTED = re.compile(rb'"(?:[^"\\]|\\.)*"')
ESCAPES = {b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v", b"f": b"\f", b"r": b"\r"}
TRACKED = "tracked (carried by git)"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
# Fixed output: unquoted UTF-8 paths, a leading space on blank context lines, UTF-8 commit messages.
GIT = ("git", "-c", "core.quotepath=off", "-c", "diff.suppressBlankEmpty=false",
       "-c", "i18n.logOutputEncoding=UTF-8")
LFS_VERSION = b"version https://git-lfs.github.com/spec/v1"
LFS_LINE = re.compile(rb"[a-z0-9.-]+ [^\n]*")
LFS_OID = re.compile(rb"sha256:[0-9a-f]{64}")
HANDOFF_DIR = "tmp/handoff"
SSH_SCHEMES = ("ssh", "git+ssh", "ssh+git")
# Git-dir entries that mark an unfinished operation, and how to name it: the same set `git status` reports
# as in progress (wt_status_get_state).
IN_PROGRESS = (("MERGE_HEAD", "merge"), ("rebase-apply", "rebase or am"), ("rebase-merge", "rebase"),
               ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert"),
               ("sequencer", "cherry-pick or revert sequence"), ("BISECT_LOG", "bisect"))


class PackError(Exception):
    pass


def git(root, *args, binary=False, check=True, stdin=None, errors=None):
    """Run git; `errors`, when given, collects stderr lines of a successful run (warnings)."""
    result = subprocess.run([*GIT, *args], cwd=root, input=stdin, capture_output=True, creationflags=NO_WINDOW)
    if check and result.returncode != 0:
        raise PackError(f"git {' '.join(args)} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    if errors is not None:
        errors += [e for e in result.stderr.decode("utf-8", "replace").splitlines() if e.strip()]
    if binary:
        return result.stdout
    return result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else None


def git_list(root, *args, paths=(), errors=None):
    out = git(root, *args, "-z", *(("--", *paths) if paths else ()), binary=True, errors=errors)
    return [p.decode("utf-8") for p in out.split(b"\0") if p]


def repo_rel(root, path):
    """Repository-relative POSIX path, normalized lexically (by the OS's own rules) so links are not followed."""
    try:
        rel = os.path.relpath(os.path.normpath(os.path.join(root, path)), root).replace(os.sep, "/")
    except ValueError:
        rel = ".."
    if rel == ".." or rel.startswith("../"):
        raise PackError(f"path is outside the repository: {path}")
    return rel


def strip_credentials(url):
    """Drop credentials from a remote URL (also behind a `<transport>::` prefix): the whole userinfo of
    scheme://user@host, where a token can sit, but only the password of an SSH URL, whose user name the
    receiver needs to connect. scp-like user@host:path carries no password and is kept."""
    if not url:
        return url
    helper, address = re.fullmatch(r"([A-Za-z][\w+.-]*::)?(.*)", url, re.S).groups()
    parts = urlsplit(address)
    if parts.scheme and parts.netloc:
        user, at, host = parts.netloc.rpartition("@")
        keep = user.partition(":")[0] + at if parts.scheme.lower() in SSH_SCHEMES else ""
        address = urlunsplit(parts._replace(netloc=keep + host))
    return (helper or "") + address


def is_secret_name(rel):
    name = PurePosixPath(rel).name
    if any(fnmatch.fnmatch(name, pat) for pat in SECRET_NAME_ALLOW):
        return False
    return any(fnmatch.fnmatch(name, pat) for pat in SECRET_NAMES)


def secret_kinds(line):
    return [kind for kind, pattern in SECRET_PATTERNS if pattern.search(line)]


def scan_secrets(label, data, **where):
    return [{"file": label, **where, "line": n, "kind": kind}
            for n, line in enumerate(data.split(b"\n"), 1) for kind in secret_kinds(line)]


def name_finding(label, path, **where):
    return [{"file": label, **where, "path": path, "kind": "secret-file-name"}] if is_secret_name(path) else []


def iter_objects(root, names):
    """(id, content) per object, streamed from one `git cat-file --batch`; missing ids are left out."""
    if not names:
        return
    with tempfile.TemporaryFile() as request:  # a file, not a pipe: git's output is read while it works
        request.write(b"".join(n.encode() + b"\n" for n in names))
        request.seek(0)
        proc = subprocess.Popen([*GIT, "cat-file", "--batch"], cwd=root, stdin=request,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        try:
            for name in names:
                header = proc.stdout.readline().split()
                if not header:
                    raise PackError("git cat-file --batch stopped early")
                if header[-1] != b"missing":
                    data = proc.stdout.read(int(header[2]))
                    proc.stdout.read(1)  # the newline after the content
                    yield name, data
        finally:
            proc.stdout.close()
            proc.wait()


def unquote(text):
    """A path as git prints it in a diff: C-quoted when it holds special characters."""
    if len(text) >= 2 and text[:1] == text[-1:] == b'"':
        text = re.sub(rb"\\([0-7]{3}|.)", lambda m: bytes([int(m[1], 8)]) if len(m[1]) == 3
                      else ESCAPES.get(m[1], m[1]), text[1:-1])
    return text.decode("utf-8", "replace")


def section_path(lines):
    """New path of one file diff (lines after `diff --git `), or None for a deletion."""
    rename = None
    for line in lines[1:]:
        if line.startswith((b"@@", b"GIT binary patch")):
            break
        if line.startswith(b"deleted file mode"):
            return None
        if line.startswith(b"+++ "):
            target = line[4:].rstrip(b"\t")  # git adds a tab after names with spaces
            return None if target == b"/dev/null" else unquote(target)[2:]
        if line.startswith(b"rename to "):  # --find-renames never reports copies
            rename = unquote(line.split(b" ", 2)[2])
    if rename:
        return rename
    head = lines[0]  # no rename here, so both sides name the same path
    if head.endswith(b'"'):
        return unquote(QUOTED.findall(head)[-1])[2:]
    same = head[2:2 + (len(head) - 5) // 2]  # head is `a/P b/P`
    return (same if head == b"a/" + same + b" b/" + same else head.rsplit(b" b/", 1)[-1]).decode("utf-8", "replace")


def apply_delta(base, delta):
    """Git's binary delta: two size varints, then copy-from-base and insert ops."""
    pos = 0
    for _ in range(2):
        while delta[pos] & 0x80:
            pos += 1
        pos += 1
    out = bytearray()
    while pos < len(delta):
        op, pos = delta[pos], pos + 1
        if op & 0x80:
            offset = size = 0
            for k in range(4):
                if op & (1 << k):
                    offset, pos = offset | delta[pos] << 8 * k, pos + 1
            for k in range(3):
                if op & (0x10 << k):
                    size, pos = size | delta[pos] << 8 * k, pos + 1
            out += base[offset:offset + (size or 0x10000)]
        else:
            out += delta[pos:pos + op]
            pos += op
    return bytes(out)


def is_lfs_pointer(data):
    """A Git LFS pointer as its spec defines it: under 1024 bytes of `key value` lines, the version line
    first, the rest in key order, with `oid sha256:<hex>` and `size <digits>`."""
    if len(data) >= 1024 or not data.endswith(b"\n"):
        return False
    first, *rest = data[:-1].split(b"\n")
    if first != LFS_VERSION or not all(LFS_LINE.fullmatch(line) for line in rest):
        return False
    pairs = [line.split(b" ", 1) for line in rest]
    keys, values = [k for k, _ in pairs], dict(pairs)
    return (keys == sorted(keys) and len(set(keys)) == len(keys)
            and LFS_OID.fullmatch(values.get(b"oid", b"")) is not None
            and values.get(b"size", b"").isdigit())


def binary_added(root, section, lines):
    """A binary file diff's new version, decoded from the patch itself, and its lines the old version lacks."""
    i = lines.index(b"GIT binary patch") + 1
    kind = lines[i].split()[0]
    data = bytearray()
    for line in lines[i + 1:]:
        if not line:
            break
        length = line[0] - 64 if line[0] <= ord("Z") else line[0] - 70  # A-Z: 1-26, a-z: 27-52
        data += base64.b85decode(line[1:])[:length]
    data = zlib.decompress(bytes(data))
    m = re.search(rb"(?m)^index ([0-9a-f]+)\.\.", section)
    old_id = m[1].decode() if m and m[1].strip(b"0") else None
    old = dict(iter_objects(root, [old_id])).get(old_id, b"") if old_id else b""
    new = data if kind == b"literal" else apply_delta(old, data)
    known = set(old.split(b"\n"))
    return new, [(n, line) for n, line in enumerate(new.split(b"\n"), 1) if line not in known]


def text_added(lines):
    """One file's text diff: the new version as far as its hunks show it from line 1 (empty when they start
    later), and the (line number, line) of its `+` lines."""
    out, shown, n, last, end = [], [], None, None, b"\n"
    for line in lines:
        if m := HUNK.match(line):
            n = int(m[1])
            if not out and not shown and n != 1:
                shown = None
        elif n is not None and line[:1] in (b"+", b" "):
            if line[:1] == b"+":
                out.append((n, line[1:]))
            if shown is not None:
                shown.append(line[1:])
            n += 1
        elif line[:1] == b"\\" and last in (b"+", b" "):
            end = b""  # "\ No newline at end of file" after a new-side line: the new version ends without one
        last = line[:1]
    return b"\n".join(shown or []) + end, out


def scan_patch(root, zpath, patch):
    """What the stored patch newly carries, read from its own bytes.

    Each file diff gives its path from its own headers; text diffs give their `+` lines, binary diffs the
    lines new to the file. Removed, context and renamed-only content is in HEAD, so a remote has it or the
    bundle scan covers it.
    Returns the findings and the paths whose new version is a Git LFS pointer.
    """
    findings, lfs = [], []
    for section in re.split(rb"(?m)^diff --git ", patch)[1:]:
        lines = section.split(b"\n")
        path = section_path(lines)
        if path is None:
            continue
        findings += name_finding(zpath, path)
        new, added = binary_added(root, section, lines) if b"GIT binary patch" in lines else text_added(lines)
        for n, line in added:
            findings += [{"file": zpath, "path": path, "line": n, "kind": kind} for kind in secret_kinds(line)]
        # A pointer is a few lines, so its hunk shows all of it from line 1. Known gap: a pointer with three
        # or more extension lines can have its version line outside the hunk and is then not reported.
        if is_lfs_pointer(new):
            lfs.append(path)
    return findings, lfs


def scan_bundle(root, commits, span):
    """What the bundle carries: each commit's message and the new file versions among its objects.
    Returns the findings and the paths of carried Git LFS pointers."""
    findings, lfs = [], []
    carried = set(git(root, "rev-list", "--objects", "--no-object-names", "--stdin", stdin=span).split())
    # Each id on its own line: git ignores a last line without a newline.
    request = "".join(c + "\n" for c in commits).encode()
    for record in git(root, "log", "--no-walk", "--stdin", "-z", "--format=%H%n%B", binary=True,
                      stdin=request).split(b"\0"):
        sha, _, message = record.partition(b"\n")
        if sha.strip():
            findings += scan_secrets(BUNDLE, message, commit=sha.strip().decode(), path="(commit message)")
    blobs, named = {}, set()  # blob id -> (commit, path) where it first appears
    # One process for all commits: each commit id is followed by its records.
    # -c: a merge lists only paths that differ from every parent, so merged-in remote files stay out.
    c = blob = None
    for token in git(root, "diff-tree", "--stdin", "-r", "-c", "--root", "--no-renames", "--no-abbrev", "-z",
                     "--diff-filter=d", binary=True, stdin=request).split(b"\0"):
        if blob is not None:  # the token after a header is its path, whatever it starts with
            path = token.decode("utf-8", "replace")
            if path not in named:  # a new path carries its name even when its content is not new
                named.add(path)
                findings += name_finding(BUNDLE, path, commit=c)
            if blob in carried:
                blobs.setdefault(blob, (c, path))
            blob = None
        elif token.startswith(b":"):
            # One colon per parent; then parents+1 modes, parents+1 ids (the last is the new one), status.
            parents = len(token) - len(token.lstrip(b":"))
            blob = token.lstrip(b":").split()[2 * parents + 1].decode()
        elif token.strip():
            c = token.strip().decode()
    for blob, data in iter_objects(root, list(blobs)):  # one blob in memory at a time
        c, path = blobs[blob]
        findings += scan_secrets(BUNDLE, data, commit=c, path=path)
        if is_lfs_pointer(data):
            lfs.append(path)
    return findings, lfs


def matches_any(rel, globs):
    rel = fold(rel)
    return any(rel == g.rstrip("/") or rel.startswith(g.rstrip("/") + "/") or fnmatch.fnmatch(rel, g)
               for g in map(fold, globs))


def mentions(text, needle):
    """Whole-path match: the path stands between delimiters, optionally written with a leading ./"""
    before = r"(?:^|(?<=[\s`'\"(\[<,;:]))(?:\./)?"
    after = r"(?=$|[\s`'\")\]>,;:]|\.(?:\s|$))"
    return re.search(before + re.escape(needle) + after, text, re.M) is not None


def fold(text):
    """Windows paths are case-insensitive; elsewhere case matters."""
    return text.lower() if os.name == "nt" else text


def run_entries(root, kind, warnings):
    """Entries under tmp/<kind>; a listing that fails goes to warnings."""
    base = root / "tmp" / kind
    if not base.is_dir():
        return []
    try:
        return sorted(base.iterdir())
    except OSError as e:
        warnings.append({"path": base.relative_to(root).as_posix(), "reason": f"cannot read: {e.strerror or e}"})
        return []


def related_run_dirs(root, plan_rel, warnings):
    """Run directories whose records name the plan, following retro's plan-path rule,
    and mkplan run directories the plan names. A file that cannot be read goes to warnings."""
    dirs = set()
    parts = PurePosixPath(plan_rel).parts
    if len(parts) >= 4 and fold(parts[0]) == "tmp" and fold(parts[1]) in {k for k, _ in RUN_RECORDS}:
        dirs.add("/".join(parts[:3]))
    needles = (fold(plan_rel), fold(root.as_posix() + "/" + plan_rel))
    for kind, record in RUN_RECORDS:
        for run in run_entries(root, kind, warnings):
            f = run / record
            try:
                if blocked(root, f.relative_to(root).as_posix()) or not f.is_file():
                    continue
                text = fold(f.read_text(encoding="utf-8", errors="replace").replace("\\", "/"))
            except OSError as e:
                warnings.append({"path": f.relative_to(root).as_posix(), "reason": f"cannot read: {e.strerror or e}"})
                continue
            if any(mentions(text, n) for n in needles):
                dirs.add(run.relative_to(root).as_posix())
    # mkplan's design comparison runs before the plan exists, so the plan names its run directory.
    try:
        plan_text = "" if blocked(root, plan_rel) else fold(
            (root / plan_rel).read_text(encoding="utf-8", errors="replace").replace("\\", "/"))
    except OSError as e:
        warnings.append({"path": plan_rel, "reason": f"cannot read: {e.strerror or e}"})
        plan_text = ""
    if plan_text:
        for run in run_entries(root, "mkplan", warnings):
            rel = run.relative_to(root).as_posix()
            if any(mentions(plan_text, fold(n)) for n in (rel, run.as_posix())) and run.is_dir():
                dirs.add(rel)
    return sorted(dirs)


def is_link(path):
    """Symlink or Windows junction (mount point), without following it."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in (
        getattr(stat, "IO_REPARSE_TAG_SYMLINK", -1), getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1))


def blocked(root, rel):
    """Why rel is not this repository's own content: a link or a nested repository on its way, or .git."""
    if rel == ".":
        return None
    parts = rel.split("/")
    if ".git" in (fold(p) for p in parts):
        return "git metadata"
    for i in range(1, len(parts) + 1):
        p = root.joinpath(*parts[:i])
        if is_link(p):
            return "link"
        if i < len(parts) and os.path.lexists(p / ".git"):
            return "nested repository"
    return None


def pathspec(rel, exclude=False):
    """Literal pathspec; case-insensitive on Windows so git returns paths in their stored case."""
    return ":(literal" + (",icase" if os.name == "nt" else "") + (",exclude" if exclude else "") + ")" + rel


def untracked(root, rel, ignored, warnings):
    """Untracked files under rel as git lists them: no .git contents, nested repositories as `dir/`,
    nothing from this script's own output area. What git could not read goes to warnings."""
    flags = () if ignored else ("--exclude-standard",)
    errors = []
    found = git_list(root, "ls-files", "--others", *flags, paths=(pathspec(rel), pathspec(HANDOFF_DIR, True)),
                     errors=errors)
    warnings += [{"path": rel, "reason": e} for e in errors]
    return found


def skip_reason(root, rel, args):
    if rel.endswith("/"):
        return "nested repository"
    if reason := blocked(root, rel):
        return reason
    low = fold(rel)
    if matches_any(rel, args.exclude):
        return "excluded"
    if is_secret_name(rel):
        return "secret file name"
    if low.startswith("tmp/") and low.endswith(".log") and not args.include_logs:
        return "log"
    return None


def fixed_state(root):
    """The state to pack, read once: HEAD's commit, and the remote-tracking tips as `^<id>` lines for
    `--stdin`, so the listing, the scan and the bundle share one range.

    Conflict stages and an unfinished merge, cherry-pick, revert or rebase cannot travel in a patch."""
    head = git(root, "rev-parse", "-q", "--verify", "HEAD", check=False)
    if not head:
        raise PackError("repository has no commits")
    unmerged = sorted({e.split("\t", 1)[1] for e in git_list(root, "ls-files", "-u")})
    if unmerged:
        raise PackError(f"unmerged paths: {', '.join(unmerged)}; resolve them and commit, or abort first")
    paths = git(root, "rev-parse", "--path-format=absolute",
                *(a for name, _ in IN_PROGRESS for a in ("--git-path", name))).splitlines()
    for path, (_, what) in zip(paths, IN_PROGRESS):
        if os.path.lexists(path):
            raise PackError(f"a {what} is in progress; finish it or abort it first")
    tips = sorted(set(git(root, "for-each-ref", "--format=%(objectname)", "refs/remotes").split()))
    return head, "".join(f"^{t}\n" for t in tips).encode()


def collect(args, root, run_dir, head, not_remote):
    span = head.encode() + b"\n" + not_remote
    ref = git(root, "symbolic-ref", "-q", "HEAD", check=False) or ""
    branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else None
    upstream = git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    remotes = {name: strip_credentials(git(root, "remote", "get-url", name, check=False))
               for name in (git(root, "remote") or "").split()}

    entries = {}  # zip path -> bytes (read once; scanned and written as is)
    skipped = []
    findings = []
    warnings = []  # what the receiver will not get back, beyond what the user chose to leave out

    executable = set()  # files/ entries with an execute bit (POSIX), for the receiver to restore
    handoff = run_dir / "HANDOFF.md"
    if not handoff.is_file():
        raise PackError(f"HANDOFF.md not found in {args.dir}")
    entries["HANDOFF.md"] = handoff.read_bytes()

    lfs = set()  # paths carried only as Git LFS pointers: the objects themselves stay behind
    for zpath, rng, wanted in (("git/changes.patch", (head,), True), ("git/staged.patch", ("--cached", head), args.staged)):
        patch = git(root, "diff", *rng, "--binary", *DIFF_FLAGS, binary=True) if wanted else b""
        if patch:
            entries[zpath] = patch
            patch_findings, patch_lfs = scan_patch(root, zpath, patch)
            findings += patch_findings
            lfs.update(patch_lfs)

    commits = git(root, "rev-list", "--stdin", stdin=span).split()
    if commits:
        bundle_findings, bundle_lfs = scan_bundle(root, commits, span)
        findings += bundle_findings
        lfs.update(bundle_lfs)
    warnings += [{"path": p, "reason": "Git LFS object not carried"} for p in sorted(lfs)]

    plan = None
    if args.plan:
        plan = repo_rel(root, args.plan[0])
        if not (root / plan).is_file():
            raise PackError(f"plan is not a file: {args.plan[0]}")
        stored = git_list(root, "ls-files", "--cached", "--others", paths=(pathspec(plan),))
        plan = stored[0] if len(stored) == 1 else plan  # as git stores it (case on Windows)
    related = related_run_dirs(root, plan, warnings) if plan else []
    run_dirs = [d for d in related if not matches_any(d, args.exclude)]
    skipped += [{"path": d, "reason": "excluded"} for d in related if d not in run_dirs]
    candidates = set(untracked(root, ".", ignored=False, warnings=warnings))
    for rel in ([plan] if plan else []) + run_dirs + [repo_rel(root, p) for p in args.include]:
        if not os.path.lexists(root / rel):
            raise PackError(f"path not found: {rel}")
        reason = "handoff output" if matches_any(rel, [HANDOFF_DIR]) else blocked(root, rel)
        found = [] if reason else untracked(root, rel, ignored=True, warnings=warnings)
        if not reason and not found:
            tracked = git_list(root, "ls-files", paths=(pathspec(rel),))
            reason = TRACKED if tracked else "no untracked files"
        if reason:
            skipped.append({"path": rel, "reason": reason})
        candidates.update(found)
    for rel in sorted(candidates):
        reason = skip_reason(root, rel, args)
        if reason:
            skipped.append({"path": rel, "reason": reason})
        else:
            try:
                entries["files/" + rel] = (root / rel).read_bytes()
                if os.name != "nt" and os.stat(root / rel).st_mode & 0o111:
                    executable.add("files/" + rel)
            except OSError as e:
                raise PackError(f"cannot read {rel}: {e}")
    left_out = next((s["reason"] for s in skipped if s["path"] == plan and s["reason"] != TRACKED), None)
    if left_out:
        raise PackError(f"the plan would be left out ({left_out}); drop --plan and copy the plan into HANDOFF.md")

    # A transcript may still be growing (the current session): --dry-run checks the original and keeps the
    # bytes it read, and the final run packs only that copy.
    for t in args.transcript:
        name = Path(t).name
        if any(fold(z) == fold("transcript/" + name) for z in entries):
            raise PackError(f"two transcripts share the name {name}; rename one copy")
        copy = run_dir / "transcript" / name
        if args.dry_run:
            if not os.path.isfile(t):
                raise PackError(f"transcript not found: {t}")
            try:
                repo_rel(root, os.path.realpath(t))  # where the file really is, past any link
            except PackError:
                pass
            else:
                raise PackError(f"transcript is inside the repository; use --include or --exclude for it: {t}")
            data = Path(t).read_bytes()
            copy.parent.mkdir(exist_ok=True)
            copy.write_bytes(data)
        elif copy.is_file():
            data = copy.read_bytes()
        else:
            raise PackError("run with --dry-run first and confirm the listing")
        entries["transcript/" + name] = data

    for zpath, data in entries.items():
        if not zpath.startswith("git/"):
            findings += scan_secrets(zpath, data)

    # The receiver starts from baseCommit (first commit on HEAD's first-parent line that a remote has),
    # then takes the bundle on top of it. None means no remote has any of them.
    unpushed = set(commits)
    chain = git(root, "rev-list", "--first-parent", f"--max-count={len(commits) + 1}", head).split()
    base = next((c for c in chain if c not in unpushed), None)
    repo = {
        "root": root.as_posix(),
        "remotes": remotes,
        "branch": branch,
        # A same-name remote branch the receiver can fast-forward to baseCommit.
        "branchOnRemote": bool(branch and base) and any(
            git(root, "merge-base", "--is-ancestor", f"refs/remotes/{r}/{branch}", base, check=False) is not None
            for r in remotes),
        "head": head,
        "baseCommit": base,
        "upstream": upstream,
    }
    return repo, entries, executable, commits, skipped, findings, warnings, plan, run_dirs


def list_entries(entries, executable):
    return [{"path": z, "size": len(d), "sha256": hashlib.sha256(d).hexdigest(),
             **({"executable": True} if z in executable else {})}
            for z, d in sorted(entries.items())]


def normalize_exclude(root, pattern):
    """Paths are normalized like --include; globs only lose a leading ./ (and get / separators on Windows)."""
    if os.sep == "\\":
        pattern = pattern.replace("\\", "/")
    if any(c in pattern for c in "*?["):
        return pattern[2:] if pattern.startswith("./") else pattern
    return repo_rel(root, pattern)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, help="handoff run directory holding HANDOFF.md")
    parser.add_argument("--plan", action="append", default=[], help="plan file; adds it and related run directories")
    parser.add_argument("--include", action="append", default=[], help="extra repository file or directory")
    parser.add_argument("--exclude", action="append", default=[], help="repository path or glob to leave out")
    parser.add_argument("--transcript", action="append", default=[], help="conversation transcript file to add")
    parser.add_argument("--staged", action="store_true", help="also store the staged diff")
    parser.add_argument("--include-logs", action="store_true", help="keep *.log files under tmp/")
    parser.add_argument("--dry-run", action="store_true", help="list contents and findings, save preview.json")
    parser.add_argument("--accept-findings", action="store_true", help="write even if secret findings remain")
    args = parser.parse_args()
    if len(args.plan) > 1:
        raise PackError("--plan can be given only once")

    root_text = git(Path.cwd(), "rev-parse", "--show-toplevel", check=False)
    if not root_text:
        raise PackError("not inside a Git repository")
    root = Path(root_text).resolve()
    args.exclude = [normalize_exclude(root, e) for e in args.exclude]
    # The zip may hold accepted secrets and transcripts: write only to an ignored run directory reached
    # without links.
    out_rel = repo_rel(root, os.path.abspath(args.dir))
    if not fold(out_rel).startswith(HANDOFF_DIR + "/"):
        raise PackError(f"--dir must be a run directory under {HANDOFF_DIR}/: {args.dir}")
    if reason := blocked(root, out_rel):
        raise PackError(f"--dir is reached through a {reason}: {args.dir}")
    if git(root, "check-ignore", "-q", out_rel + "/", check=False) is None:
        raise PackError(f"--dir is not ignored by git; add /tmp/ to .git/info/exclude first: {args.dir}")
    run_dir = root / out_rel  # the checked path, used from here on
    preview_path = run_dir / "preview.json"

    head, not_remote = fixed_state(root)
    repo, entries, executable, commits, skipped, findings, warnings, plan, run_dirs = \
        collect(args, root, run_dir, head, not_remote)
    listing = list_entries(entries, executable)
    # The whole report is what the user confirms; the final run must reproduce it exactly.
    report = {
        "repo": repo,
        "unpushedCommits": commits,  # what the bundle will carry
        "plan": plan,
        "runDirs": run_dirs,
        "entries": listing,
        "skipped": skipped,
        "warnings": warnings,
        "secretFindings": findings,
    }

    if args.dry_run:
        preview_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({**report, "preview": preview_path.resolve().as_posix()}, ensure_ascii=False, indent=2))
        return 0

    if not preview_path.is_file():
        raise PackError("run with --dry-run first and confirm the listing")
    if json.loads(preview_path.read_text(encoding="utf-8")) != report:
        report["error"] = "the report changed since --dry-run; run --dry-run again and reconfirm"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 3
    if findings and not args.accept_findings:
        report["error"] = "secret findings remain; remove them or pass --accept-findings after confirmation"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 4

    zip_path = run_dir / f"handoff-{root.name}-{run_dir.name}.zip"
    if zip_path.exists():
        raise PackError(f"output already exists: {zip_path}")

    # Intermediate files live in a directory of this run only; just the finished zip is moved out.
    with tempfile.TemporaryDirectory(dir=run_dir) as work:
        if commits:
            bundle = Path(work, "commits.bundle").resolve()
            # The bundle needs HEAD by name to record it; the checks below confirm it is still the read commit.
            # Non-sparse packing walks the same objects as the scan's `rev-list --objects`.
            span = b"HEAD\n" + not_remote
            git(root, "-c", "pack.useSparse=false", "bundle", "create", str(bundle), "--stdin", stdin=span)
            heads = git(root, "bundle", "list-heads", str(bundle)).split()
            if heads[:1] != [head] or git(root, "rev-list", "--stdin", stdin=span).split() != commits:
                report["error"] = "commits changed since they were checked; run --dry-run again and reconfirm"
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 3
            entries[BUNDLE] = bundle.read_bytes()
        manifest = {
            "format": FORMAT_VERSION,
            "createdAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "os": platform.platform(),
            "repo": repo,
            "unpushedCommits": commits,
            "plan": plan,
            "runDirs": run_dirs,
            "files": list_entries(entries, executable),
            "skipped": skipped,
            "warnings": warnings,
            "acceptedFindings": findings,
        }
        partial = Path(work, "handoff.zip")
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as zf:
            for zpath, content in sorted(entries.items()):
                if zpath in executable:
                    info = zipfile.ZipInfo(zpath, datetime.datetime.now().timetuple()[:6])
                    info.external_attr = 0o100755 << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    zf.writestr(info, content)
                else:
                    zf.writestr(zpath, content)
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        os.replace(partial, zip_path)

    report["zip"] = zip_path.resolve().as_posix()
    report["zipSize"] = zip_path.stat().st_size
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except PackError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
