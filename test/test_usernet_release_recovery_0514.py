import copy
import hashlib
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import usernet_recover_0514 as recover
from usernet_ota import OtaError


def metadata():
    run = {
        "id": recover.RUN,
        "workflow_id": recover.WORKFLOW,
        "head_sha": recover.SHA,
        "head_branch": "main",
        "event": "push",
        "path": ".github/workflows/desktop-builds.yml",
        "repository": {"full_name": recover.REPO},
        "head_repository": {"full_name": recover.REPO},
        "status": "completed",
        "conclusion": "failure",
    }
    names = [item[3] for item in recover.ARTIFACTS.values()] + [
        "SHA256SUMS.txt", "usernet-release-origin.txt",
    ]
    draft = {
        "id": recover.RELEASE,
        "tag_name": recover.TAG,
        "target_commitish": recover.SHA,
        "draft": True,
        "prerelease": False,
        "body": "synthetic notes\n",
        "assets": [
            {"id": 100 + index, "name": name, "state": "uploaded", "size": 1}
            for index, name in enumerate(names)
        ],
    }
    artifacts = {
        "total_count": len(recover.ARTIFACTS),
        "artifacts": [
            {
                "name": name, "id": item[0], "digest": f"sha256:{item[1]}",
                "expired": False,
            }
            for name, item in recover.ARTIFACTS.items()
        ],
    }
    return run, draft, artifacts


def files(root):
    draft, download = root / "draft", root / "workflow"
    draft.mkdir()
    download.mkdir()
    checksums = []
    for index, (name, (_, _, original, staged)) in enumerate(recover.ARTIFACTS.items()):
        data = f"synthetic artifact {index}".encode()
        (draft / staged).write_bytes(data)
        directory = download / name
        directory.mkdir()
        (directory / original).write_bytes(data)
        checksums.append(f"{hashlib.sha256(data).hexdigest()}  {staged}")
    (draft / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n")
    (draft / "usernet-release-origin.txt").write_text(recover.SHA + "\n")
    return draft, download


class RecoveryEvidenceTests(unittest.TestCase):
    def test_exact_metadata(self):
        recover.verify_metadata(*metadata(), "synthetic notes")

    def test_wrong_run_or_draft_or_artifact_rejected(self):
        for location, key, value in (
            (0, "head_sha", "b" * 40),
            (0, "head_branch", "dev"),
            (0, "event", "workflow_dispatch"),
            (0, "id", 1),
            (0, "conclusion", "success"),
            (1, "id", 1),
            (1, "target_commitish", "main"),
            (1, "draft", False),
            (1, "tag_name", "v0.5.13"),
            (1, "body", "other notes"),
            (2, "total_count", 6),
        ):
            with self.subTest(location=location, key=key):
                data = copy.deepcopy(metadata())
                data[location][key] = value
                with self.assertRaises(ValueError):
                    recover.verify_metadata(*data, "synthetic notes")

    def test_draft_asset_id_and_filename_are_verified(self):
        for key, value in (("id", -1), ("id", 100), ("name", "../unexpected")):
            with self.subTest(key=key, value=value):
                run, draft, artifacts = metadata()
                draft["assets"][1][key] = value
                with self.assertRaises(ValueError):
                    recover.verify_metadata(run, draft, artifacts, "synthetic notes")

    def test_artifact_replacement_or_expiry_rejected(self):
        for key, value in (("id", 1), ("digest", "sha256:" + "a" * 64), ("expired", True)):
            with self.subTest(key=key):
                run, draft, artifacts = metadata()
                artifacts["artifacts"][0][key] = value
                with self.assertRaises(ValueError):
                    recover.verify_metadata(run, draft, artifacts, "synthetic notes")

    def test_original_bytes_match(self):
        with tempfile.TemporaryDirectory() as temp:
            recover.verify_files(*files(pathlib.Path(temp)))

    def test_draft_checksum_and_origin_checked(self):
        for file in ("usernet-release-origin.txt", "SHA256SUMS.txt"):
            with self.subTest(file=file), tempfile.TemporaryDirectory() as temp:
                draft, download = files(pathlib.Path(temp))
                (draft / file).write_text("wrong")
                with self.assertRaises(OtaError):
                    recover.verify_files(draft, download)

    def test_changed_workflow_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            draft, download = files(pathlib.Path(temp))
            name, (_, _, original, _) = next(iter(recover.ARTIFACTS.items()))
            (download / name / original).write_bytes(b"unexpected file")
            with self.assertRaisesRegex(ValueError, "does not match"):
                recover.verify_files(draft, download)

    def test_extra_file_or_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            draft, download = files(pathlib.Path(temp))
            name, (_, _, original, release) = next(iter(recover.ARTIFACTS.items()))
            extra = download / name / "extra"
            extra.write_bytes(b"unexpected")
            with self.assertRaises(ValueError):
                recover.verify_files(draft, download)
            extra.unlink()
            source = download / name / original
            source.unlink()
            source.symlink_to(draft / release)
            with self.assertRaises(ValueError):
                recover.verify_files(draft, download)
