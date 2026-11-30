"""장르 정의 한 곳 (domain/common/genres.py): GET /genres, 장르별 단계 목록·단계 검사."""

from unittest import mock

from django.test import TestCase

from domain.common import genres
from domain.common.models import Video
from tests import bundles


class GenresTest(TestCase):
    def test_list(self):
        body = self.client.get("/genres").json()
        self.assertEqual([g["key"] for g in body], ["lol", "drama"])
        drama = body[1]
        self.assertEqual((drama["stages"], drama["runnable"], drama["default"]),
                         (["header", "preprocess", "segments", "asr", "characters", "highlights"],) * 3)
        for g in genres.GENRES.values():  # 실행할 수 있는 단계·기본 단계는 보이는 단계 안에
            self.assertLessEqual(set(g.default), set(g.runnable))
            self.assertLessEqual(set(g.runnable), set(g.stages))

    def test_detail_stages_follow_genre(self):
        lol = Video.objects.create(title="a", work_name="a")
        drama = Video.objects.create(title="b", work_name="b", genre="drama", results=bundles.drama(lines=[]))
        self.assertEqual(len(self.client.get(f"/games/{lol.id}").json()["stages"]), 9)
        st = {s["stage"]: s["status"] for s in self.client.get(f"/games/{drama.id}").json()["stages"]}
        self.assertEqual(st, {"header": "pending", "preprocess": "pending", "segments": "pending", "asr": "done", "characters": "pending",
                              "highlights": "pending"})

    def test_lol_only_stage_rejected_for_drama(self):
        v = Video.objects.create(title="b", work_name="b", genre="drama", video_name="b.mp4")
        with mock.patch("domain.common.games.jobs.start") as start:
            r = self.client.post(f"/games/{v.id}/analyze", {"stages": ["asr", "roi_ocr"]}, content_type="application/json")
            self.assertEqual(r.status_code, 400)
            self.assertIn("roi_ocr", r.json()["error"])
            self.assertEqual(self.client.post(f"/games/{v.id}/analyze", {"stages": []},
                                              content_type="application/json").status_code, 400)
            start.assert_not_called()
