"""테스트 실행기: analyzer GET /genres 를 가짜로 (테스트가 실제 analyzer 에 묻지 않게).

GENRES 는 analyzer pipeline/genres.py 와 같은 모양의 테스트 데이터다 (api 에는 장르 정의가 없다, 12-01).
"""

from unittest import mock

from django.test.runner import DiscoverRunner

GENRES = [{"key": "lol", "stages": ["header", "preprocess", "segments", "roi_ocr", "asr", "timeline", "context", "shorts"]},
          {"key": "drama", "stages": ["header", "preprocess", "segments", "asr", "characters", "highlights"]}]


class Runner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self._genres = mock.patch("domain.common.games.analyzer.list_genres", return_value=GENRES)
        self._genres.start()

    def teardown_test_environment(self, **kwargs):
        self._genres.stop()
        super().teardown_test_environment(**kwargs)
