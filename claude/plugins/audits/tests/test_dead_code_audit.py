#!/usr/bin/env python3
"""Tests for scripts/dead_code_audit.py (DL597). A fixture project with planted dead
code and live code in five stacks, including false-positive traps. Every tool is
faked: no tool is needed and there is no network."""
import contextlib
import io
import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import audit_common as ac  # noqa: E402
import dead_code_audit as da  # noqa: E402

PROJECT = HERE / "fixtures" / "dead_code_project"


def make_project():
    d = Path(tempfile.mkdtemp(prefix="deadaudit-"))
    root = d / "proj"
    shutil.copytree(PROJECT, root)
    return root


def no_tools(_name):
    return None


def collect(root, **kw):
    kw.setdefault("which", no_tools)
    return da.collect(root, **kw)


def by_name(res):
    """(rule, file, symbol name) -> finding. Files and blanket findings use the snippet."""
    out = {}
    for f in res["findings"]:
        out[(f["rule"], f["file"], f.get("name", f["snippet"]))] = f
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.root = make_project()
        self.addCleanup(shutil.rmtree, self.root.parent, True)
        self.res = collect(self.root)
        self.f = by_name(self.res)

    def has(self, rule, file, name, conf=None, sev=None):
        f = self.f.get((rule, file, name))
        self.assertIsNotNone(f, f"{rule} {file} {name} not found in {sorted(self.f)}")
        if conf:
            self.assertEqual(f["conf"], conf, f"{name}: {f['snippet']}")
        if sev:
            self.assertEqual(f["sev"], sev, name)
        return f

    def not_reported(self, *names):
        got = {k[2] for k in self.f}
        for n in names:
            self.assertNotIn(n, got, f"{n} is live and must not be reported")


class PlantedDeadCodeTests(Base):
    def test_every_stack_is_covered(self):
        self.assertEqual(self.res["stacks"], [".NET", "Go", "Python", "Rust", "TypeScript"])

    def test_go(self):
        self.has("dead-symbol", "go/internal/service/service.go", "Orphan", "likely", "P2")
        self.has("dead-symbol", "go/internal/service/service.go", "unusedHelper", "likely")
        self.has("tested-only", "go/internal/service/service.go", "TestedOnly", "likely")
        self.has("unconnected-file", "go/internal/service/legacy.go", "legacy.go", "likely")
        # not listed one by one: the file is unconnected as a whole
        self.not_reported("LegacySync", "legacyMap")

    def test_rust_private_items_and_the_file_nobody_declares(self):
        self.has("dead-symbol", "rust/src/used.rs", "never_called", "likely")
        self.has("dead-symbol", "rust/src/legacy.rs", "old", "likely")
        self.has("dead-symbol", "rust/src/legacy.rs", "Old", "likely")
        self.has("tested-only", "rust/src/tested.rs", "only_in_tests", "likely")
        self.has("tested-only", "rust/src/used.rs", "used_by_inline_test", "likely")
        self.has("unconnected-file", "rust/src/orphan.rs", "orphan.rs", "likely")

    def test_dotnet(self):
        self.has("dead-symbol", "dotnet/App/Services/Greeter.cs", "Cleanup", "likely")
        self.has("tested-only", "dotnet/App/Services/Greeter.cs", "Shout", "likely")
        self.has("unconnected-file", "dotnet/App/Services/Legacy.cs", "Legacy.cs")

    def test_typescript(self):
        self.has("dead-symbol", "ts/app/src/util/format.ts", "formatLegacy", "likely")
        self.has("dead-symbol", "ts/app/src/util/format.ts", "unusedConst", "likely")
        self.has("tested-only", "ts/app/src/util/tested.ts", "onlyTested", "likely")
        self.has("unconnected-file", "ts/app/src/old/legacy.ts", "legacy.ts", "likely")
        self.has("dead-symbol", "ts/lib/src/internal.ts", "innerUnused", "likely")
        self.has("unconnected-file", "ts/lib/src/extra.ts", "extra.ts", "likely")

    def test_python(self):
        self.has("dead-symbol", "py/demo/core.py", "_dead_helper", "likely")
        self.has("unconnected-file", "py/demo/legacy.py", "legacy.py")

    def test_severity_follows_confidence(self):
        for f in self.res["findings"]:
            if f["rule"] in ("dead-symbol", "tested-only", "unconnected-file"):
                self.assertEqual(f["sev"], "P3" if f["conf"] == "suspected" else "P2", f["snippet"])


class TestedOnlyTests(Base):
    def test_tested_but_no_production_caller_is_its_own_class(self):
        tested = {k[2] for k in self.f if k[0] == "tested-only"}
        self.assertEqual(tested, {"TestedOnly", "only_in_tests", "used_by_inline_test", "Shout", "onlyTested",
                                  "tested_only"})
        dead = {k[2] for k in self.f if k[0] == "dead-symbol"}
        self.assertFalse(tested & dead)

    def test_a_test_is_never_an_entry_point(self):
        # the test in service_test.go calls Run and TestedOnly; only Run is also live
        self.not_reported("Run")
        self.has("tested-only", "go/internal/service/service.go", "TestedOnly")

    def test_the_inline_rust_test_module_is_not_judged(self):
        self.not_reported("t")


class LiveCodeTrapTests(Base):
    def test_live_code_is_not_reported(self):
        self.not_reported(
            "main", "normalize", "Handler", "String", "Widget", "helper", "new", "size", "Thing", "fmt", "run",
            "Greet", "Format", "Dispose", "Greeter", "ItemsController", "List", "Program",
            "listUsers", "formatDate", "dispatch", "api", "alsoPublic", "inner",
            "compute", "_scale", "index", "on_hook", "__repr__")

    def test_exports_of_a_published_package_are_entry_points(self):
        self.not_reported("api", "alsoPublic")

    def test_a_route_a_manifest_script_and_a_hook_are_entry_points(self):
        files = {k[1] for k in self.f}
        self.assertNotIn("py/scripts/ci_tool.py", files)   # called by a CI workflow
        self.assertNotIn("py/scripts/hook.py", files)      # called by a hook manifest
        self.assertNotIn("py/demo/cli.py", files)          # pyproject script entry point
        self.assertNotIn("dotnet/App/Controllers/ItemsController.cs", files)  # controller route
        self.assertNotIn("go/cmd/app/main.go", files)

    def test_a_trait_impl_method_is_not_a_finding(self):
        self.not_reported("fmt")

    def test_the_entry_point_counts_are_printed(self):
        ep = self.res["entry_points"]
        self.assertGreaterEqual(ep["binary"], 3)
        self.assertGreaterEqual(ep["api"], 2)
        self.assertGreaterEqual(ep["route"], 2)
        self.assertGreaterEqual(ep["manifest"], 3)


class DynamicUseTests(Base):
    def test_a_name_in_a_string_is_suspected(self):
        self.has("dead-symbol", "ts/app/src/dynamic.ts", "onCreate", "suspected")
        self.has("dead-symbol", "dotnet/App/Services/Greeter.cs", "CsvPlugin", "suspected")
        f = self.has("dead-symbol", "go/internal/service/service.go", "Export", "suspected")
        self.assertIn("string", f["snippet"])

    def test_an_attribute_is_suspected(self):
        f = self.has("dead-symbol", "rust/src/used.rs", "exported_c", "suspected")
        self.assertIn("attribute", f["snippet"])

    def test_outside_importers_make_a_finding_suspected(self):
        f = self.has("unconnected-file", "go/pkg/api/api.go", "api.go", "suspected")
        self.assertIn("outside", f["snippet"])
        self.has("dead-symbol", "py/demo/web.py", "helper_for_nobody", "suspected")
        self.has("tested-only", "py/demo/core.py", "tested_only", "suspected")

    def test_a_script_with_a_main_guard_nobody_calls_is_suspected(self):
        f = self.has("unconnected-file", "py/scripts/manual.py", "manual.py", "suspected")
        self.assertIn("by hand", f["snippet"])

    def test_no_finding_is_ever_certain(self):
        self.assertEqual({f["conf"] for f in self.res["findings"] if "conf" in f}, {"likely", "suspected"})
        out = da.render(self.res)
        self.assertIn("No finding is certain", out)
        self.assertNotIn("certain: ", out.replace("No finding is certain.", ""))

    def test_a_dynamic_file_does_not_hide_a_plain_function(self):
        # reflection in service.go reaches exported methods only, not a package function
        self.has("dead-symbol", "go/internal/service/service.go", "unusedHelper", "likely")


class BlanketTests(Base):
    def test_rust_crate_wide_allow_with_a_pub_mod_tree_is_p1(self):
        f = self.has("blanket-allow", "rust/src/lib.rs", "#![allow(dead_code)]", sev="P1")
        self.assertIn("pub mod", f["msg"])
        g = self.has("hidden-by-pub", "rust/src/lib.rs", "3 pub mod in an unpublished lib crate", sev="P2")
        self.assertIn("pub", g["msg"])

    def test_comparable_suppressions_in_the_other_stacks(self):
        self.has("blanket-allow", "go/internal/service/legacy.go", "//lint:file-ignore U1000 old code, remove later", sev="P3")
        self.has("blanket-allow", "dotnet/App/App.csproj", "<NoWarn>$(NoWarn);IDE0051;CS0169</NoWarn>", sev="P2")
        self.has("blanket-allow", "dotnet/App/Services/Legacy.cs", "#pragma warning disable IDE0051", sev="P3")
        self.has("blanket-allow", "ts/app/src/old/legacy.ts",
                 "/* eslint-disable @typescript-eslint/no-unused-vars */", sev="P3")
        self.has("blanket-allow", "py/demo/legacy.py", "# ruff: noqa: F401,F841", sev="P3")
        self.has("blanket-allow", "py/pyproject.toml", 'ignore = ["F401", "F841"]', sev="P2")
        tsconfig = [f for f in self.res["findings"] if f["file"] == "ts/app/tsconfig.json"]
        self.assertEqual(len(tsconfig), 1)
        self.assertEqual(tsconfig[0]["sev"], "P2")

    def test_an_unpublished_pub_tree_without_the_allow_is_only_the_pub_finding(self):
        p = self.root / "rust" / "src" / "lib.rs"
        p.write_text(p.read_text().replace("#![allow(dead_code)]\n", ""), encoding="utf-8")
        res = collect(self.root)
        rules = {(f["rule"], f["file"]) for f in res["findings"]}
        self.assertNotIn(("blanket-allow", "rust/src/lib.rs"), rules)
        self.assertIn(("hidden-by-pub", "rust/src/lib.rs"), rules)

    def test_a_published_crate_exports_are_entry_points(self):
        cargo = self.root / "rust" / "Cargo.toml"
        cargo.write_text(cargo.read_text().replace("publish = false\n", ""), encoding="utf-8")
        res = collect(self.root)
        got = by_name(res)
        self.assertNotIn(("dead-symbol", "rust/src/used.rs", "never_called"), got)
        self.assertNotIn("hidden-by-pub", {f["rule"] for f in res["findings"]})
        self.assertIn(("dead-symbol", "rust/src/used.rs", "private_dead"), got)

    def test_a_noqa_for_other_codes_is_not_blanket(self):
        p = self.root / "py" / "demo" / "legacy.py"
        p.write_text("# ruff: noqa: E501\n" + p.read_text().split("\n", 1)[1], encoding="utf-8")
        got = by_name(collect(self.root))
        self.assertFalse([k for k in got if k[0] == "blanket-allow" and k[1] == "py/demo/legacy.py"])


class ToolTests(Base):
    """A tool is used only when it is on PATH and its version is pinned. Output is faked."""

    VULTURE = "py/demo/core.py:9: unused function '_dead_helper' (60% confidence)\n" \
              "py/demo/web.py:11: unused function 'helper_for_nobody' (60% confidence)\n" \
              "py/demo/core.py:13: unused function 'tested_only' (60% confidence)\n" \
              "py/demo/web.py:20: unused function 'only_vulture_sees_this' (60% confidence)\n"
    DEADCODE = "internal/service/service.go:32:6: unreachable func: unusedHelper\n" \
               "internal/service/service.go:30:6: unreachable func: Orphan\n" \
               "internal/service/service.go:35:6: unreachable func: TestedOnly\n" \
               "internal/service/service.go:40:6: unreachable func: extraFromDeadcode\n"
    KNIP = json.dumps({"issues": [
        {"file": "src/util/format.ts", "files": [], "exports": [{"name": "formatLegacy", "line": 5}],
         "types": []},
        {"file": "src/old/legacy.ts", "files": [{"name": "src/old/legacy.ts"}], "exports": [], "types": []}]})

    def cargo_json(self):
        msg = {"reason": "compiler-message", "message": {
            "code": {"code": "dead_code"}, "level": "warning", "message": "function `private_dead` is never used",
            "spans": [{"file_name": "src/used.rs", "line_start": 18, "is_primary": True}]}}
        other = {"reason": "compiler-message", "message": {
            "code": {"code": "unused_variables"}, "level": "warning", "message": "unused variable: `x`",
            "spans": [{"file_name": "src/used.rs", "line_start": 3, "is_primary": True}]}}
        return json.dumps(msg) + "\n" + json.dumps(other) + "\n" + json.dumps({"reason": "build-finished"}) + "\n"

    def fake(self, calls=None, vulture_version="vulture 2.14", bad_deadcode=False):
        def run(cmd, cwd, timeout):
            cmd = list(cmd)
            if calls is not None:
                calls.append((cmd, cwd))
            line = " ".join(cmd)
            if "vulture --version" in line:
                return 0, vulture_version + "\n", ""
            if "vulture ." in line:
                return 3, self.VULTURE, ""
            if "deadcode -h" in line:
                return 2, "usage: deadcode [flags] packages...\n", ""
            if "deadcode ./..." in line:
                return (0, "garbage output\n", "") if bad_deadcode else (0, self.DEADCODE, "")
            if "knip --version" in line or line.endswith("knip --version"):
                return 0, "6.59.0\n", ""
            if "--reporter json" in line:
                return 0, self.KNIP, ""
            if "cargo --version" in line:
                return 0, "cargo 1.100.1 (abc 2026-11-05)\n", ""
            if "cargo check" in line:
                return 0, self.cargo_json(), ""
            return 1, "", "not faked"
        return run

    def tools(self, res):
        return {t["name"]: t for t in res["tools"]}

    def test_no_tool_installed_lists_every_tool_as_not_run_and_the_rules_still_work(self):
        res = collect(self.root)
        self.assertTrue(res["tools"])
        for t in res["tools"]:
            self.assertEqual(t["state"], "not run", t)
            self.assertIn("not installed", t["detail"])
        out = da.render(res)
        self.assertIn("## not checked", out)
        self.assertIn("rules only", out)
        self.assertIn("did not run is NOT a clean result", out)
        self.assertIn(".NET: rules only", out)

    def test_tools_that_ran_confirm_and_add_findings(self):
        calls = []
        res = collect(self.root, runner=self.fake(calls), which=lambda n: "/bin/" + n)
        t = self.tools(res)
        self.assertEqual(t["vulture"]["state"], "ran")
        self.assertEqual(t["deadcode (go)"]["state"], "ran")
        self.assertEqual(t["knip (ts/app)"]["state"], "ran")
        self.assertEqual(t["cargo check (rust)"]["state"], "ran")
        got = by_name(res)
        f = got[("dead-symbol", "py/demo/core.py", "_dead_helper")]
        self.assertIn("vulture", f["src"])
        self.assertIn("rules", f["src"])
        self.assertEqual(got[("dead-symbol", "go/internal/service/service.go", "Orphan")]["src"], "deadcode+rules")
        self.assertIn(("dead-symbol", "py/demo/web.py", "only_vulture_sees_this"), got)
        self.assertEqual(got[("dead-symbol", "py/demo/web.py", "only_vulture_sees_this")]["src"], "vulture")
        self.assertIn(("dead-symbol", "rust/src/used.rs", "private_dead"), got)
        self.assertIn("cargo", got[("dead-symbol", "rust/src/used.rs", "private_dead")]["src"])
        self.assertIn("knip", got[("dead-symbol", "ts/app/src/util/format.ts", "formatLegacy")]["src"])
        self.assertIn("knip", got[("unconnected-file", "ts/app/src/old/legacy.ts", "legacy.ts")]["src"])
        # a tool-only finding of a name the tests use is still the tested-only class
        self.assertIn(("tested-only", "py/demo/core.py", "tested_only"), got)

    def test_each_tool_runs_in_its_own_folder_and_with_the_pinned_flags(self):
        calls = []
        collect(self.root, runner=self.fake(calls), which=lambda n: "/bin/" + n)
        joined = [" ".join(c) for c, _ in calls]
        self.assertTrue(any("vulture . --min-confidence 60 --exclude" in j for j in joined))
        cargo = [j for j in joined if "cargo check" in j][0]
        self.assertIn("RUSTFLAGS=--force-warn dead_code", cargo)
        self.assertIn("--offline", cargo)
        self.assertTrue(any(c[0] == "env" and "GOPROXY=off" in c for c, _ in calls), "Go tool runs offline")
        self.assertTrue(any("knip --production" in j or "knip" in j and "--production" in j for j in joined))
        self.assertFalse([j for j in joined if "install" in j.split()[:3] or " add " in j])
        cwds = {Path(cwd).relative_to(self.root).as_posix() for _, cwd in calls}
        self.assertTrue({"go", "rust", "ts/app"} <= cwds, cwds)

    def test_a_version_that_is_not_pinned_is_not_used(self):
        res = collect(self.root, runner=self.fake(vulture_version="vulture 1.6"), which=lambda n: "/bin/" + n)
        v = self.tools(res)["vulture"]
        self.assertEqual(v["state"], "n/a")
        self.assertIn("not pinned", v["detail"])
        self.assertNotIn(("dead-symbol", "py/demo/web.py", "only_vulture_sees_this"), by_name(res))

    def test_a_failed_tool_is_failed_never_clean(self):
        res = collect(self.root, runner=self.fake(bad_deadcode=True), which=lambda n: "/bin/" + n)
        d = self.tools(res)["deadcode (go)"]
        self.assertEqual(d["state"], "failed")
        self.assertIn("rules only (no deadcode result", "\n".join(res["not_checked"]))

    def test_no_build_skips_the_tools_that_run_project_code(self):
        calls = []
        res = collect(self.root, runner=self.fake(calls), which=lambda n: "/bin/" + n, no_build=True)
        t = self.tools(res)
        self.assertEqual(t["vulture"]["state"], "ran")
        for name in ("deadcode (go)", "knip (ts/app)", "cargo check (rust)"):
            self.assertEqual(t[name]["state"], "n/a", name)
            self.assertIn("--no-build", t[name]["detail"])
        self.assertFalse([c for c, _ in calls if "cargo" in c and "check" in c])

    def test_no_tools_runs_nothing(self):
        calls = []
        res = collect(self.root, runner=self.fake(calls), which=lambda n: "/bin/" + n, no_tools=True)
        self.assertEqual(calls, [])
        self.assertTrue(all(t["state"] in ("not run", "n/a") for t in res["tools"]))

    def test_a_tool_that_does_not_list_a_symbol_makes_the_rule_finding_suspected(self):
        res = collect(self.root, runner=self.fake(), which=lambda n: "/bin/" + n)
        got = by_name(res)
        self.assertEqual(got[("dead-symbol", "py/demo/core.py", "_dead_helper")]["conf"], "likely")
        f = got[("dead-symbol", "ts/lib/src/internal.ts", "innerUnused")]
        self.assertEqual(f["conf"], "suspected")
        self.assertIn("knip does not list it", f["snippet"])

    def test_tool_output_parsers(self):
        self.assertEqual(da.parse_vulture(self.VULTURE, None)[0]["name"], "_dead_helper")
        self.assertEqual(da.parse_deadcode("a/b.go:3:6: unreachable func: (*T).M\n", None, "mod")[0],
                         {"file": "mod/a/b.go", "line": 3, "kind": "function", "name": "M"})
        with self.assertRaises(ValueError):
            da.parse_deadcode("something else\n", None)
        with self.assertRaises(ValueError):
            da.parse_knip("not json", None)
        cargo = da.parse_cargo(self.cargo_json(), None, "rust")
        self.assertEqual(cargo, [{"file": "rust/src/used.rs", "line": 18, "kind": "function", "name": "private_dead"}])


class LargeRepoTests(unittest.TestCase):
    """DL604: deep call chains, the file cap, tools off PATH, generated install copies."""

    def tmp(self):
        d = Path(tempfile.mkdtemp(prefix="deadaudit-big-"))
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def write(self, root, rel, text):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def chain_repo(self, n):
        root = self.tmp()
        self.write(root, "pyproject.toml", '[project]\nname = "x"\n[project.scripts]\nx = "app.main:main"\n')
        self.write(root, "app/main.py", "from app.chain import c0\n\ndef main():\n    c0()\n\ndef dead_one():\n    return 1\n")
        body = "".join(f"def c{i}():\n    return c{i + 1}()\n\n" for i in range(n)) + f"def c{n}():\n    return 0\n"
        self.write(root, "app/chain.py", body)
        return root

    def test_deep_call_chain_does_not_recurse(self):
        self.assertLess(sys.getrecursionlimit(), 5000)
        root = self.chain_repo(5000)
        res = collect(root)
        names = {f.get("name") for f in res["findings"]}
        self.assertIn("dead_one", names)
        self.assertFalse({"c0", "c2500", "c5000"} & names, "every function of the chain is reached")

    def test_deep_file_chain(self):
        root = self.tmp()
        n = 1500
        self.write(root, "pyproject.toml", '[project]\nname = "x"\n[project.scripts]\nx = "app.m0:run"\n')
        for i in range(n):
            nxt = f"from app.m{i + 1} import run as nxt\n" if i < n - 1 else "nxt = None\n"
            self.write(root, f"app/m{i}.py", f"{nxt}\ndef run():\n    return nxt()\n" if i < n - 1 else "def run():\n    return 0\n")
        res = collect(root)
        self.assertEqual([f["file"] for f in res["findings"] if f["rule"] == "unconnected-file"], [])

    def test_deeply_nested_exports_do_not_recurse(self):
        root = self.tmp()
        ex = {"import": "./src/a.ts"}
        for _ in range(3000):
            ex = {"node": ex}
        self.write(root, "package.json", json.dumps({"name": "p", "exports": ex}, separators=(",", ":")))
        self.write(root, "src/a.ts", "export function a() { return 1; }\n")
        try:
            collect(root)
        except RecursionError:
            self.fail("recursion over a nested manifest")
        except ValueError:
            pass

    def many_files(self, n):
        root = self.tmp()
        self.write(root, "pyproject.toml", '[project]\nname = "x"\n[project.scripts]\nx = "a.m:main"\n')
        self.write(root, "a/m.py", "from z.user import only_in_last\n\ndef main():\n    only_in_last()\n")
        for i in range(n):
            self.write(root, f"b/f{i}.py", f"def unused_{i}():\n    return 1\n")
        self.write(root, "z/user.py", "def only_in_last():\n    return helper_in_skipped()\n")
        self.write(root, "zz/skipped.py", "def helper_in_skipped():\n    return 1\n")
        return root

    def test_cap_hit_makes_every_finding_suspected_and_says_so(self):
        root = self.many_files(30)
        res = collect(root, max_files=10)
        self.assertGreater(res["skipped"]["limit"], 0)
        self.assertTrue(res["findings"])
        self.assertEqual({f["conf"] for f in res["findings"]}, {"suspected"})
        self.assertTrue(all(f["sev"] in ("P3", "P1", "P2") for f in res["findings"]))
        text = da.render(res)
        self.assertIn("FILE CAP HIT", text.splitlines()[1])
        self.assertIn("--max-files", text)
        self.assertIn("file cap hit", text)
        self.assertIn("FILE CAP HIT", "\n".join(res["not_checked"]))

    def test_no_cap_hit_keeps_likely_and_no_banner(self):
        root = self.many_files(30)
        res = collect(root, max_files=1000)
        self.assertEqual(res["skipped"]["limit"], 0)
        self.assertIn("likely", {f["conf"] for f in res["findings"]})
        self.assertNotIn("FILE CAP HIT", da.render(res))

    def test_max_files_option(self):
        root = self.many_files(30)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            da.main(["scan", "--root", str(root), "--max-files", "10", "--json", str(root.parent / "o.json")], which=no_tools)
        self.assertIn("FILE CAP HIT", out.getvalue())
        self.assertEqual(json.loads((root.parent / "o.json").read_text())["files"], 10)

    def test_delivery_install_copies_are_not_scanned(self):
        root = self.many_files(2)
        self.write(root, ".delivery/ci-install-base/scripts/copy.py", "def copy_only():\n    return 1\n")
        self.write(root, ".delivery/other/x.py", "def other_only():\n    return 1\n")
        files, _ = ac.walk_files(root)
        self.assertFalse([f for f in files if f.startswith(".delivery")])
        res = collect(root)
        self.assertFalse([f for f in res["findings"] if ".delivery" in f["file"]])

    def test_tool_found_in_cargo_home_and_home_cargo_bin(self):
        home = self.tmp()
        cargo_home = self.tmp() / "ch"
        exe = "cargo.exe" if sys.platform == "win32" else "cargo"
        for base in (cargo_home, home / ".cargo"):
            (base / "bin").mkdir(parents=True)
            (base / "bin" / exe).write_text("#!/bin/sh\n")
            (base / "bin" / exe).chmod(0o755)
        self.assertEqual(ac.tool_dirs("cargo", {"CARGO_HOME": str(cargo_home)}, home),
                         [cargo_home / "bin", home / ".cargo" / "bin"])
        self.assertEqual(ac.tool_dirs("cargo", {}, home), [home / ".cargo" / "bin"])
        self.assertEqual(ac.tool_dirs("deadcode", {"GOPATH": "/g1"}, home), [Path("/g1") / "bin", home / "go" / "bin"])
        self.assertEqual(ac.tool_dirs("vulture", {}, home), [])
        import os
        old = os.environ.copy()
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        os.environ["PATH"] = str(self.tmp())
        os.environ["CARGO_HOME"] = str(cargo_home)
        self.assertEqual(Path(ac.find_tool("cargo")), cargo_home / "bin" / exe)
        del os.environ["CARGO_HOME"]
        self.assertIsNone(ac.find_tool("no-such-tool-xyz"))

    def test_full_path_is_used_when_found_off_path(self):
        root = self.tmp()
        calls = []

        def runner(cmd, cwd, timeout):
            calls.append(cmd)
            return 0, "", ""
        sc = ac.Scanner("cargo check", "cargo", lambda r: None,
                        lambda r: ["@cwd=", "@env=A=B", "cargo", "check"], lambda o, r: [], empty_ok=True)
        _, st = ac.run_scanners(root, [sc], runner=runner, which=lambda n: "/home/u/.cargo/bin/cargo")
        self.assertEqual(st[0]["state"], "ran")
        self.assertEqual(calls[0], ["@cwd=", "@env=A=B", "/home/u/.cargo/bin/cargo", "check"])
        _, st = ac.run_scanners(root, [sc], runner=runner, which=lambda n: None)
        self.assertEqual(st[0]["state"], "not run")


class BaselineTests(Base):
    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = da.main(list(argv), which=no_tools)
        return rc, out.getvalue(), err.getvalue()

    def scan_json(self):
        p = self.root.parent / "scan.json"
        rc, out, _ = self.cli("scan", "--root", str(self.root), "--json", str(p))
        self.assertEqual(rc, 0)
        return json.loads(p.read_text()), p

    def test_baseline_hides_a_reviewed_finding_and_shows_a_changed_one(self):
        res, p = self.scan_json()
        target = next(f for f in res["findings"] if f["rule"] == "dead-symbol" and f["snippet"].startswith("unused function unusedHelper"))
        args = ("baseline", "--root", str(self.root), "--json", str(p), "--id", target["id"], "--status",
                "dismissed", "--reason", "kept for a later feature")
        self.assertEqual(self.cli(*args)[0], 0)
        self.assertFalse((self.root / ".audit").exists(), "no --yes, no write")
        self.assertEqual(self.cli(*args, "--yes")[0], 0)
        self.assertEqual([x.name for x in (self.root / ".audit").iterdir()], ["dead-code-baseline.json"])
        after = collect(self.root)
        self.assertNotIn(target["id"], {f["id"] for f in after["findings"]})
        self.assertEqual(after["baseline"]["known"]["dismissed"], 1)
        self.assertEqual(after["findings_total"], res["findings_total"])
        # the symbol is renamed: a new ID in the same file and rule is shown as changed
        p2 = self.root / "go" / "internal" / "service" / "service.go"
        p2.write_text(p2.read_text().replace("unusedHelper", "unusedHelperTwo"), encoding="utf-8")
        again = by_name(collect(self.root))
        f = again[("dead-symbol", "go/internal/service/service.go", "unusedHelperTwo")]
        self.assertEqual(f.get("tag"), "changed")

    def test_known_findings_are_not_reported_again_in_the_text(self):
        res, p = self.scan_json()
        ids = ",".join(f["id"] for f in res["findings"])
        self.assertEqual(self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", ids,
                                  "--status", "confirmed", "--reason", "triaged", "--yes")[0], 0)
        rc, out, _ = self.cli("scan", "--root", str(self.root), "--json", str(p))
        self.assertIn("## findings: none new or changed", out)
        self.assertIn("confirmed and 0 dismissed hidden", out)

    def test_baseline_refuses_an_unknown_id_and_a_blank_reason(self):
        _, p = self.scan_json()
        rc, _, err = self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", "nope-1",
                              "--status", "dismissed", "--reason", "x", "--yes")
        self.assertEqual(rc, 2)
        self.assertIn("not in the last scan", err)
        rc, _, err = self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", "x", "--status",
                              "dismissed", "--reason", " ", "--yes")
        self.assertEqual(rc, 2)

    def test_a_line_change_keeps_the_id(self):
        before = {f["id"] for f in self.res["findings"]}
        p = self.root / "go" / "internal" / "service" / "service.go"
        p.write_text("// a new first line\n" + p.read_text(), encoding="utf-8")
        after = {f["id"] for f in collect(self.root)["findings"]}
        self.assertEqual(before, after)


class OutputAndSafetyTests(Base):
    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_scan_changes_no_project_file_and_the_output_is_the_same_each_run(self):
        before = self.snapshot()
        a = da.render(collect(self.root))
        b = da.render(collect(self.root))
        self.assertEqual(a, b)
        self.assertEqual(before, self.snapshot())

    def test_the_text_is_bounded_and_says_how_many_are_cut(self):
        out = da.render(self.res, limit=5)
        self.assertLessEqual(out.count("\n"), 60)
        self.assertIn("more not shown", out)

    def test_many_suspected_findings_of_one_file_print_as_one_line(self):
        fs = [{"id": f"x-{i}", "rule": "tested-only", "src": "rules", "sev": "P3", "file": "a.py", "line": i,
               "snippet": f"tested-only function f{i} [suspected: a string] via rules", "msg": "m", "ref": "", "n": 1,
               "conf": "suspected"} for i in range(1, 9)]
        g = da.group_for_render(fs)
        self.assertEqual(len(g), 1)
        self.assertIn("8 suspected, same file", g[0]["snippet"])
        self.assertEqual(len(g[0]["members"]), 8)

    def test_the_result_has_a_severity_a_file_and_a_line_for_each_finding(self):
        for f in self.res["findings"]:
            self.assertIn(f["sev"], ac.SEVS)
            self.assertTrue(f["file"])
            self.assertGreaterEqual(f["line"], 1)

    def test_tests_and_fixture_folders_are_not_scanned_for_findings(self):
        files = {f["file"] for f in self.res["findings"]}
        self.assertFalse([f for f in files if "/tests/" in f or f.endswith("_test.go") or ".test." in f])

    def test_no_network_and_no_install(self):
        src = (HERE.parent / "scripts" / "dead_code_audit.py").read_text()
        for mod in ("urllib", "socket", "http.client", "requests", "ftplib", "smtplib"):
            self.assertNotIn(f"import {mod}", src)
        for word in ("pip install", "npm install", "go install", "cargo install", "npx ", "dotnet tool install"):
            self.assertNotIn(word, src.split('"""', 2)[2].replace("never installed", ""), word)
        real = socket.socket

        def boom(*a, **k):
            raise AssertionError("network used")
        socket.socket = boom
        try:
            collect(self.root)
        finally:
            socket.socket = real

    def test_reuses_the_common_helpers(self):
        src = (HERE.parent / "scripts" / "dead_code_audit.py").read_text()
        for helper in ("ac.make_finding", "ac.run_scanners", "ac.load_baseline", "ac.apply_baseline", "ac.render_findings",
                       "ac.baseline_cmd", "ac.walk_files", "ac.dedupe"):
            self.assertIn(helper, src)
        for own in ("def finding_id", "def load_baseline", "def walk_files", "def redact", "def apply_baseline"):
            self.assertNotIn(own, src)

    def test_an_empty_project_is_clean_and_says_so(self):
        d = Path(tempfile.mkdtemp(prefix="deadaudit-empty-"))
        self.addCleanup(shutil.rmtree, d, True)
        res = da.collect(d, which=no_tools)
        self.assertEqual(res["findings"], [])
        self.assertIn("none new or changed", da.render(res))


class StripTextTests(unittest.TestCase):
    def test_comments_and_strings_are_blanked_but_lines_and_length_stay(self):
        src = 'x = "Foo"  # Bar\ny = f"{baz}"\n'
        code, strs = da.strip_text(src, "py")
        self.assertEqual(len(code), len(src))
        self.assertEqual(code.count("\n"), 2)
        self.assertNotIn("Foo", code)
        self.assertNotIn("Bar", code)
        self.assertIn("baz", code)
        self.assertIn("Foo", strs)

    def test_rust_lifetimes_and_raw_strings(self):
        code, strs = da.strip_text("fn a<'a>(x: &'a str) { let s = r#\"name\"#; }\n", "rust")
        self.assertIn("fn a", code)
        self.assertNotIn("name", code)
        self.assertIn("name", strs)

    def test_ts_template_expression_is_code(self):
        code, _ = da.strip_text("const a = `x ${helper(1)} y`;\n", "ts")
        self.assertIn("helper", code)


class RepoOnlyAndRustEntryTests(unittest.TestCase):
    """DL610: tool results outside the repository are dropped; Rust tests and zbus interfaces are entry points."""

    def msg(self, name, file, line=3):
        return json.dumps({"reason": "compiler-message", "message": {
            "code": {"code": "dead_code"}, "level": "warning", "message": f"function `{name}` is never used",
            "spans": [{"file_name": file, "line_start": line, "is_primary": True}]}}) + "\n"

    def test_cargo_results_outside_the_repository_are_dropped(self):
        root = Path(tempfile.mkdtemp(prefix="deadaudit-")).resolve()
        self.addCleanup(shutil.rmtree, root, True)
        out = (self.msg("mine", "src/a.rs") + self.msg("registry_abs", "/home/u/.cargo/registry/src/x-1/serde/src/lib.rs")
               + self.msg("registry_rel", "../../.cargo/registry/src/x-1/tokio/src/lib.rs")
               + self.msg("win", "C:\\Users\\u\\.cargo\\registry\\src\\x\\lib.rs")
               + self.msg("abs_inside", str(root / "rust" / "src" / "b.rs"), 7))
        got = da.parse_cargo(out, root, "rust")
        self.assertEqual([(h["file"], h["name"]) for h in got], [("rust/src/a.rs", "mine"), ("rust/src/b.rs", "abs_inside")])

    def test_other_tool_results_outside_the_repository_are_dropped(self):
        self.assertEqual(da.parse_vulture("/usr/lib/python3/x.py:1: unused function 'a' (60% confidence)\n"
                                          "../other/y.py:2: unused function 'b' (60% confidence)\n"
                                          "src/z.py:3: unused function 'c' (60% confidence)\n", None),
                         [{"file": "src/z.py", "line": 3, "kind": "function", "name": "c"}])
        self.assertEqual(da.parse_deadcode("/root/go/pkg/mod/x/y.go:3:6: unreachable func: A\n", None, "go"), [])

    def test_the_cargo_tool_counts_only_findings_in_the_repository(self):
        root = make_project()
        self.addCleanup(shutil.rmtree, root.parent, True)
        third = "".join(self.msg(f"dep{i}", f"/home/u/.cargo/registry/src/x/dep/src/l{i}.rs") for i in range(20))
        cargo = self.msg("private_dead", "src/used.rs", 18) + third

        def run(cmd, cwd, timeout):
            line = " ".join(cmd)
            if "cargo --version" in line:
                return 0, "cargo 1.100.1 (abc 2026-11-05)\n", ""
            if "cargo check" in line:
                return 0, cargo, ""
            return 1, "", "no"
        res = collect(root, runner=run, which=lambda n: "/bin/" + n if n == "cargo" else None)
        st = {t["name"]: t for t in res["tools"]}["cargo check (rust)"]
        self.assertEqual((st["state"], st["detail"]), ("ran", "exit 0, 1 finding(s)"))
        self.assertNotIn("registry", json.dumps(res))

    def project(self, files):
        d = Path(tempfile.mkdtemp(prefix="deadaudit-"))
        self.addCleanup(shutil.rmtree, d, True)
        root = d / "proj"
        (root / "src").mkdir(parents=True)
        (root / "Cargo.toml").write_text('[package]\nname = "demo"\nversion = "0.1.0"\nedition = "2021"\npublish = false\n',
                                         encoding="utf-8")
        (root / "src" / "main.rs").write_text("mod helper;\nfn main() {}\n", encoding="utf-8")
        (root / "src" / "helper.rs").write_text(files, encoding="utf-8")
        return by_name(collect(root))

    def test_rust_test_attributes_are_entry_points(self):
        for attr in ("#[test]", "#[tokio::test]", "#[tokio::test(flavor = \"multi_thread\")]", "#[async_std::test]"):
            got = self.project(f"fn used_by_test() {{}}\n{attr}\nfn checks() {{ used_by_test(); }}\nfn really_dead() {{}}\n")
            names = {k[2] for k in got}
            self.assertNotIn("used_by_test", names, attr)
            self.assertNotIn("checks", names, attr)
            self.assertIn("really_dead", names, attr)

    def test_zbus_interface_methods_are_entry_points(self):
        for attr in ("#[interface(name = \"org.demo.Svc\")]", "#[zbus::interface(name = \"org.demo.Svc\")]"):
            got = self.project("struct Svc;\n" + attr + "\nimpl Svc {\n    fn ping(&self) { via_interface(); }\n}\n"
                               "fn via_interface() {}\nfn really_dead() {}\n")
            names = {k[2] for k in got}
            self.assertNotIn("via_interface", names, attr)
            self.assertIn("really_dead", names, attr)

    def test_a_plain_impl_is_still_judged(self):
        got = self.project("struct Svc;\nimpl Svc {\n    fn ping(&self) { not_an_entry(); }\n}\nfn not_an_entry() {}\n")
        # DL626: the only caller of `not_an_entry` is the dead `ping`, so it is listed under that root
        ping = [v for k, v in got.items() if k[2] == "ping"]
        self.assertEqual(len(ping), 1)
        self.assertEqual(ping[0]["under"], ["not_an_entry"])
        self.assertNotIn("not_an_entry", {k[2] for k in got})


if __name__ == "__main__":
    unittest.main()
