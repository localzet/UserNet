import importlib.util
import io
import json
import unittest
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "usernet_release.py"
SPEC = importlib.util.spec_from_file_location("usernet_release", SCRIPT)
release = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(release)


class UserNetReleaseTagTests(unittest.TestCase):
    def test_resolves_annotated_release_tag_to_commit(self):
        tag_object = "a" * 40
        commit = "b" * 40
        responses = {
            f"{release.GITHUB_API}/repos/localzet/UserNet/git/ref/tags/v0.5.13": {
                "object": {"type": "tag", "sha": tag_object},
            },
            f"{release.GITHUB_API}/repos/localzet/UserNet/git/tags/{tag_object}": {
                "object": {"type": "commit", "sha": commit},
            },
        }

        def fake_urlopen(request, timeout):
            self.assertEqual(10, timeout)
            self.assertEqual("Bearer test-token", request.get_header("Authorization"))
            return io.BytesIO(json.dumps(responses[request.full_url]).encode())

        with patch.object(release, "urlopen", side_effect=fake_urlopen):
            actual = release.resolve_tag_commit("localzet/UserNet", "v0.5.13", "test-token")
        self.assertEqual(commit, actual)

    def test_missing_tag_returns_none(self):
        def fake_urlopen(request, timeout):
            raise HTTPError(request.full_url, 404, "Not Found", None, None)

        with patch.object(release, "urlopen", side_effect=fake_urlopen):
            actual = release.resolve_tag_commit("localzet/UserNet", "v0.5.13", "test-token")
        self.assertIsNone(actual)

    def test_missing_annotated_tag_object_is_rejected(self):
        tag_object = "a" * 40

        def fake_urlopen(request, timeout):
            if "/git/ref/" in request.full_url:
                payload = {"object": {"type": "tag", "sha": tag_object}}
                return io.BytesIO(json.dumps(payload).encode())
            raise HTTPError(request.full_url, 404, "Not Found", None, None)

        with patch.object(release, "urlopen", side_effect=fake_urlopen):
            with self.assertRaisesRegex(release.ReleaseTagError, "HTTP 404"):
                release.resolve_tag_commit("localzet/UserNet", "v0.5.13", "test-token")

    def test_rejects_invalid_tag_target_and_bad_input(self):
        def fake_urlopen(request, timeout):
            payload = {"object": {"type": "tree", "sha": "a" * 40}}
            return io.BytesIO(json.dumps(payload).encode())

        with patch.object(release, "urlopen", side_effect=fake_urlopen):
            with self.assertRaisesRegex(release.ReleaseTagError, "does not resolve"):
                release.resolve_tag_commit("localzet/UserNet", "v0.5.13", "test-token")
        with self.assertRaisesRegex(release.ReleaseTagError, "Invalid repository or release tag"):
            release.resolve_tag_commit("localzet/UserNet/extra", "v0.5.13", "test-token")

    def test_reserve_new_tag_creates_only_exact_ref_and_reads_it_back(self):
        requested = "a" * 40
        method_path = []

        class Created(io.BytesIO):
            status = 201

        def fake_urlopen(request, timeout):
            method_path.append((request.get_method(), request.full_url))
            if len(method_path) == 1:
                raise HTTPError(request.full_url, 404, "Not Found", None, None)
            if request.get_method() == "POST":
                self.assertEqual({
                    "ref": "refs/tags/v0.5.14",
                    "sha": requested,
                }, json.loads(request.data))
                return Created(b"{}")
            return io.BytesIO(json.dumps({
                "object": {"type": "commit", "sha": requested},
            }).encode())

        with patch.object(release, "urlopen", side_effect=fake_urlopen):
            self.assertEqual(requested, release.ensure_tag_commit(
                "localzet/UserNet", "v0.5.14", requested, "test-token"
            ))
        self.assertEqual(["GET", "POST", "GET"], [method for method, _ in method_path])
        self.assertEqual(
            f"{release.GITHUB_API}/repos/localzet/UserNet/git/refs", method_path[1][1]
        )

    def test_reserve_existing_same_or_different_tag_never_posts(self):
        requested = "a" * 40
        for current in (requested, "b" * 40):
            with self.subTest(current=current):
                with patch.object(release, "resolve_tag_commit", return_value=current):
                    with patch.object(release, "urlopen") as network:
                        if current == requested:
                            self.assertEqual(requested, release.ensure_tag_commit(
                                "localzet/UserNet", "v0.5.14", requested, "test-token"
                            ))
                        else:
                            with self.assertRaisesRegex(release.ReleaseTagError, "different source"):
                                release.ensure_tag_commit(
                                    "localzet/UserNet", "v0.5.14", requested, "test-token"
                                )
                        network.assert_not_called()

    def test_reserve_race_only_accepts_exact_readback(self):
        requested = "a" * 40
        for current in (requested, "b" * 40, None):
            with self.subTest(current=current):
                with patch.object(release, "resolve_tag_commit", side_effect=[None, current]):
                    with patch.object(release, "urlopen", side_effect=HTTPError(
                        "mock", 422, "Conflict", None, None
                    )) as network:
                        if current == requested:
                            self.assertEqual(requested, release.ensure_tag_commit(
                                "localzet/UserNet", "v0.5.14", requested, "test-token"
                            ))
                        else:
                            with self.assertRaisesRegex(release.ReleaseTagError, "does not target"):
                                release.ensure_tag_commit(
                                    "localzet/UserNet", "v0.5.14", requested, "test-token"
                                )
                        self.assertEqual("POST", network.call_args.args[0].get_method())
                        self.assertEqual(1, network.call_count)

    def test_reserve_forbidden_does_not_retry_or_move_a_tag(self):
        requested = "a" * 40
        with patch.object(release, "resolve_tag_commit", return_value=None) as resolve:
            with patch.object(release, "urlopen", side_effect=HTTPError(
                "mock", 403, "Forbidden", None, None
            )) as network:
                with self.assertRaisesRegex(release.ReleaseTagError, "HTTP 403"):
                    release.ensure_tag_commit(
                        "localzet/UserNet", "v0.5.14", requested, "test-token"
                    )
                self.assertEqual(1, network.call_count)
                self.assertEqual(1, resolve.call_count)

    def test_tag_target_validation_covers_new_release_resume_and_finalize(self):
        source_commit = "a" * 40
        old_commit = "b" * 40

        release.validate_tag_target(None, source_commit, 2026112201, 2026110805, False)
        release.validate_tag_target("", source_commit, 2026112201, 2026110805, False)
        release.validate_tag_target(source_commit, source_commit, 2026112201, 2026110805, True)
        release.validate_tag_target(old_commit, source_commit, 2026110805, 2026110805, True)

        with self.assertRaisesRegex(release.ReleaseTagError, "different source commit"):
            release.validate_tag_target(old_commit, source_commit, 2026112201, 2026110805, True)
        with self.assertRaisesRegex(release.ReleaseTagError, "without its Git tag"):
            release.validate_tag_target(None, source_commit, 2026110805, 2026110805, True)


if __name__ == "__main__":
    unittest.main()
