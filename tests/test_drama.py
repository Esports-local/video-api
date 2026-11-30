"""드라마 등장인물 /games/{id}/characters (TMDB 는 mock)."""
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase

from core.exceptions import ApiError

from domain.common.models import Video
from domain.common.outputs import save_video
from domain.drama.models import DramaEpisode

CAST = [{"tmdb_person_id": 1, "actor": "배우1", "role": "주인공", "photo_url": "", "order": 0},
        {"tmdb_person_id": 2, "actor": "배우2", "role": "조연", "photo_url": "", "order": 1}]
FACES = [{"id": "F1", "scene_count": 5, "tmdb_person_id": 1, "score": 0.9},
         {"id": "F2", "scene_count": 3, "tmdb_person_id": 2, "score": 0.42},  # 0.4~0.45 확인 필요
         {"id": "F3", "scene_count": 1, "tmdb_person_id": None, "score": None}]  # 못 맞춤 → 버림


@mock.patch("domain.drama.tmdb.cast_of", return_value=CAST)
@mock.patch("domain.drama.tmdb.find_show", return_value={"id": 9, "name": "작품"})
class CharactersTest(TestCase):
    def setUp(self):
        self.v = Video.objects.create(title="작품 1화", work_name="d1", genre="drama",
                                      results={"characters": {"result": {"faces": FACES}}})
        DramaEpisode.objects.create(video=self.v, episode=1, tmdb_query="작품")

    def test_list_and_states(self, *_):
        r = self.client.get(f"/games/{self.v.id}/characters").json()
        self.assertEqual(r["tmdb"]["name"], "작품")
        self.assertEqual(len(r["cast"]), 2)
        self.assertEqual([f["state"] for f in r["faces"]], ["auto", "check"])  # 배우를 못 맞춘 F3(단역)은 빠진다
        self.assertEqual(r["faces"][0]["cast"]["actor"], "배우1")

    def test_review(self, *_):
        r = self.client.get(f"/games/{self.v.id}/characters").json()
        cast1 = r["cast"][0]["id"]
        ok = self.client.post(f"/games/{self.v.id}/characters/F2", {"cast_id": cast1}, content_type="application/json")
        self.assertEqual(ok.json()["state"], "fixed")
        self.assertEqual(ok.json()["cast"]["actor"], "배우1")
        self.assertEqual(self.client.post(f"/games/{self.v.id}/characters/F3", {}, content_type="application/json").status_code, 404)
        bad = self.client.post(f"/games/{self.v.id}/characters/F9", {}, content_type="application/json")
        self.assertEqual(bad.status_code, 404)
        abc = self.client.post(f"/games/{self.v.id}/characters/F1", {"cast_id": "abc"}, content_type="application/json")
        self.assertEqual(abc.status_code, 400)

    def test_tmdb_called_once_and_reload_on_new_query(self, find, cast_of):
        self.client.get(f"/games/{self.v.id}/characters")
        self.client.get(f"/games/{self.v.id}/characters")
        self.assertEqual(find.call_count, 1)  # 같은 검색어면 다시 안 부름
        self.v.drama.tmdb_query = "다른 작품"
        self.v.drama.save()
        self.client.get(f"/games/{self.v.id}/characters")
        self.assertEqual(find.call_count, 2)  # 검색어가 바뀌면 새로

    def test_no_faces_yet(self, *_):
        self.v.results = {}
        self.v.save()
        self.assertEqual(self.client.get(f"/games/{self.v.id}/characters").status_code, 404)

    def test_rerun_characters_resets_faces(self, *_):
        self.client.get(f"/games/{self.v.id}/characters")
        self.assertEqual(self.v.faces.count(), 2)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "characters.json").write_text(json.dumps({"result": {"faces": FACES[:1]}}))
            save_video(Path(tmp), "d1", "작품 1화", "ko")
        self.assertEqual(self.v.faces.count(), 0)  # 결과가 바뀌면 다시 만든다
        self.assertEqual(len(self.client.get(f"/games/{self.v.id}/characters").json()["faces"]), 1)

    def test_job_gets_cast_photos(self, find, cast_of):
        from domain.drama.cast import job_cast
        cast_of.return_value = [{**CAST[0], "photo_url": "http://img/1.jpg"}, CAST[1]]  # 사진 없는 배우는 안 넘김
        self.assertEqual(job_cast(self.v), [{"tmdb_person_id": 1, "photo_url": "http://img/1.jpg"}])
        find.side_effect = ApiError("TMDB 키 없음", 503)
        self.v.drama.tmdb_query = "또 다른"
        self.v.drama.save()
        self.assertEqual(job_cast(self.v), [])  # TMDB 를 못 쓰면 얼굴 묶기만

    def test_not_drama(self, *_):
        lol = Video.objects.create(title="lol", work_name="l1")
        self.assertEqual(self.client.get(f"/games/{lol.id}/characters").status_code, 400)


class TmdbCastTest(TestCase):
    def test_cast_of_takes_everyone(self):
        from domain.drama import tmdb
        people = [{"id": i, "name": f"배우{i}", "roles": [{"character": f"역{i}"}], "profile_path": "/p.jpg" if i % 2 else None,
                   "order": i} for i in range(45)]
        with mock.patch.object(tmdb, "_get", return_value={"cast": people}):
            out = tmdb.cast_of(9)
        self.assertEqual(len(out), 45)  # 30명에서 자르지 않는다
        self.assertEqual(out[1]["photo_url"], tmdb.PHOTO + "/p.jpg")
        self.assertEqual(out[0]["photo_url"], "")


@mock.patch("domain.drama.tmdb.cast_of", return_value=CAST)
@mock.patch("domain.drama.tmdb.find_show", return_value={"id": 9, "name": "작품"})
class JobBundleTest(TestCase):
    def test_bundle_has_show_and_cast(self, *_):
        from domain.drama.cast import job_bundle
        v = Video.objects.create(title="작품 3화", work_name="d3", genre="drama")
        DramaEpisode.objects.create(video=v, episode=3, tmdb_query="작품")
        b = job_bundle(v)
        self.assertEqual(b["video_type"], "drama")
        self.assertEqual(b["show"], {"tmdb_id": 9, "name": "작품", "episode": 3})
        self.assertEqual(b["cast"][0], {"tmdb_person_id": 1, "actor": "배우1", "role": "주인공", "order": 0})


class KoreanNamesTest(TestCase):
    def test_table_applied_on_load_and_after_edit(self):
        from domain.drama import names_ko
        from domain.drama.cast import load_cast
        people = [{"tmdb_person_id": 1, "actor": "Kim A", "role": "Hero", "photo_url": "", "order": 0},
                  {"tmdb_person_id": 2, "actor": "배우2", "role": "Friend", "photo_url": "", "order": 1}]
        v = Video.objects.create(title="작품 1화", work_name="k1", genre="drama")
        DramaEpisode.objects.create(video=v, episode=1, tmdb_query="작품")
        with mock.patch.dict(names_ko.NAMES_KO, {9: {1: ("김에이", "주인공")}}), \
             mock.patch("domain.drama.tmdb.find_show", return_value={"id": 9, "name": "작품"}), \
             mock.patch("domain.drama.tmdb.cast_of", return_value=people):
            load_cast(v)
            self.assertEqual([(c.actor, c.role) for c in v.cast.all()], [("김에이", "주인공"), ("배우2", "Friend")])
            names_ko.NAMES_KO[9][2] = (None, "친구")  # 표만 고치면 TMDB 를 다시 안 불러도 반영
            load_cast(v)
        self.assertEqual([(c.actor, c.role) for c in v.cast.all()], [("김에이", "주인공"), ("배우2", "친구")])
