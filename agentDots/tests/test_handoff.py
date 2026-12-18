"""Manual handoff behavior without Herdr, live agents or provider credentials."""
import io
import itertools
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/handoff/scripts"))
import handoff


def terminal(address, space=None, parent=None):
    labels = {"herdr.space": space, "herdr.tab": "original"} if space else {}
    return dict(address=address, parent=parent, state="live", labels=labels,
                foreground={"name": "codex"})


class TestHandoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="handoff project ")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.enterContext(patch.object(tempfile, "tempdir", str(self.tmp)))
        self.enterContext(patch.dict(os.environ, HC_TERMINAL_ID="t1", HOME=str(self.tmp), PATH=str(self.tmp)))
        for name in ("agy", "claude", "codex"):
            (self.tmp / name).symlink_to(sys.executable)
        self.hc = self.enterContext(patch.object(handoff, "hc"))

    def launch(self, origin, target, summary="Verify the patch with `git diff` and $(pwd)"):
        with patch.object(sys, "argv", ["handoff.py", "--from", origin, target]), \
             patch.object(sys, "stdin", io.StringIO(summary)), \
             patch.object(sys, "stdout", io.StringIO()) as out, \
             patch.object(sys, "stderr", io.StringIO()):
            handoff.main()
            return out.getvalue()

    def test_all_routes(self):
        for origin, target in itertools.permutations(["codex", "claude", "agy"], 2):
            with self.subTest(origin=origin, target=target):
                self.hc.reset_mock()
                self.hc.side_effect = [terminal("t1", "space-5"), terminal("t2", "space-5")]
                result = self.launch(origin, target)
                self.assertEqual(self.hc.call_count, 2)
                args = self.hc.call_args.args
                self.assertEqual(args[0], "run")
                self.assertIn("--bg", args)
                self.assertIn("--no-parent", args)
                self.assertEqual(args[args.index("--cwd")+1], str(Path.cwd()))
                self.assertEqual([s for s in args if s.startswith("herdr.")], ["herdr.space=space-5"])
                cmd = args[args.index("--")+1:-1]
                self.assertEqual(cmd[0], str(self.tmp / target))
                self.assertEqual(cmd[1:], ("-i",) if target == "agy" else ())
                self.assertNotIn("$(pwd)", str(args))
                self.assertIn("hc attach t2", result)
                file = Path(result.splitlines()[0].removeprefix("Checkpoint: "))
                self.assertEqual(file.stat().st_mode & 0o777, 0o600)
                self.assertIn(str(file), args[-1])
                self.assertIn("$(pwd)", file.read_text())
        self.assertEqual(len(list(self.tmp.glob("*.md"))), 6)

    def test_restricted_path(self):
        local = self.tmp / ".local/bin"
        local.mkdir(parents=True)
        for name in ("hc", "codex"):
            (local / name).symlink_to(sys.executable)
        os.environ["PATH"] = "/usr/bin:/bin"
        self.assertEqual(handoff.executable("hc"), str(local / "hc"))
        self.hc.return_value = terminal("t2")
        self.launch("agy", "codex")
        self.assertEqual(self.hc.call_args.args[-2], str(local / "codex"))

    def test_missing_destination(self):
        (self.tmp / "codex").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "codex"):
            self.launch("agy", "codex")
        self.hc.assert_not_called()
        self.assertFalse(list(self.tmp.glob("*.md")))

    def test_headless(self):
        os.environ.pop("HC_TERMINAL_ID")
        self.hc.return_value = terminal("t2")
        self.launch("agy", "codex")
        self.assertNotIn("--label", self.hc.call_args.args)
        self.assertEqual(self.hc.call_count, 1)

    def test_parent_space(self):
        self.hc.side_effect = [terminal("t1", parent="t3"), terminal("t3", "parent-space")]
        self.assertEqual(handoff.source_space("agy", None), "parent-space")

    def test_stale_address(self):
        candidate = dict(address="t3", state="live", agent="codex", cwd=str(Path.cwd()))
        match = dict(terminal("t3", "new"), cwd=str(Path.cwd()))
        self.hc.side_effect = [LookupError(), {"terminals": [candidate]}, match]
        self.assertEqual(handoff.source_space("codex", None), "new")
        self.hc.side_effect = [LookupError(), {"terminals": [candidate, dict(candidate, address="t4")]},
                               match, dict(match, address="t4")]
        with self.assertRaisesRegex(RuntimeError, "source"):
            self.launch("codex", "agy")
        self.assertFalse(any(c.args[0] == "run" for c in self.hc.call_args_list))

    def test_no_automatic_launch_or_retry(self):
        with self.assertRaises(SystemExit):
            self.launch("codex", "auto")
        with self.assertRaises(SystemExit):
            self.launch("codex", "agy", " ")
        self.hc.assert_not_called()
        self.hc.side_effect = [terminal("t1"), dict(terminal("t2"), first_message={"sent": False})]
        with self.assertRaisesRegex(RuntimeError, "hc read t2"):
            self.launch("claude", "codex")
        self.assertEqual(self.hc.call_count, 2)


if __name__ == "__main__":
    unittest.main()
