"""Fresh protected promotion after an interrupted draft. Offline REST only."""
import copy
import hashlib
import json
import unittest
from unittest.mock import patch

from test_release_github import ADMIN, BASE, Fixture, POLICY, PREFIX, SHA, run
from test_release_promotion import ReleaseAPI
from promote_release import PromotionClient, publish_release
from release_github import GitHubClient
from release_writer import ReleaseWriter


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        f = Fixture()
        self.routes = f.routes
        reader = GitHubClient(f.request, policy=POLICY, admin_evidence=ADMIN)
        # Package contents are independent of the remote publication state.
        reader._package = lambda sha: dict(sha=sha, valid_package=True, skills={},
                                           version="2.3.0" if sha == SHA else "2.2.0")
        self.writes = []
        self.client = PromotionClient(reader, ReleaseWriter(reader, self.write))
        self.request = dict(candidate_sha=SHA, previous_stable_sha=BASE, run_id=20)
        self.old = PREFIX + "/actions/runs/17"
        self.routes[self.old + "/attempts/1"] = dict(run(17, promotion=True),
            head_sha=SHA, status="completed", conclusion="failure",
            run_started_at="2026-12-21T03:57:20Z", updated_at="2026-12-21T04:38:25Z")
        self.jobs = [dict(id=n, run_id=17, head_sha=SHA, name=name, status="completed",
                          started_at=start, completed_at=end, conclusion=outcome)
                     for n, name, start, end, outcome in [
                         (1, "preflight", "2026-12-21T03:57:24Z", "2026-12-21T03:58:25Z", "success"),
                         (2, "publish", "2026-12-21T04:36:50Z", "2026-12-21T04:38:24Z", "failure")]]
        self.jobs[1]["steps"] = [dict(name="Revalidate live evidence and publish without candidate execution",
                                      status="completed", conclusion="failure")]
        self.routes[self.old + "/attempts/1/jobs?per_page=100"] = dict(total_count=2, jobs=self.jobs)
        self.routes[self.old + "/approvals"] = copy.deepcopy(self.routes[PREFIX + "/actions/runs/20/approvals"])
        url = "https://github.com/" + POLICY["repository"] + "/actions/runs/17"
        self.record = dict(self.client.revalidate(SHA, BASE, 20), run_id=17, run_url=url)
        self.record["approval"].update(run_id=17, url=url, observed_at="2026-12-21T04:38:18.347508+00:00")
        self.release = dict(id=1234, tag_name="v2.3.0", name="v2.3.0", target_commitish=SHA,
                            author=dict(type="Bot", id=330663614, login="pd-team-skills-writer[bot]"),
                            draft=True, prerelease=False)
        self.tag = dict(ref="refs/tags/v2.3.0", object=dict(type="commit", sha=SHA))
        self.routes[PREFIX + "/git/ref/tags/v2.3.0"] = self.tag
        self.routes[PREFIX + "/releases?per_page=100"] = [self.release]
        self.assets = []
        self.routes[PREFIX + "/releases/1234/assets?per_page=100"] = self.assets
        self.drop = False

    def write(self, method, path, body, *, upload=False):
        self.writes.append((method, path, body))
        if upload and path == PREFIX + "/releases/1234/assets?name=release-record.json":
            if not self.drop:
                self.assets.append(dict(name="release-record.json", state="uploaded", size=len(body),
                    content_type="application/json", digest="sha256:" + hashlib.sha256(body).hexdigest()))
            raise RuntimeError("uncertain upload")
        elif path == PREFIX + "/git/refs/heads/stable":
            self.assertEqual(body, dict(sha=SHA, force=False))
            self.routes[PREFIX + "/git/ref/heads/stable"]["object"]["sha"] = SHA
        elif path == PREFIX + "/releases/1234":
            self.release.update(body)
        else:
            self.fail(path)

    def promote(self):
        self.release["body"] = json.dumps(dict(state="prepared", record=self.record),
                                         sort_keys=True, separators=(",", ":")) + "\n"
        return publish_release(self.client, self.request)

    def test_approved_new_run_repairs_once_and_retains_original_provenance(self):
        self.assertEqual(self.promote()["state"], "recorded")
        self.assertEqual([w[0] for w in self.writes], ["POST", "PATCH", "PATCH"])
        self.assertEqual(json.loads(self.writes[0][2]), self.record)
        final = json.loads(self.release["body"])
        self.assertEqual(final["record"], self.record)
        self.assertEqual(final["finalization_approval"]["run_id"], 20)

    def test_uncertain_missing_upload_never_repeats_or_advances_stable(self):
        self.drop = True
        with patch("time.sleep"):
            result = self.promote()
        self.assertTrue(result["partial_failure"])
        self.assertEqual(result["state"], "draft-asset-unconfirmed")
        self.assertEqual([w[0] for w in self.writes], ["POST"])

    def test_next_version_does_not_need_a_new_repair_workflow(self):
        self.client.reader._package = lambda sha: dict(sha=sha, valid_package=True, skills={},
                                                      version="2.4.1" if sha == SHA else "2.3.0")
        self.record.update(version="2.4.1", baseline_version="2.3.0")
        self.release.update(tag_name="v2.4.1", name="v2.4.1")
        self.tag.update(ref="refs/tags/v2.4.1")
        self.routes[PREFIX + "/git/ref/tags/v2.4.1"] = self.tag
        self.assertEqual(self.promote()["version"], "2.4.1")
        self.assertEqual(json.loads(self.writes[0][2]), self.record)

    def test_interrupted_new_upload_identifies_stage_and_stops(self):
        self.routes[PREFIX + "/releases?per_page=100"] = []
        original = self.client.writer.write
        def create(method, path, body, **kwargs):
            if path == PREFIX + "/releases":
                self.release.update(body)
                self.routes[path + "?per_page=100"] = [self.release]
                return {"id": 1234}
            return original(method, path, body, **kwargs)
        self.client.writer.write = create
        self.drop = True
        with patch("time.sleep"):
            self.assertEqual(self.promote()["state"], "draft-asset-unconfirmed")
        self.assertEqual([w[0] for w in self.writes], ["POST"])

    def test_refuse_changed_evidence_without_writes(self):
        for mutate in [
            lambda: self.record.update(ci_run_id=11),
            lambda: self.record.update(baseline_version="2.1.9"),
            lambda: self.record["approval"].update(observed_at="2026-12-21T04:21:00Z"),
            lambda: self.routes[self.old + "/approvals"].clear(),
            lambda: self.routes[self.old + "/attempts/1"].update(display_title="Promote " + BASE),
            lambda: self.jobs[1].update(conclusion="success"),
            lambda: self.release["author"].update(id=99),
            lambda: self.tag["object"].update(sha=BASE),
            lambda: self.assets.append(dict(name="unexpected")),
            lambda: self.routes[PREFIX + "/actions/runs/20/approvals"].clear(),
        ]:
            with self.subTest(case=mutate.__code__.co_firstlineno):
                self.setUp()
                mutate()
                with self.assertRaises((ValueError, RuntimeError)):
                    self.promote()
                self.assertFalse(self.writes)

    def test_slow_draft_visibility_only_retries_reads(self):
        api = ReleaseAPI()
        api.policy = POLICY
        pages = api.get_pages
        lag = [True, True]
        def delayed(path):
            if path.endswith("/releases?per_page=100") and api.releases and lag:
                lag.pop()
                return []
            return pages(path)
        api.get_pages = delayed
        writer = ReleaseWriter(api, api.write)
        with patch("time.sleep"):
            writer.prepare_record(self.record)
        self.assertEqual(writer.read_record("2.3.0")["state"], "prepared")
        self.assertEqual(len(api.writes), 3)
