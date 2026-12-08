"""Write Full Progress to the project's orphan `progress` branch, with no model and no tokens.

Two files side by side: full-progress.md (read on github.com, any repository, no GitHub Pages) and
full-progress.html (the page the record renders, opened from a local clone, which reloads itself when the data
changes), plus full-progress.version.js and a README.

This is the one place where the docs plugin writes git state: a commit (and, with push=True, a push of the branch
`progress`) made in a separate worktree of that orphan branch. It never touches the project's own working tree,
index or branch (feature spec R5.43). Standard library only.
"""
import hashlib
import os
import re
import subprocess

README = ("# Progress\n\nWritten by script from the project record; never edit by hand.\n\n"
          "- [Full Progress](full-progress.md): read here on GitHub.\n"
          "- `full-progress.html`: open it from a local clone of this branch; it reloads itself when the data changes.\n")

# Clock stamps are not data: a re-render with no change must keep the version.
_STAMPS = re.compile(r"\d{2} \w{3} \d{4}, \d{2}:\d{2}"
                     r"|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?(\+00:00|Z)?"
                     r"|elapsed \d+m \d+s|CI as of [^·<]*UTC")

RELOAD = """<script>/* progress-branch auto-reload (file:// safe) */
(function(){var V=%s,K='fp-state:'+location.pathname;
try{var s=JSON.parse(sessionStorage.getItem(K)||'null');if(s){sessionStorage.removeItem(K);
addEventListener('load',function(){document.querySelectorAll('details').forEach(function(d,i){if(s.open.indexOf(i)>=0)d.open=true;else if(s.shut.indexOf(i)>=0)d.open=false});scrollTo(0,s.y)})}}catch(e){}
function check(){var t=document.createElement('script');t.src='full-progress.version.js?t='+Date.now();
t.onload=function(){t.remove();if(window.FP_VERSION&&window.FP_VERSION!==V){var o=[],c=[];
document.querySelectorAll('details').forEach(function(d,i){(d.open?o:c).push(i)});
try{sessionStorage.setItem(K,JSON.stringify({y:scrollY,open:o,shut:c}))}catch(e){}location.reload()}};
t.onerror=function(){t.remove()};document.head.appendChild(t)}
setInterval(check,20000)})();</script>"""


def version_of(md, html):
    """A short hash of the data in both files, clock stamps stripped."""
    return hashlib.sha256((_STAMPS.sub("", md) + "\0" + _STAMPS.sub("", html)).encode("utf-8")).hexdigest()[:16]


def with_reload(html, version):
    script = RELOAD % ('"' + version + '"')
    return html.replace("</body>", script + "</body>", 1) if "</body>" in html else html + script


def _git(cwd, *args, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "-C", str(cwd), "-c", "maintenance.auto=false", "-c", "gc.auto=0",
                           "-c", "core.autocrlf=false", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)


def _ok(r, what):
    if r.returncode != 0:
        raise RuntimeError("%s failed: %s" % (what, (r.stderr or r.stdout).strip()[-300:]))
    return r.stdout


def ensure_clone(root, clone_dir, branch):
    """The worktree of the orphan branch at clone_dir; created when missing."""
    if os.path.isdir(clone_dir) and os.listdir(clone_dir):
        top = _git(clone_dir, "rev-parse", "--show-toplevel")
        if top.returncode != 0 or os.path.normcase(os.path.realpath(top.stdout.strip())) != \
                os.path.normcase(os.path.realpath(clone_dir)):
            raise RuntimeError("%s exists and is not a git worktree" % clone_dir)
        return
    have_local = _git(root, "rev-parse", "--verify", "-q", "refs/heads/" + branch).returncode == 0
    if have_local:
        _ok(_git(root, "worktree", "add", clone_dir, branch), "git worktree add")
        return
    _git(root, "fetch", "-q", "origin", branch, timeout=60)      # an earlier machine may have made it; no network is fine
    if _git(root, "rev-parse", "--verify", "-q", "refs/remotes/origin/" + branch).returncode == 0:
        _ok(_git(root, "worktree", "add", "-b", branch, clone_dir, "origin/" + branch), "git worktree add")
        return
    r = _git(root, "worktree", "add", "--orphan", "-b", branch, clone_dir)
    if r.returncode != 0:      # git older than 2.42 has no --orphan
        _ok(_git(root, "worktree", "add", "--detach", clone_dir), "git worktree add")
        _ok(_git(clone_dir, "checkout", "--orphan", branch), "git checkout --orphan")
        _git(clone_dir, "rm", "-rf", "-q", "--ignore-unmatch", ".")


def _push_needed(clone_dir, branch):
    if _git(clone_dir, "rev-parse", "--verify", "-q", "refs/remotes/origin/" + branch).returncode != 0:
        return True
    return bool(_git(clone_dir, "rev-list", "origin/%s..HEAD" % branch).stdout.strip())


def write(root, md, html, clone_dir, branch="progress", push=False):
    """Write the files into the progress worktree and commit when the data version changed.
    Returns {'state': 'unchanged' | 'written', 'version': ..., 'pushed': bool, 'clone_dir': ...}; raises RuntimeError."""
    clone_dir = os.path.abspath(clone_dir)
    version = version_of(md, html)
    ensure_clone(root, clone_dir, branch)
    vpath = os.path.join(clone_dir, "full-progress.version.js")
    old = ""
    if os.path.exists(vpath):
        with open(vpath, encoding="utf-8") as f:
            old = f.read()
    result = {"state": "unchanged", "version": version, "pushed": False, "clone_dir": clone_dir}
    if version not in old:
        for name, text in (("full-progress.md", md), ("full-progress.html", with_reload(html, version)),
                           ("full-progress.version.js", 'window.FP_VERSION="%s";\n' % version)):
            with open(os.path.join(clone_dir, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        readme = os.path.join(clone_dir, "README.md")
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8", newline="\n") as f:
                f.write(README)
    _ok(_git(clone_dir, "add", "-A"), "git add")      # also takes files left over by an earlier failed run
    if _git(clone_dir, "diff", "--cached", "--quiet").returncode != 0:
        _ok(_git(clone_dir, "commit", "-q", "-m",
                 "Full Progress %s\n\nDocs: none, generated progress page" % version), "git commit")
        result["state"] = "written"
    if push and (result["state"] == "written" or _push_needed(clone_dir, branch)):
        _ok(_git(clone_dir, "push", "-q", "origin", "HEAD:refs/heads/" + branch, timeout=120), "git push")
        result["pushed"] = True
    return result
