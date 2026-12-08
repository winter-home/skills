#!/usr/bin/env python3
"""Check and apply a handoff zip to this repository: commits by fast-forward, patches, then files/.

Run with --dry-run first: it verifies the zip, extracts it into the run directory, checks this repository
against the manifest and saves the report (preview.json). The final run applies only when the same report
comes out again and it lists no problems. Branches are never switched or created, and an existing file is
replaced only when named with --overwrite, its old content kept under the run directory's overwritten/.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
import zipfile

FORMAT_VERSION = 1
TAKEOVER_DIR = "tmp/takeover"
BUNDLE = "git/commits.bundle"
CHANGES = "git/changes.patch"
STAGED = "git/staged.patch"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
GIT = ("git", "-c", "core.quotepath=off")
IN_PROGRESS = (("MERGE_HEAD", "merge"), ("rebase-apply", "rebase or am"), ("rebase-merge", "rebase"),
               ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert"),
               ("sequencer", "cherry-pick or revert sequence"), ("BISECT_LOG", "bisect"))


class UnpackError(Exception):
    pass


def git(root, *args, binary=False, check=True, env=None):
    result = subprocess.run([*GIT, *args], cwd=root, capture_output=True, creationflags=NO_WINDOW,
                            env={**os.environ, **env} if env else None)
    if check and result.returncode != 0:
        raise UnpackError(f"git {' '.join(args)} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    if binary:
        return result.stdout
    return result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else None


IGNORE_CASE = os.name == "nt"  # replaced by this repository's core.ignorecase once the root is known


def fold(text):
    """Paths compared as the file system does: case-insensitively where core.ignorecase is set."""
    return text.lower() if IGNORE_CASE else text


def repo_rel(root, path):
    try:
        rel = os.path.relpath(os.path.normpath(os.path.join(root, path)), root).replace(os.sep, "/")
    except ValueError:
        rel = ".."
    if rel == ".." or rel.startswith("../"):
        raise UnpackError(f"path is outside the repository: {path}")
    return rel


def remote_key(url):
    """The repository a remote URL names, so SSH and HTTPS forms of one repository compare equal."""
    url = re.sub(r"^[A-Za-z][\w+.-]*::", "", url.strip())
    parts = urlsplit(url)
    if parts.scheme and parts.netloc:
        host, path = parts.hostname or "", parts.path
    elif m := re.fullmatch(r"(?:[^@/:]+@)?([^/:]+):(.+)", url):
        host, path = m[1], m[2]
    else:
        return url.rstrip("/")  # a local path
    path = path.strip("/").lower()
    return f"{host.lower()}/{path.removesuffix('.git')}"


def safe_member(name):
    """A zip member name that stays inside the extraction directory."""
    # An empty name or one starting with "/" yields an empty part.
    return "\\" not in name and ":" not in name and all(part not in ("", ".", "..") for part in name.split("/"))


def read_zip(path):
    """The zip's manifest and its listed members, checked against the manifest's sizes and sha256."""
    try:
        zf = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise UnpackError(f"cannot open the zip: {e}")
    with zf:
        names = zf.namelist()
        if "manifest.json" not in names:
            raise UnpackError("manifest.json is missing; this is not a handoff zip")
        raw = zf.read("manifest.json")
        manifest = json.loads(raw)
        if manifest.get("format") != FORMAT_VERSION:
            raise UnpackError(f"unsupported handoff format: {manifest.get('format')}")
        listed = {f["path"]: f for f in manifest["files"]}
        if len(listed) != len(manifest["files"]) or sorted(names) != sorted([*listed, "manifest.json"]):
            raise UnpackError("zip members do not match the manifest's file list")
        bad = [n for n in listed if not safe_member(n)]
        if bad or len({fold(n) for n in names}) != len(names):
            raise UnpackError(f"unsafe or colliding member names: {bad or 'case collision'}")
        data = {}
        for name, entry in listed.items():
            content = zf.read(name)
            if len(content) != entry["size"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise UnpackError(f"size or sha256 mismatch: {name}")
            data[name] = content
    data["manifest.json"] = raw  # extracted with the rest
    return manifest, data


def temp_index(root, work, head, patch):
    """Paths and statuses the patch gives when applied to head's tree in a scratch index; raises if it does
    not apply."""
    env = {"GIT_INDEX_FILE": str(Path(work, "index"))}
    git(root, "read-tree", head, env=env)
    git(root, "apply", "--cached", "--binary", str(patch), env=env)
    return name_status(git(root, "diff-index", "--cached", "-z", "--name-status", "--no-renames", head,
                           binary=True, env=env))


def name_status(out):
    """{path: status} from `-z --name-status` output."""
    tokens = [t.decode("utf-8") for t in out.split(b"\0") if t]
    return dict(zip(tokens[1::2], tokens[0::2]))


def blocking_parent(root, rel, gone):
    """A parent of rel that exists here as something other than a directory and is not removed first."""
    parts = rel.split("/")
    for i in range(1, len(parts)):
        prefix = "/".join(parts[:i])
        p = root / prefix
        if os.path.lexists(p) and not os.path.isdir(p) and fold(prefix) not in gone:
            return prefix
    return None


def check(root, run_dir, manifest, data, overwrite, branch):
    """What applying would do, and the problems that stop it. `overwrite` lists files/ targets the user
    agreed to replace; `branch` is the branch the user chose instead of the manifest's."""
    repo, problems = manifest["repo"], []
    head, base = repo["head"], repo["baseCommit"]
    target = branch or repo["branch"]
    current_head = git(root, "rev-parse", "-q", "--verify", "HEAD", check=False)
    ref = git(root, "symbolic-ref", "-q", "HEAD", check=False) or ""
    current_branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else None
    # Compared and reported by the repository they name, so no credential in a local URL is printed.
    local = {n: remote_key(git(root, "remote", "get-url", n, check=False) or "")
             for n in (git(root, "remote") or "").split()}

    # Without a base commit no remote holds these commits, so only shared history (below) can tie the
    # repositories together.
    if base and repo["remotes"] and not {remote_key(u) for u in repo["remotes"].values()} & set(local.values()):
        problems.append("no remote of this repository matches the manifest's remotes")
    if git(root, "status", "--porcelain", "--untracked-files=no", check=False):
        problems.append("tracked files have uncommitted changes; commit or stash them first")
    paths = git(root, "rev-parse", "--path-format=absolute",
                *(a for name, _ in IN_PROGRESS for a in ("--git-path", name))).splitlines()
    problems += [f"a {what} is in progress; finish it or abort it first"
                 for path, (_, what) in zip(paths, IN_PROGRESS) if os.path.lexists(path)]

    has = lambda c: git(root, "cat-file", "-e", f"{c}^{{commit}}", check=False) is not None
    if base and not has(base):
        problems.append(f"base commit {base} is not in this repository; fetch from the remote first")
    elif BUNDLE in data and not has(head):
        # Objects only: no ref, branch or FETCH_HEAD is written.
        if git(root, "fetch", "--no-tags", "--no-write-fetch-head", str(run_dir / BUNDLE), "HEAD",
               check=False) is None:
            problems.append("the commit bundle could not be fetched into this repository")
    have_head = has(head)
    if not have_head and not problems:
        problems.append(f"HEAD commit {head} is not in this repository")

    # Where this repository must stand: on the manifest's branch, or the one the user chose (detached if
    # neither), at a commit that fast-forwards to head.
    placed = current_branch == target and current_head is not None and have_head and git(
        root, "merge-base", "--is-ancestor", current_head, head, check=False) is not None
    start = None
    # Without head's objects ancestry cannot be judged; the fetch problem above comes first.
    if not placed and (have_head or not base):
        problems.append(f"this repository is not on branch {target or '(detached)'} at a commit that "
                        "fast-forwards to the manifest's HEAD")
        start = start_point(root, run_dir, repo, target, current_head, have_head)

    # Judge restoring against the state after the fast-forward and the patches.
    changes, staged, ff_added, ff_removed = {}, {}, set(), set()
    if have_head and current_head:
        if placed and current_head != head:
            ff = name_status(git(root, "diff", "--name-status", "-z", "--no-renames", current_head, head,
                                 binary=True))
            ff_added = {p for p, st in ff.items() if st == "A"}
            ff_removed = {p for p, st in ff.items() if st == "D"}
        with tempfile.TemporaryDirectory(dir=run_dir) as work:
            for zpath, out in ((CHANGES, changes), (STAGED, staged)):
                if zpath in data:
                    try:
                        out.update(temp_index(root, work, head, run_dir / zpath))
                    except UnpackError as e:
                        problems.append(f"{zpath} does not apply to the manifest's HEAD: {e}")
    patch_added = {p for p, st in changes.items() if st == "A"}
    patch_removed = {p for p, st in changes.items() if st == "D"}
    # In apply order: what exists or is gone once the fast-forward and then the patch are done.
    created = (ff_added - patch_removed) | patch_added
    gone = (ff_removed - patch_added) | patch_removed
    created_f, gone_f = {fold(p) for p in created}, {fold(p) for p in gone}

    restore, conflicts = [], []
    real_root = os.path.realpath(root)
    agreed = {fold(o) for o in overwrite}
    for f in manifest["files"]:
        if not f["path"].startswith("files/"):
            continue
        rel = f["path"][len("files/"):]
        dest = root / rel
        entry = {"path": rel, "size": f["size"], **({"executable": True} if f.get("executable") else {})}
        if ".git" in (fold(p) for p in rel.split("/")):
            problems.append(f"files/ entry inside .git: {rel}")
        elif os.path.commonpath([real_root, os.path.realpath(dest.parent)]) != real_root:
            problems.append(f"files/ entry would be written outside the repository: {rel}")
        elif fold(rel) in created_f:
            problems.append(f"files/ entry is also created by the commits or patch: {rel}")
        elif parent := blocking_parent(root, rel, gone_f):
            problems.append(f"files/ entry needs directory {parent}, which exists here as a file: {rel}")
        elif os.path.lexists(dest) and fold(rel) not in gone_f:  # a path the patch removes is free again
            regular = os.path.isfile(dest) and not os.path.islink(dest)
            if regular and dest.read_bytes() == data[f["path"]]:
                entry["same"] = True  # already there as is: nothing to write
            elif not regular or git(root, "ls-files", "--", rel):
                problems.append(f"files/ entry exists here as a tracked file, directory or link: {rel}")
            elif fold(rel) in agreed:
                entry["overwrite"] = True
            else:
                conflicts.append(rel)
        restore.append(entry)
    if conflicts:
        problems.append("files/ entries differ from existing files; overwrite only with the user's consent: "
                        + ", ".join(conflicts))
    # Each is written at some step, even if removed later. A path the fast-forward removes is free, also for a
    # case-only rename on a case-insensitive file system.
    ff_removed_f = {fold(p) for p in ff_removed}
    for p in sorted(ff_added | patch_added):
        if fold(p) in ff_removed_f:
            continue
        if os.path.lexists(root / p):
            problems.append(f"path to be created already exists (untracked or ignored): {p}")
        elif parent := blocking_parent(root, p, gone_f):
            problems.append(f"path to be created needs directory {parent}, which exists here as a file: {p}")

    ff = None
    if placed and current_head != head:
        log = git(root, "log", "--format=%h %s", f"{current_head}..{head}")
        ff = {"from": current_head, "to": head, "commits": log.splitlines()}
    # Commits the remote got after the handoff (or not yet fetched here): reported, not applied.
    ahead = None
    upstream = repo["upstream"] or (f"origin/{repo['branch']}" if repo["branch"] else None)
    if upstream and have_head and git(root, "rev-parse", "-q", "--verify", f"refs/remotes/{upstream}^{{commit}}",
                                      check=False):
        n = int(git(root, "rev-list", "--count", f"{head}..refs/remotes/{upstream}"))
        ahead = {"ref": upstream, "commits": n} if n else None

    return {
        "branch": target,
        "current": {"branch": current_branch, "head": current_head, "remotes": local},
        "fastForward": ff,
        "upstreamAhead": ahead,
        "changes": changes,
        "staged": staged,
        "restore": restore,
        "conflicts": conflicts,
        "problems": problems,
        "start": start,
    }


def start_point(root, run_dir, repo, branch, current_head, have_head):
    """Where to start when this repository is not placed: the commands for the user, never run here."""
    head, base = repo["head"], repo["baseCommit"]
    related = have_head and current_head and git(root, "merge-base", current_head, head, check=False)
    if not base and not related:
        # No remote holds these commits and this repository does not share their history: start from a
        # clone of the bundle, which records HEAD only (detached), with the manifest's remotes.
        new, cmds = "<new directory>", [f'git clone "{(run_dir / BUNDLE).as_posix()}" <new directory>']
        remotes = repo["remotes"]
        cmds += [f"git -C {new} remote set-url origin {remotes['origin']}" if "origin" in remotes
                 else f"git -C {new} remote remove origin"]
        cmds += [f"git -C {new} remote add {n} {u}" for n, u in remotes.items() if n != "origin"]
        cmds += [f"git -C {new} checkout -b {branch}"] if branch else []
        return {"action": "clone the bundle into a new directory and continue there", "commit": head,
                "branch": branch, "commands": cmds}
    commit = base or head
    if branch is None:
        return {"action": "detach at the start commit", "commit": commit,
                "commands": [f"git checkout --detach {commit}"]}
    local = git(root, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False)
    if local and git(root, "merge-base", "--is-ancestor", local, head, check=False) is not None:
        return {"action": "continue on the existing branch; the takeover fast-forwards it", "commit": commit,
                "branch": branch, "commands": [f"git checkout {branch}"]}
    if local:
        return {"action": "the branch has diverged: ask the user for a new name, create it at the start "
                          "commit and run again with --branch <new name>",
                "commit": commit, "branch": branch, "commands": [f"git checkout -b <new name> {commit}"]}
    upstream = repo["upstream"]
    return {"action": "create the branch at the start commit", "commit": commit, "branch": branch,
            "commands": [f"git checkout -b {branch} {commit}"]
            + ([f"git branch --set-upstream-to={upstream}"] if upstream and branch == repo["branch"] else [])}


def extract(run_dir, data):
    for name, content in data.items():
        path = run_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def apply(root, run_dir, report):
    """Fast-forward, patch, restore; reports how far it got if a step fails."""
    done = []
    try:
        if report["fastForward"]:
            git(root, "merge", "--ff-only", report["fastForward"]["to"])
            done.append("fast-forward")
        if report["changes"]:
            # Submodule pointer changes are not applied to the work tree (a known limit of `git apply`).
            git(root, "apply", "--binary", str(run_dir / CHANGES))
            done.append(CHANGES)
        if report["staged"]:
            git(root, "apply", "--cached", "--binary", str(run_dir / STAGED))
            done.append(STAGED)
        if report["changes"]:
            # Paths new to HEAD, renamed ones included, stay in `git diff HEAD` as `git add -N` left them;
            # staged.patch already put the staged ones in the index.
            added = sorted(p for p, st in report["changes"].items() if st == "A" and p not in report["staged"])
            for i in range(0, len(added), 100):
                git(root, "add", "--intent-to-add", "--force", "--", *added[i:i + 100],
                    env={"GIT_LITERAL_PATHSPECS": "1"})
            # A removed path that files/ brings back was untracked (`git rm --cached`): drop it from the index
            # too, unless staged.patch did.
            restored = {r["path"] for r in report["restore"]}
            untracked = sorted(p for p, st in report["changes"].items()
                               if st == "D" and p in restored and p not in report["staged"])
            for i in range(0, len(untracked), 100):
                git(root, "update-index", "--force-remove", "--", *untracked[i:i + 100])
        for r in report["restore"]:
            target = root / r["path"]
            if r.get("overwrite"):  # agreed by the user; the old content is kept in the run directory
                backup = run_dir / "overwritten" / r["path"]
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(target.read_bytes())
            if not r.get("same"):
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, "wb" if r.get("overwrite") else "xb") as out:
                    out.write((run_dir / "files" / r["path"]).read_bytes())
            if r.get("executable") and os.name != "nt":
                mode = os.stat(target).st_mode
                os.chmod(target, mode | (mode & 0o444) >> 2)
        if report["restore"]:
            done.append("files/")
    except (UnpackError, OSError) as e:
        raise UnpackError(f"stopped after {done or 'nothing'}: {e}")
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", help="handoff zip file")
    parser.add_argument("--dir", required=True, help=f"run directory under {TAKEOVER_DIR}/")
    parser.add_argument("--overwrite", action="append", default=[],
                        help="repository path of a differing files/ entry the user agreed to replace")
    parser.add_argument("--branch", help="branch the user chose to continue on instead of the manifest's")
    parser.add_argument("--dry-run", action="store_true", help="check and report only, save preview.json")
    args = parser.parse_args()

    root_text = git(Path.cwd(), "rev-parse", "--show-toplevel", check=False)
    if not root_text:
        raise UnpackError("not inside a Git repository")
    root = Path(root_text).resolve()
    global IGNORE_CASE  # Git sets core.ignorecase for case-insensitive file systems (Windows, macOS)
    IGNORE_CASE = git(root, "config", "--type=bool", "core.ignorecase", check=False) == "true"
    run_rel = repo_rel(root, os.path.abspath(args.dir))
    if not fold(run_rel).startswith(TAKEOVER_DIR + "/"):
        raise UnpackError(f"--dir must be a run directory under {TAKEOVER_DIR}/: {args.dir}")
    if git(root, "check-ignore", "-q", run_rel + "/", check=False) is None:
        raise UnpackError(f"--dir is not ignored by git; add /tmp/ to .git/info/exclude first: {args.dir}")
    run_dir = root / run_rel
    run_dir.mkdir(parents=True, exist_ok=True)
    if fold(os.path.realpath(run_dir)) != fold(os.path.join(os.path.realpath(root), *run_rel.split("/"))):
        raise UnpackError(f"--dir is reached through a link: {args.dir}")

    manifest, data = read_zip(args.zip)
    extract(run_dir, data)
    report = {
        "zip": Path(os.path.abspath(args.zip)).as_posix(),
        "createdAt": manifest["createdAt"],
        "os": manifest["os"],
        "repo": manifest["repo"],
        "unpushedCommits": manifest["unpushedCommits"],
        "plan": manifest["plan"],
        "runDirs": manifest["runDirs"],
        **check(root, run_dir, manifest, data, [o.replace("\\", "/").removeprefix("./") for o in args.overwrite],
                args.branch),
        "transcripts": sorted(n for n in data if n.startswith("transcript/")),
        "skipped": manifest["skipped"],
        "warnings": manifest["warnings"],
        "acceptedFindings": manifest["acceptedFindings"],
    }
    preview = run_dir / "preview.json"
    if args.dry_run:
        preview.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({**report, "preview": preview.as_posix()}, ensure_ascii=False, indent=2))
        return 0
    if not preview.is_file():
        raise UnpackError("run with --dry-run first and confirm the report")
    if json.loads(preview.read_text(encoding="utf-8")) != report:
        report["error"] = "the report changed since --dry-run; run --dry-run again and reconfirm"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 3
    if report["problems"]:
        report["error"] = "problems remain; resolve them and run --dry-run again"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2
    report["applied"] = apply(root, run_dir, report)
    report["head"] = git(root, "rev-parse", "HEAD")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except UnpackError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
