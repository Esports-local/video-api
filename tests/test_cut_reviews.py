"""장면 전환 검수·수정·추가 (스펙 19~22번)."""

from django.test import TestCase

from domain.common.models import CutAdded, CutReview, Video

SEGMENTS = {"stage": "segments", "result": {"transitions": [
    {"id": 1, "start_sec": 10.0, "end_sec": 10.0, "kind": "cut"},
    {"id": 2, "start_sec": 20.0, "end_sec": 21.0, "kind": "dissolve"},
    {"id": 3, "start_sec": 30.0, "end_sec": 32.0, "kind": "wipe"}]}}


class CutReviewTest(TestCase):
    def setUp(self):
        self.v = Video.objects.create(title="t", work_name="t", results={"segments": SEGMENTS})

    def post(self, tid, body):
        return self.client.post(f"/games/{self.v.id}/cuts/{tid}/review", body, content_type="application/json")

    def test_save_list_and_clear(self):
        r = self.post(1, {"verdict": "pass"})
        self.assertEqual((r.status_code, r.json()["summary"]),
                         (200, {"total": 3, "pass": 1, "fail": 0, "unchecked": 2, "fixed": 0, "added": 0}))
        self.post(2, {"verdict": "fail"})
        self.post(1, {"verdict": "fail"})  # 덮어쓰기
        body = self.client.get(f"/games/{self.v.id}/cuts/reviews").json()
        self.assertEqual(sorted((x["transition_id"], x["verdict"]) for x in body["reviews"]), [(1, "fail"), (2, "fail")])
        self.assertEqual(self.post(2, {"verdict": None}).json()["summary"]["fail"], 1)  # 지움
        self.assertEqual(CutReview.objects.count(), 1)

    def test_stale_after_resegment(self):
        self.post(3, {"verdict": "pass"})
        seg = {"stage": "segments", "result": {"transitions": [{"id": 3, "start_sec": 31.0, "end_sec": 32.0, "kind": "wipe"}]}}
        Video.objects.filter(pk=self.v.pk).update(results={"segments": seg})
        body = self.client.get(f"/games/{self.v.id}/cuts/reviews").json()
        self.assertEqual((body["reviews"], body["summary"]["unchecked"]), ([], 1))  # 시각이 바뀐 전환은 다시 검수

    def test_bad_requests(self):
        self.assertEqual(self.post(9, {"verdict": "pass"}).status_code, 404)
        self.assertEqual(self.post(1, {}).status_code, 400)
        self.assertEqual(self.post(1, {"verdict": "ok"}).status_code, 400)


class CutFixTest(TestCase):
    def setUp(self):
        self.v = Video.objects.create(title="t", work_name="t", results={"segments": SEGMENTS})

    def post(self, path, body):
        return self.client.post(f"/games/{self.v.id}/cuts{path}", body, content_type="application/json")

    def test_fix_separate_from_verdict(self):
        self.post("/1/review", {"verdict": "pass"})
        r = self.post("/1/review", {"fix": {"start_sec": 10.4}})  # 판정은 그대로, 시각만
        self.assertEqual(r.json()["verdict"], "pass")
        self.assertEqual(r.json()["fix"], {"start_sec": 10.4, "end_sec": 10.4, "kind": "cut"})
        r = self.post("/2/review", {"fix": {"kind": "wipe"}})  # 판정 없이 종류만, 길이는 원래대로
        self.assertEqual(r.json()["fix"], {"start_sec": 20.0, "end_sec": 21.0, "kind": "wipe"})
        self.assertIsNone(r.json()["verdict"])
        r = self.post("/3/review", {"fix": {"removed": True}})
        self.assertEqual((r.json()["fix"], r.json()["summary"]["fixed"]), ({"removed": True}, 3))
        body = self.client.get(f"/games/{self.v.id}/cuts/reviews").json()
        self.assertEqual(sorted((x["transition_id"], x["verdict"], bool(x["fix"])) for x in body["reviews"]),
                         [(1, "pass", True), (2, None, True), (3, None, True)])

    def test_clearing_both_deletes_and_same_value_is_no_fix(self):
        self.post("/2/review", {"fix": {"kind": "wipe"}})
        r = self.post("/2/review", {"fix": None})
        self.assertEqual((r.json()["fix"], CutReview.objects.count()), (None, 0))  # 판정도 수정도 없으면 지움
        r = self.post("/1/review", {"verdict": "fail", "fix": {"start_sec": 10.0}})  # 원래와 같은 값 = 수정 아님
        self.assertEqual((r.json()["fix"], r.json()["summary"]["fixed"]), (None, 0))

    def test_fix_bad_values(self):
        self.assertEqual(self.post("/1/review", {"fix": {"start_sec": -1}}).status_code, 400)
        self.assertEqual(self.post("/1/review", {"fix": {"kind": "fade"}}).status_code, 400)
        self.assertEqual(self.post("/2/review", {"fix": {"start_sec": 25.0, "end_sec": 22.0}}).status_code, 400)
        self.assertEqual(self.post("/1/review", {"fix": {}}).status_code, 400)
        self.assertEqual(self.post("/1/review", {"fix": "x"}).status_code, 400)

    def test_move_onto_other_transition_rejected(self):
        self.assertEqual(self.post("/1/review", {"fix": {"start_sec": 20.5}}).status_code, 400)  # dissolve 20~21 안
        self.post("", {"start_sec": 15.0})
        self.assertEqual(self.post("/1/review", {"fix": {"start_sec": 15.02}}).status_code, 400)  # 추가한 전환 자리
        self.assertEqual(self.post("/1/review", {"fix": {"start_sec": 10.03}}).status_code, 200)  # 자기 자리 근처는 됨
        self.assertEqual(self.post("/3/review", {"fix": {"kind": "cut", "end_sec": 30.0}}).status_code, 200)  # 줄이기만

    def test_add_and_remove(self):
        r = self.post("", {"start_sec": 15.0})
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.json()["end_sec"], r.json()["kind"], r.json()["summary"]["added"]), (15.0, "cut", 1))
        self.assertEqual(self.post("", {"start_sec": 15.02}).status_code, 400)   # 0.05초 안에 이미 있음
        self.assertEqual(self.post("", {"start_sec": 20.5}).status_code, 400)    # dissolve 20~21 안
        self.post("/1/review", {"fix": {"removed": True}})
        self.assertEqual(self.post("", {"start_sec": 10.0}).status_code, 201)    # 지운 전환 자리에는 추가 가능
        body = self.client.get(f"/games/{self.v.id}/cuts/reviews").json()
        self.assertEqual([a["start_sec"] for a in body["added"]], [10.0, 15.0])
        aid = body["added"][0]["id"]
        r = self.post(f"/added/{aid}/remove", {})
        self.assertEqual((r.status_code, r.json()["removed"], r.json()["summary"]["added"]), (200, True, 1))
        self.assertEqual(self.post(f"/added/{aid}/remove", {}).status_code, 404)
        self.assertEqual(CutAdded.objects.count(), 1)

    def test_add_bad_requests(self):
        self.assertEqual(self.post("", {}).status_code, 400)
        self.assertEqual(self.post("", {"start_sec": "a"}).status_code, 400)
        self.assertEqual(self.post("", {"start_sec": 40.0, "end_sec": 39.0}).status_code, 400)
        self.assertEqual(self.post("", {"start_sec": 40.0, "kind": "fade"}).status_code, 400)
        empty = Video.objects.create(title="e", work_name="e")
        r = self.client.post(f"/games/{empty.id}/cuts", {"start_sec": 1.0}, content_type="application/json")
        self.assertEqual(r.status_code, 404)
