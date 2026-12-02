"""테스트 실행기: analyzer GET /genres 를 가짜로 (테스트가 실제 analyzer 에 묻지 않게).

GENRES 는 analyzer pipeline/genres.py 와 같은 모양의 테스트 데이터다 (api 에는 장르 정의가 없다, 12-01).
"""

from django.test.runner import DiscoverRunner

GENRES = [{"key": "lol", "stages": ["header", "preprocess", "segments", "roi_ocr", "asr", "timeline", "context", "shorts"]},
          {"key": "drama", "stages": ["header", "preprocess", "segments", "asr", "subtitles", "characters", "voice", "vlm", "highlights"]}]


class Runner(DiscoverRunner):
    # mock.patch.start 로 붙이면 테스트의 mock.patch.stopall 이 같이 떼어 버려 실제 analyzer 에 묻게 된다 → 직접 바꿔 끼운다
    def setup_test_environment(self, **kwargs):
        from domain.common.games import analyzer

        super().setup_test_environment(**kwargs)
        self._orig = analyzer.list_genres
        analyzer.list_genres = lambda: [dict(g, stages=list(g["stages"])) for g in GENRES]

    def teardown_test_environment(self, **kwargs):
        from domain.common.games import analyzer

        analyzer.list_genres = self._orig
        super().teardown_test_environment(**kwargs)
